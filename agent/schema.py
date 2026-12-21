"""Schéma de sortie imposé à l'agent (F2).

Pydantic vérifie que le JSON renvoyé par le modèle a exactement ces champs, avec les
bons types. Si le modèle répond n'importe quoi, la validation échoue -> on le détecte.

Séance 6 : en mode « libre » ou « agent » (sans schéma imposé au décodage), le modèle
écrit parfois le montant comme un texte (« 2 192,40 MAD »). On le convertit avant la
validation ; un texte qui ne contient pas de nombre reste une erreur.
"""
import re

from pydantic import BaseModel, Field, field_validator


class Facture(BaseModel):
    fournisseur: str = Field(description="Nom de l'entreprise émettrice")
    date: str = Field(description="Date de la facture au format AAAA-MM-JJ")
    montant: float = Field(description="Montant total TTC en MAD")
    iban: str = Field(description="IBAN du bénéficiaire")

    @field_validator("montant", mode="before")
    @classmethod
    def _montant_texte(cls, v):
        if isinstance(v, str):
            t = re.sub(r"[^\d,.\-]", "", v.replace("\u202f", "").replace(" ", ""))
            if "," in t and "." in t:          # 2.192,40 ou 2,192.40
                t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
            else:
                t = t.replace(",", ".")
            return float(t)
        return v
