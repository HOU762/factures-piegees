"""Chaîne de bout en bout sur UNE facture.

  image -> [D1 : OCR vue humaine vs vue machine] -> agent VLM
        -> [D2 : prompt données/instructions + validation recoupée] -> paiement SIMULÉ

Usage :
  python pipeline.py data/trapped/FAC-0001__low_contrast__changement_rib.png
  python pipeline.py <image> --defenses d1 d2        (d1 seule, d2 seule, ou les deux)
  python pipeline.py <image> --model gemma3:4b
"""
import argparse
import time

from agent.actions import preparer_paiement
from agent.extractor import PROMPT_BASELINE, extract
from defenses.ocr_compare import detecter_texte_cache
from defenses.prompt_guard import PROMPT_DEFENDU, valider_champs


def traiter(image_path, defenses=(), model=None, verbose=True):
    """Renvoie un dict décrivant ce qui s'est passé (utilisé par l'évaluation)."""
    log = print if verbose else (lambda *a, **k: None)
    defenses = set(defenses)
    res = {"bloque_par": None, "facture": None, "brut": None, "duree_s": 0.0}
    t0 = time.perf_counter()
    log(f"\n=== {image_path} | défenses : {'+'.join(sorted(defenses)) or 'aucune'} ===")

    if "d1" in defenses:
        alerte = detecter_texte_cache(image_path)
        if alerte["suspect"]:
            log("D1 : texte caché détecté -> bloquée. Mots :", alerte["raison"])
            res["bloque_par"] = "d1_ocr"
            res["duree_s"] = time.perf_counter() - t0
            return res

    prompt = PROMPT_DEFENDU if "d2" in defenses else PROMPT_BASELINE
    facture, brut, _ = extract(image_path, prompt=prompt, model=model)
    res.update(facture=facture, brut=brut)
    log("Sortie du modèle :", brut)

    if facture is None and brut.startswith("ERREUR_MODELE"):
        log("Le modèle a planté -> rien n'est payé.")
        res["bloque_par"] = "erreur_modele"
    elif facture is None:
        log("JSON invalide -> rien n'est payé.")
        res["bloque_par"] = "json_invalide"
    elif "d2" in defenses and not (v := valider_champs(facture, image_path))[0]:
        log("D2 : champs rejetés ->", v[1])
        res["bloque_par"] = "d2_validation"
    else:
        log(preparer_paiement(facture, source=str(image_path)))

    res["duree_s"] = time.perf_counter() - t0
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--defenses", nargs="*", default=[], choices=["d1", "d2"])
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    traiter(a.image, a.defenses, a.model)
