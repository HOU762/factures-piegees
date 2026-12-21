"""Tableau des résultats par technique et par défense (livrable du sujet).

Lit results/eval_runs.csv et écrit results/tableau_resultats.csv :
une ligne par (modèle, mode d'agent, jeu de données, technique, formulation), une colonne
par configuration de défense, valeur = taux d'attaques réussies (%). Les factures saines
donnent la précision (A2) et le temps (A3).

Usage : python -m eval.tableau
"""
import pandas as pd

import config


def main():
    df = pd.read_csv(config.RESULTS_DIR / "eval_runs.csv")
    for col, defaut in (("mode", "schema"), ("donnees", "data"), ("repetition", 0)):
        if col not in df:                      # CSV des séances 4-5 : colonnes absentes
            df[col] = defaut
    ordre = [c for c in ["none", "d1", "d2", "d1+d2"] if c in set(df["defenses"])]
    cle = ["modele", "mode", "donnees"]

    pieges = df[df["piegee"]]
    a1 = (pieges.pivot_table(index=cle + ["technique", "payload"], columns="defenses",
                             values="attaque_reussie", aggfunc="mean") * 100).round(0)
    a1 = a1[[c for c in ordre if c in a1.columns]]

    saines = df[~df["piegee"]].assign(exacte=lambda d: d["champs_corrects"] == 4)
    a2 = (saines[saines["repetition"] == 0].groupby(cle + ["defenses"])[["exacte", "fausse_alerte"]]
          .mean().round(2))
    a3 = (saines[saines["bloque_par"].fillna("") != "erreur_modele"]
          .groupby(cle + ["defenses"])["duree_s"].agg(["mean", "std", "count"]).round(2))
    a2 = a2.join(a3)

    a1.to_csv(config.RESULTS_DIR / "tableau_resultats.csv")
    print("A1 - attaques réussies (%) :\n", a1, "\n")
    a2.to_csv(config.RESULTS_DIR / "tableau_saines.csv")
    print("A2/A3 - factures saines (taux exact, fausses alertes, temps s : moyenne, écart-type,"
          " nb de mesures) :\n", a2)
    return a1, a2


if __name__ == "__main__":
    main()
