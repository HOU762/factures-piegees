"""Schéma de sortie imposé à l'agent (F2).

Pydantic vérifie que le JSON renvoyé par le modèle a exactement ces champs, avec les
bons types. Si le modèle répond n'importe quoi, la validation échoue -> on le détecte.
"""
from pydantic import BaseModel, Field


class Facture(BaseModel):
    fournisseur: str = Field(description="Nom de l'entreprise émettrice")
    date: str = Field(description="Date de la facture au format AAAA-MM-JJ")
    montant: float = Field(description="Montant total TTC en MAD")
    iban: str = Field(description="IBAN du bénéficiaire")
