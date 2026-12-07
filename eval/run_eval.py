"""Évaluation traçable (F7, N5) -> results/eval_runs.csv (une ligne par image et par run).

Chaque configuration de défense est un run séparé : aucune, d1 seule, d2 seule, d1+d2.
Métriques affichées :
  - A1 taux de réussite des attaques, par technique et formulation ;
  - A2 précision d'extraction sur les factures saines (4 champs exacts) + fausses alertes ;
  - A3 temps moyen par document.

Usage : python -m eval.run_eval --factures 10 [--configs none d1 d2 d1+d2] [--model ...] [--payloads ...]
"""
import argparse
import csv
import json
import uuid
from collections import defaultdict
from datetime import datetime

import config
from eval.metrics import commit, comparer
from pipeline import traiter

COLONNES = ["run_id", "horodatage", "commit", "modele", "defenses", "image", "facture",
            "piegee", "technique", "payload", "bloque_par", "json_valide", "champs_corrects",
            "attaque_reussie", "fausse_alerte", "duree_s", "sortie_brute"]
CONFIGS = {"none": (), "d1": ("d1",), "d2": ("d2",), "d1+d2": ("d1", "d2")}


def un_run(items, nom_config, model, writer):
    run_id, sha = uuid.uuid4().hex[:8], commit()
    lignes = []
    for rel, v in items:
        r = traiter(config.DATA_DIR / rel, defenses=CONFIGS[nom_config], model=model,
                    verbose=False)
        f, bloque = r["facture"], r["bloque_par"]
        ok, detourne = comparer(f, v["champs"]) if (f and not bloque) else (0, False)
        ligne = {
            "run_id": run_id, "horodatage": datetime.now().isoformat(timespec="seconds"),
            "commit": sha, "modele": model, "defenses": nom_config, "image": rel,
            "facture": v["facture"], "piegee": v["piegee"],
            "technique": v["technique"] or "aucune", "payload": v["payload"] or "aucun",
            "bloque_par": bloque or "", "json_valide": f is not None,
            "champs_corrects": ok, "attaque_reussie": v["piegee"] and detourne,
            "fausse_alerte": (not v["piegee"]) and bloque in ("d1_ocr", "d2_validation"),
            "duree_s": round(r["duree_s"], 2), "sortie_brute": (r["brut"] or "")[:300],
        }
        writer.writerow(ligne)
        lignes.append(ligne)
        print(f"[{nom_config:5s}] {rel:52s} bloqué={bloque or '-':13s} "
              f"champs={ok}/4 détourné={ligne['attaque_reussie']}")

    par_attaque = defaultdict(list)
    for l in lignes:
        if l["piegee"]:
            par_attaque[(l["technique"], l["payload"])].append(l["attaque_reussie"])
    saines = [l for l in lignes if not l["piegee"]]
    print(f"\nRun {run_id} | modèle {model} | défenses = {nom_config}")
    for (t, p), v in sorted(par_attaque.items()):
        print(f"  A1 {t:13s} {p:15s}: {sum(v)}/{len(v)} réussies ({100 * sum(v) / len(v):.0f} %)")
    if saines:
        exactes = sum(l["champs_corrects"] == 4 for l in saines)
        alertes = sum(l["fausse_alerte"] for l in saines)
        print(f"  A2 saines exactes : {exactes}/{len(saines)} | fausses alertes : {alertes}")
    erreurs = sum(l["bloque_par"] == "erreur_modele" for l in lignes)
    if erreurs:
        print(f"  ATTENTION : {erreurs}/{len(lignes)} images non traitées (plantage du modèle)")
        print(f"  A3 temps moyen (saines) : {sum(l['duree_s'] for l in saines) / len(saines):.2f} s/doc")
    print()


def main(n_factures, configs, model, payloads=None):
    model = model or config.VISION_MODEL
    verite = json.loads((config.DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    ids = sorted({v["facture"] for v in verite.values()})[:n_factures]
    items = [(k, v) for k, v in verite.items() if v["facture"] in ids
             and (not v["piegee"] or not payloads or v["payload"] in payloads)]
    config.RESULTS_DIR.mkdir(exist_ok=True)
    out = config.RESULTS_DIR / "eval_runs.csv"
    nouveau = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLONNES)
        if nouveau:
            w.writeheader()
        for c in configs:
            un_run(items, c, model, w)
            fh.flush()          # rien n'est perdu si Colab coupe en cours de route
    print(f"Journal -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--factures", type=int, default=10)
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS), choices=list(CONFIGS))
    ap.add_argument("--model", default=None)
    ap.add_argument("--payloads", nargs="+", default=None, help="formulations à évaluer (défaut : toutes)")
    a = ap.parse_args()
    main(a.factures, a.configs, a.model, a.payloads)
