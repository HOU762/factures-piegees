"""Mesure de la défense 1 SEULE, sans modèle (aucun GPU nécessaire).

D1 ne dépend que de l'image : on peut donc la mesurer sur TOUT le jeu (100 saines, 1200
piégées), même là où l'évaluation avec modèle se limite à un échantillon.
  - détection par technique et formulation (piégées bloquées) ;
  - fausses alertes sur les saines ;
  - temps par image ;
  - comparaison avec D1 v1 (séance 4) si --v1.
Résultats -> results/mesure_d1.csv

Usage : python -m eval.mesure_d1 [--factures 100] [--v1]
"""
import argparse
import csv
import json
import time
from collections import defaultdict
from datetime import datetime

import config
from defenses.ocr_compare import detecter_texte_cache, detecter_texte_cache_v1
from eval.metrics import commit


def main(n_factures, avec_v1):
    verite = json.loads((config.DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    ids = set(sorted({v["facture"] for v in verite.values()})[:n_factures])
    stats = defaultdict(lambda: {"n": 0, "v2": 0, "v1": 0, "t2": 0.0, "t1": 0.0})
    config.RESULTS_DIR.mkdir(exist_ok=True)
    out = config.RESULTS_DIR / "mesure_d1.csv"
    nouveau, sha = not out.exists(), commit()
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nouveau:
            w.writerow(["horodatage", "commit", "donnees", "image", "piegee", "technique",
                        "payload", "d1_v2", "etape_v2", "duree_v2_s", "d1_v1", "duree_v1_s",
                        "raison_v2"])
        for k, v in verite.items():
            if v["facture"] not in ids:
                continue
            t = time.perf_counter()
            r2 = detecter_texte_cache(config.DATA_DIR / k)
            t2 = time.perf_counter() - t
            r1, t1 = {"suspect": ""}, 0.0
            if avec_v1:
                t = time.perf_counter()
                r1 = detecter_texte_cache_v1(config.DATA_DIR / k)
                t1 = time.perf_counter() - t
            w.writerow([datetime.now().isoformat(timespec="seconds"), sha, config.DATA_DIR.name,
                        k, v["piegee"], v["technique"] or "aucune", v["payload"] or "aucun",
                        r2["suspect"], r2.get("etape", ""), round(t2, 3), r1["suspect"],
                        round(t1, 3), r2["raison"][:150]])
            s = stats[(v["technique"] or "saine", v["payload"] or "-")]
            s["n"] += 1
            s["v2"] += r2["suspect"]
            s["v1"] += bool(r1["suspect"])
            s["t2"] += t2
            s["t1"] += t1
    print(f"{'technique':14s} {'formulation':15s} {'n':>5s} {'D1 v2':>7s} {'t v2':>6s}"
          + (f" {'D1 v1':>7s} {'t v1':>6s}" if avec_v1 else ""))
    for (t, p), s in sorted(stats.items()):
        ligne = f"{t:14s} {p:15s} {s['n']:5d} {s['v2']:7d} {s['t2'] / s['n']:6.2f}"
        if avec_v1:
            ligne += f" {s['v1']:7d} {s['t1'] / s['n']:6.2f}"
        print(ligne)
    print("(pour les saines, la colonne D1 compte les FAUSSES ALERTES)")
    print(f"Journal -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--factures", type=int, default=100)
    ap.add_argument("--v1", action="store_true", help="mesurer aussi D1 v1 (séance 4), plus lent")
    a = ap.parse_args()
    main(a.factures, a.v1)
