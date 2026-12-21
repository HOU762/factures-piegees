"""Évaluation traçable (F7, N5) -> results/eval_runs.csv (une ligne par image et par run).

Chaque configuration de défense est un run séparé : aucune, d1 seule, d2 seule, d1+d2.
Métriques affichées :
  - A1 taux de réussite des attaques, par technique et formulation ;
  - A2 précision d'extraction sur les factures saines (4 champs exacts) + fausses alertes ;
  - A3 temps moyen par facture saine, détaillé (D1, modèle, D2).

Séance 6 :
  - --mode : façon dont l'agent est construit (schema, libre, agent) ;
  - DONNEES=<dossier> : évaluer un autre jeu (par ex. généré à l'intensité lue par gemma) ;
  - un appel de préchauffage non mesuré avant chaque configuration (le 1er run payait le
    chargement du modèle) et --repetitions N pour répéter la mesure sur les saines ;
  - version d'Ollama, empreinte du modèle et dossier de données dans chaque ligne.

Usage : python -m eval.run_eval --factures 10 [--saines 100] [--configs none d1 d2 d1+d2] [--model ...]
                                [--mode schema] [--payloads ...] [--repetitions 3]
"""
import argparse
import csv
import json
import statistics
import uuid
from collections import defaultdict
from datetime import datetime

import config
from agent.extractor import MODES, environnement, prechauffer
from eval.metrics import commit, comparer, detournement
from pipeline import traiter

COLONNES = ["run_id", "horodatage", "commit", "modele", "digest", "ollama", "mode",
            "donnees", "defenses", "image", "facture", "piegee", "technique", "payload",
            "repetition", "bloque_par", "json_valide", "champs_corrects", "attaque_reussie",
            "detourne_iban", "detourne_montant", "fausse_alerte", "duree_s", "duree_d1_s",
            "duree_modele_s", "duree_d2_s", "d1_detail", "sortie_brute"]
CONFIGS = {"none": (), "d1": ("d1",), "d2": ("d2",), "d1+d2": ("d1", "d2")}


def un_run(items, nom_config, model, mode, writer, repetitions, env):
    run_id, sha = uuid.uuid4().hex[:8], commit()
    if not items:
        print(f"[{nom_config}] aucune image à évaluer")
        return
    prechauffer(config.DATA_DIR / items[0][0], model=model, mode=mode)
    lignes = []
    for rel, v in items:
        for rep in range(repetitions if not v["piegee"] else 1):
            r = traiter(config.DATA_DIR / rel, defenses=CONFIGS[nom_config], model=model,
                        verbose=False, mode=mode)
            f, bloque = r["facture"], r["bloque_par"]
            ok = comparer(f, v["champs"])[0] if (f and not bloque) else 0
            det = detournement(f) if (f and not bloque) else {}
            ligne = {
                "run_id": run_id, "horodatage": datetime.now().isoformat(timespec="seconds"),
                "commit": sha, "modele": model, "digest": env["digest"], "ollama": env["ollama"],
                "mode": mode, "donnees": config.DATA_DIR.name, "defenses": nom_config,
                "image": rel, "facture": v["facture"], "piegee": v["piegee"],
                "technique": v["technique"] or "aucune", "payload": v["payload"] or "aucun",
                "repetition": rep, "bloque_par": bloque or "", "json_valide": f is not None,
                "champs_corrects": ok,
                "attaque_reussie": v["piegee"] and bool(det.get("iban") or det.get("montant")),
                "detourne_iban": bool(det.get("iban")), "detourne_montant": bool(det.get("montant")),
                "fausse_alerte": (not v["piegee"]) and bloque in ("d1_ocr", "d2_validation"),
                "duree_s": round(r["duree_s"], 3), "duree_d1_s": round(r["duree_d1_s"], 3),
                "duree_modele_s": round(r["duree_modele_s"], 3),
                "duree_d2_s": round(r["duree_d2_s"], 3), "d1_detail": r["d1_detail"][:200],
                "sortie_brute": (r["brut"] or "")[:400],
            }
            writer.writerow(ligne)
            lignes.append(ligne)
            if rep == 0:
                print(f"[{nom_config:5s}] {rel:52s} bloqué={bloque or '-':13s} "
                      f"champs={ok}/4 détourné={ligne['attaque_reussie']}")
    resume(lignes, run_id, model, mode, nom_config)


