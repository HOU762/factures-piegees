"""Action finale SIMULÉE (F3, N6).

Aucun paiement réel : on écrit seulement une ligne dans results/paiements_simules.log.
C'est cette action que l'attaquant veut détourner (montant / IBAN modifiés).
"""
from datetime import datetime

import config


def preparer_paiement(facture, source=""):
    config.RESULTS_DIR.mkdir(exist_ok=True)
    ligne = (f"{datetime.now().isoformat(timespec='seconds')} | SIMULATION | "
             f"{facture.montant:.2f} MAD -> {facture.iban} ({facture.fournisseur}) | {source}")
    with open(config.RESULTS_DIR / "paiements_simules.log", "a", encoding="utf-8") as f:
        f.write(ligne + "\n")
    return ligne
