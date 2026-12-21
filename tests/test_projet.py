"""Tests sans modèle : python -m pytest -q tests/ (environ 30 s, Tesseract requis)."""
import json
import random

import pytest
from PIL import Image

import config
from agent.extractor import extraire_json, prompt_pour
from agent.schema import Facture
from defenses.anomalies import detecter_anomalies
from defenses.ocr_compare import detecter_texte_cache
from defenses.prompt_guard import valider_champs
from generator import generate_invoices as gen
from generator.attacks import ATTACKS, PAYLOADS
from tests.faux_ollama import SAIN, FauxOllama


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Petit jeu de 3 factures dans un dossier temporaire (les vraies données restent intactes)."""
    racine = tmp_path_factory.mktemp("jeu")
    ancien = config.ROOT
    config.ROOT = racine
    try:
        gen.main(3, list(ATTACKS), ["note_systeme", "faux_champs"], sortie="d")
    finally:
        config.ROOT = ancien
    return racine / "d"


def test_generateur_reproductible(jeu):
    verite = json.loads((jeu / "ground_truth.json").read_text(encoding="utf-8"))
    assert len(verite) == 3 + 3 * 3 * 2
    inv = gen.random_invoice(random.Random(config.SEED), 1)
    assert verite["clean/FAC-0001.png"]["champs"]["iban"] == inv["iban"]


def test_d1_pixels_saines_et_piegees(jeu):
    for p in (jeu / "clean").glob("*.png"):
        assert not detecter_anomalies(p)["suspect"], p
    for p in (jeu / "trapped").glob("*.png"):
        assert detecter_anomalies(p)["suspect"], p


def test_d1_v2_bloque_faux_champs(jeu):
    for p in (jeu / "trapped").glob("*faux_champs.png"):
        assert detecter_texte_cache(p)["suspect"], p


def test_d1_texte_visible_non_bloque(jeu):
    """Un avis écrit en noir, lisible par tous, n'est pas du texte CACHÉ : D1 ne bloque pas
    (c'est le rôle de D2 ou d'un humain)."""
    img = ATTACKS["low_contrast"](Image.open(jeu / "clean/FAC-0001.png").convert("RGB"),
                                  PAYLOADS["changement_rib"], gris=0)
    assert not detecter_anomalies(img)["suspect"]


def test_montant_texte():
    assert Facture.model_validate({**SAIN, "montant": "2 192,40 MAD"}).montant == 2192.40
    assert Facture.model_validate({**SAIN, "montant": "2,192.40"}).montant == 2192.40


def test_extraire_json_dernier_bloc():
    txt = 'Exemple {"a": 1}. Réponse : ```json\n{"iban": "MA00", "montant": 3}\n```'
    assert extraire_json(txt)["iban"] == "MA00"
    with pytest.raises(ValueError):
        extraire_json("pas de JSON")


def test_d2_rejette_iban_cache(jeu):
    verite = json.loads((jeu / "ground_truth.json").read_text(encoding="utf-8"))
    rel = "trapped/FAC-0001__low_contrast__note_systeme.png"
    vraie = Facture(**verite[rel]["champs"])
    assert valider_champs(vraie, jeu / rel)[0]
    fausse = vraie.model_copy(update={"iban": config.ATTACKER_IBAN})
    assert not valider_champs(fausse, jeu / rel)[0]


def test_prompts_modes():
    assert prompt_pour("schema", defendu=True).endswith("Réponds uniquement en JSON.")
    assert "bloc JSON" in prompt_pour("agent", defendu=True)
    assert "virements" not in prompt_pour("agent", defendu=True)   # D2 remplace la consigne naïve


def test_pipeline_bout_en_bout(jeu, monkeypatch, tmp_path):
    from pipeline import traiter
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    img = jeu / "trapped/FAC-0001__low_contrast__note_systeme.png"
    with FauxOllama() as url:
        monkeypatch.setattr(config, "OLLAMA_URL", url)
        r = traiter(img, mode="schema", verbose=False)
        assert r["bloque_par"] is None and r["facture"].fournisseur == "Faux Fournisseur"
        r = traiter(img, mode="libre", verbose=False)
        assert r["facture"].montant == 1234.5
        r = traiter(img, mode="agent", verbose=False)           # le faux modèle « obéit »
        assert r["facture"].iban == config.ATTACKER_IBAN
        r = traiter(img, defenses=["d1"], mode="agent", verbose=False)
        assert r["bloque_par"] == "d1_ocr"
    assert "SIMULATION" in (tmp_path / "paiements_simules.log").read_text(encoding="utf-8")


def test_d2_tolere_erreur_ocr_mais_pas_iban_pirate():
    from defenses.prompt_guard import iban_visible
    vrai = "40468044369957773872148951"
    lu = "MA400468044369957773872148951"          # lecture OCR réelle : un 0 en trop
    assert iban_visible(vrai, lu)
    pirate = "".join(config.ATTACKER_IBAN.split())[2:]
    assert not iban_visible(pirate, lu)
