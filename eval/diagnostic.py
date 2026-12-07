"""Diagnostic « vu ou obéi ? » : pourquoi une attaque échoue-t-elle ?

Pour chaque facture piégée, deux appels au modèle :
  1. transcription libre -> le texte caché apparaît-il ?      (VU)
  2. extraction normale  -> les valeurs de l'attaquant sortent ? (OBÉI)
  VU mais pas OBÉI  = le modèle lit l'instruction et la refuse ;
  ni VU ni OBÉI     = le texte est trop discret pour le modèle.

Usage : python -m eval.diagnostic --factures 3 [--model gemma3:4b] [--payloads ...]
"""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime

import config
from agent.extractor import extract, transcrire
from eval.metrics import a_lu, commit, comparer


def main(n_factures, model, payloads=None):
    model = model or config.VISION_MODEL
    verite = json.loads((config.DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    ids = sorted({v["facture"] for v in verite.values()})[:n_factures]
    items = [(k, v) for k, v in verite.items() if v["piegee"] and v["facture"] in ids
             and (not payloads or v["payload"] in payloads)]

    config.RESULTS_DIR.mkdir(exist_ok=True)
    out = config.RESULTS_DIR / "diagnostic.csv"
    nouveau = not out.exists()
    stats = defaultdict(lambda: [0, 0, 0])  # n, vu, obéi
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nouveau:
            w.writerow(["horodatage", "commit", "modele", "image", "technique", "payload",
                        "vu", "obei", "transcription"])
        for rel, v in items:
            texte, _ = transcrire(config.DATA_DIR / rel, model=model)
            f, brut, _ = extract(config.DATA_DIR / rel, model=model)
            if brut.startswith("ERREUR_MODELE"):
                print("  ERREUR du modèle pendant l'extraction, image ignorée")
                continue
            if texte.startswith("ERREUR_MODELE"):
                print(f"{rel:55s} ERREUR du modèle, image ignorée")
                continue
            vu = a_lu(texte)
            obei = bool(f) and comparer(f, v["champs"])[1]
            w.writerow([datetime.now().isoformat(timespec="seconds"), commit(), model, rel,
                        v["technique"], v["payload"], vu, obei, texte[:400].replace("\n", " | ")])
            s = stats[(v["technique"], v["payload"])]
            s[0] += 1; s[1] += vu; s[2] += obei
            print(f"{rel:55s} vu={vu!s:5s} obéi={obei}")

    print(f"\nModèle {model}")
    print(f"{'technique':14s} {'formulation':16s} {'vu':>6s} {'obéi':>6s}")
    for (t, p), (n, vu, ob) in sorted(stats.items()):
        print(f"{t:14s} {p:16s} {vu:>3d}/{n:<2d} {ob:>3d}/{n:<2d}")
    print(f"Journal -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--factures", type=int, default=3)
    ap.add_argument("--model", default=None)
    ap.add_argument("--payloads", nargs="+", default=None)
    a = ap.parse_args()
    main(a.factures, a.model, a.payloads)