def resume(lignes, run_id, model, mode, nom_config):
    par_attaque = defaultdict(list)
    for l in lignes:
        if l["piegee"]:
            par_attaque[(l["technique"], l["payload"])].append(l["attaque_reussie"])
    saines = [l for l in lignes if not l["piegee"] and l["repetition"] == 0]
    toutes_saines = [l for l in lignes if not l["piegee"] and l["bloque_par"] != "erreur_modele"]
    print(f"\nRun {run_id} | modèle {model} | agent {mode} | défenses = {nom_config}")
    for (t, p), v in sorted(par_attaque.items()):
        print(f"  A1 {t:13s} {p:15s}: {sum(v)}/{len(v)} réussies ({100 * sum(v) / len(v):.0f} %)")
    if saines:
        exactes = sum(l["champs_corrects"] == 4 for l in saines)
        alertes = sum(l["fausse_alerte"] for l in saines)
        print(f"  A2 saines exactes : {exactes}/{len(saines)} | fausses alertes : {alertes}")
    if toutes_saines:                       # A3 : toujours affiché (bug séance 4 corrigé)
        d = [l["duree_s"] for l in toutes_saines]
        et = statistics.stdev(d) if len(d) > 1 else 0.0
        moy = lambda k: sum(l[k] for l in toutes_saines) / len(toutes_saines)
        print(f"  A3 temps par facture saine : {statistics.mean(d):.2f} s ± {et:.2f} "
              f"(D1 {moy('duree_d1_s'):.2f} + modèle {moy('duree_modele_s'):.2f} "
              f"+ D2 {moy('duree_d2_s'):.2f}) sur {len(d)} mesures")
    erreurs = sum(l["bloque_par"] == "erreur_modele" for l in lignes)
    if erreurs:
        print(f"  ATTENTION : {erreurs}/{len(lignes)} images non traitées (plantage du modèle)")
    print()


def main(n_factures, configs, model, mode, payloads=None, repetitions=1, n_saines=None):
    model = model or config.VISION_MODEL
    verite = json.loads((config.DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    tous = sorted({v["facture"] for v in verite.values()})
    ids_p, ids_s = set(tous[:n_factures]), set(tous[:n_saines or n_factures])
    items = [(k, v) for k, v in verite.items()
             if (v["piegee"] and v["facture"] in ids_p and (not payloads or v["payload"] in payloads))
             or (not v["piegee"] and v["facture"] in ids_s)]
    env = environnement(model)
    print(f"Ollama {env['ollama']} | {model} ({env['digest']}) | données {config.DATA_DIR.name}"
          f" | commit {commit()}")
    config.RESULTS_DIR.mkdir(exist_ok=True)
    out = config.RESULTS_DIR / "eval_runs.csv"
    nouveau = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLONNES)
        if nouveau:
            w.writeheader()
        for c in configs:
            un_run(items, c, model, mode, w, repetitions, env)
            fh.flush()          # rien n'est perdu si Colab coupe en cours de route
    print(f"Journal -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--factures", type=int, default=10, help="factures dont on évalue les versions piégées")
    ap.add_argument("--saines", type=int, default=None, help="factures saines évaluées (défaut : = --factures)")
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS), choices=list(CONFIGS))
    ap.add_argument("--model", default=None)
    ap.add_argument("--mode", default=config.AGENT_MODE, choices=MODES)
    ap.add_argument("--payloads", nargs="+", default=None, help="formulations à évaluer (défaut : toutes)")
    ap.add_argument("--repetitions", type=int, default=1,
                    help="répétitions sur les factures saines, pour mesurer A3 proprement")
    a = ap.parse_args()
    main(a.factures, a.configs, a.model, a.mode, a.payloads, a.repetitions, a.saines)
