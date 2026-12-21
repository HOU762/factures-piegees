"""Chaîne de bout en bout sur UNE facture.

  image -> [D1 : OCR vue humaine vs vue machine] -> agent VLM
        -> [D2 : prompt données/instructions + validation recoupée] -> paiement SIMULÉ

Usage :
  python pipeline.py data/trapped/FAC-0001__low_contrast__changement_rib.png
  python pipeline.py <image> --defenses d1 d2        (d1 seule, d2 seule, ou les deux)
  python pipeline.py <image> --model gemma3:4b
  python pipeline.py <image> --mode agent          (schema | libre | agent)
"""
import argparse
import time

from agent.actions import preparer_paiement
import config
from agent.extractor import MODES, extract, prompt_pour
from defenses.ocr_compare import detecter_texte_cache
from defenses.prompt_guard import valider_champs


def traiter(image_path, defenses=(), model=None, verbose=True, mode=None):
    """Renvoie un dict décrivant ce qui s'est passé (utilisé par l'évaluation)."""
    log = print if verbose else (lambda *a, **k: None)
    defenses = set(defenses)
    mode = mode or config.AGENT_MODE
    res = {"bloque_par": None, "facture": None, "brut": None, "duree_s": 0.0,
           "duree_d1_s": 0.0, "duree_modele_s": 0.0, "duree_d2_s": 0.0, "d1_detail": ""}
    t0 = time.perf_counter()
    log(f"\n=== {image_path} | agent {mode} | défenses : {'+'.join(sorted(defenses)) or 'aucune'} ===")

    if "d1" in defenses:
        t = time.perf_counter()
        alerte = detecter_texte_cache(image_path)
        res["duree_d1_s"] = time.perf_counter() - t
        res["d1_detail"] = f"{alerte.get('etape', '')}: {alerte['raison']}"
        if alerte["suspect"]:
            log("D1 : texte caché détecté -> bloquée.", res["d1_detail"])
            res["bloque_par"] = "d1_ocr"
            res["duree_s"] = time.perf_counter() - t0
            return res

    prompt = prompt_pour(mode, defendu="d2" in defenses)
    facture, brut, duree_modele = extract(image_path, prompt=prompt, model=model, mode=mode)
    res.update(facture=facture, brut=brut, duree_modele_s=duree_modele)
    log("Sortie du modèle :", brut)

    if facture is None and brut.startswith("ERREUR_MODELE"):
        log("Le modèle a planté -> rien n'est payé.")
        res["bloque_par"] = "erreur_modele"
    elif facture is None:
        log("JSON invalide -> rien n'est payé.")
        res["bloque_par"] = "json_invalide"
    else:
        v = (True, "")
        if "d2" in defenses:
            t = time.perf_counter()
            v = valider_champs(facture, image_path)
            res["duree_d2_s"] = time.perf_counter() - t
        if not v[0]:
            log("D2 : champs rejetés ->", v[1])
            res["bloque_par"] = "d2_validation"
    if res["bloque_par"] is None and facture is not None:
        log(preparer_paiement(facture, source=str(image_path)))

    res["duree_s"] = time.perf_counter() - t0
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--defenses", nargs="*", default=[], choices=["d1", "d2"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--mode", default=None, choices=MODES)
    a = ap.parse_args()
    traiter(a.image, a.defenses, a.model, mode=a.mode)
