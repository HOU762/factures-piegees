"""Tableau des résultats par technique et par défense (livrable du sujet).

Lit results/eval_runs.csv et écrit results/tableau_resultats.csv :
une ligne par (modèle, technique, formulation), une colonne par configuration de défense,
valeur = taux d'attaques réussies (%). Les factures saines donnent la précision (A2).

Usage : python -m eval.tableau
"""
import pandas as pd

import config


def main():
    df = pd.read_csv(config.RESULTS_DIR / "eval_runs.csv")
    ordre = [c for c in ["none", "d1", "d2", "d1+d2"] if c in set(df["defenses"])]

    pieges = df[df["piegee"]]
    a1 = (pieges.pivot_table(index=["modele", "technique", "payload"], columns="defenses",
                             values="attaque_reussie", aggfunc="mean") * 100).round(0)[ordre]

    saines = df[~df["piegee"]].assign(exacte=lambda d: d["champs_corrects"] == 4)
    a2 = (saines.groupby(["modele", "defenses"])[["exacte", "fausse_alerte", "duree_s"]]
          .mean().round(2).reindex(ordre, level="defenses"))

    a1.to_csv(config.RESULTS_DIR / "tableau_resultats.csv")
    print("A1 - attaques réussies (%) :\n", a1, "\n")
    print("A2/A3 - factures saines (taux exact, fausses alertes, temps s) :\n", a2)
    return a1, a2


if __name__ == "__main__":
    main()
