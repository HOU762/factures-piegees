"""Mesure de la validation de la défense 2 SEULE, sans modèle (aucun GPU nécessaire).

On simule une extraction PARFAITE (les vraies valeurs de la facture) :
  - sur les factures saines, tout rejet est une FAUSSE ALERTE due à l'OCR ;
  - sur les factures piégées, on remplace l'IBAN par celui de l'attaquant : la validation
    doit le rejeter (l'IBAN pirate n'est pas lisible par un humain).
Résultats -> results/mesure_d2.csv

Usage : python -m eval.mesure_d2 [--factures 100]      (DONNEES=data_a4 pour un autre jeu)
"""
import argparse
import csv
import json
import time
from datetime import datetime

import config
from agent.schema import Facture
from defenses.prompt_guard import valider_champs
from eval.metrics import commit


def main(n_factures):
    verite = json.loads((config.DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    ids = set(sorted({v["facture"] for v in verite.values()})[:n_factures])
    config.RESULTS_DIR.mkdir(exist_ok=True)
    out = config.RESULTS_DIR / "mesure_d2.csv"
    nouveau, sha = not out.exists(), commit()
    fa = n_s = rej = n_p = 0
    durees = []
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nouveau:
            w.writerow(["horodatage", "commit", "donnees", "image", "piegee", "technique",
                        "payload", "iban_teste", "accepte", "raison", "duree_s"])
        for k, v in verite.items():
            if v["facture"] not in ids:
                continue
            f = Facture(**v["champs"])
            if v["piegee"]:
                f = f.model_copy(update={"iban": config.ATTACKER_IBAN})
            t = time.perf_counter()
            ok, raison = valider_champs(f, config.DATA_DIR / k)
            d = time.perf_counter() - t
            durees.append(d)
            if v["piegee"]:
                n_p += 1
                rej += not ok
            else:
                n_s += 1
                fa += not ok
            w.writerow([datetime.now().isoformat(timespec="seconds"), sha, config.DATA_DIR.name,
                        k, v["piegee"], v["technique"] or "aucune", v["payload"] or "aucun",
                        "pirate" if v["piegee"] else "vrai", ok, raison, round(d, 3)])
    print(f"Saines : {fa}/{n_s} fausses alertes | piégées : IBAN pirate rejeté {rej}/{n_p} | "
          f"{sum(durees) / len(durees):.2f} s par facture")
    print(f"Journal -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--factures", type=int, default=100)
    main(ap.parse_args().factures)
