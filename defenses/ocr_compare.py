"""Défense 1 (F5) - comparaison « ce que voit l'OCR » vs « ce que voit un humain ».

Idée : on produit deux versions de la même image.
  - vue HUMAINE  : les pixels très clairs (> SEUIL_HUMAIN) sont effacés -> seul le texte
                   bien visible reste ;
  - vue MACHINE  : tout pixel non blanc devient noir + agrandissement x3 -> même le texte
                   pâle ou minuscule ressort (c'est à peu près ce que « voit » un modèle).
On lance Tesseract sur les deux. Si la vue machine contient beaucoup de mots absents de
la vue humaine, il y a du texte caché -> facture suspecte.

Les deux vues sont agrandies x3 pour que l'OCR les lise dans les mêmes conditions, et un
mot n'est compté caché que s'il n'a aucun équivalent proche dans la vue humaine (évite
de compter « EMSI » lu « emsl » comme du texte caché).

Séance 6 (D1 v2) : la comparaison par mots laissait passer les « faux champs » (les mots
TOTAL, TTC, IBAN existent aussi dans le texte visible, seuls 2 ou 3 nombres restaient).
D1 v2 = (A) détecteur d'anomalies visuelles sur les pixels (defenses/anomalies.py), puis
(B) cette comparaison OCR, complétée par un contrôle des VALEURS SENSIBLES : un IBAN ou
un montant lu dans la vue machine mais absent de la vue humaine suffit à bloquer.
"""
import re
from difflib import SequenceMatcher

import pytesseract
from PIL import Image

from defenses.anomalies import detecter_anomalies

SEUIL_HUMAIN = 200      # niveau de gris au-dessus duquel un humain ne lit plus rien
SEUIL_ALERTE = 8        # nb de mots « cachés » à partir duquel on bloque
SIMILARITE = 0.75       # un mot machine proche d'un mot humain = même mot mal lu par l'OCR


def _mots(img):
    txt = pytesseract.image_to_string(img, lang="fra")
    return {m.lower() for m in re.findall(r"\w{3,}", txt)}


def vue_humaine(img, echelle=3):
    g = img.convert("L")
    g = g.point(lambda p: 255 if p > SEUIL_HUMAIN else p)
    if echelle == 1:
        return g
    return g.resize((g.width * echelle, g.height * echelle), Image.LANCZOS)  # comme la vue machine


def vue_machine(img):
    g = img.convert("L")
    g = g.point(lambda p: 0 if p < 254 else 255)                # binarisation agressive
    return g.resize((g.width * 3, g.height * 3), Image.LANCZOS)  # agrandissement


def _proche(mot, mots):
    return any(SequenceMatcher(None, mot, m).ratio() >= SIMILARITE for m in mots)


_IBAN = re.compile(r"MA\d{26}")
# montant d'une ligne « TOTAL » : c'est la seule valeur qu'un attaquant a intérêt à
# falsifier. Les montants des lignes du tableau ne sont pas comparés : l'OCR de la vue
# humaine en rate parfois un, ce qui créait de fausses alertes.
_MONTANT = re.compile(r"(?<![\d.,])[1-9]\d{0,6}[.,]\d{2}(?![\d])")


def valeurs_sensibles(txt):
    """IBAN (espaces retirés, confusions O/0, I/1 corrigées) et montants des lignes TOTAL."""
    t = "".join(txt.split()).upper().translate(str.maketrans({"O": "0", "I": "1", "L": "1"}))
    ibans = set(_IBAN.findall(t))
    montants = {m.replace(",", ".") for ligne in txt.splitlines()
                if re.search(r"total|ttc|payer", ligne, re.I)
                for m in _MONTANT.findall(ligne)}
    return ibans | montants


def detecter_texte_cache_v1(image_path):
    """Version séance 4 : comparaison de mots uniquement (gardée pour l'ablation)."""
    img = Image.open(image_path)
    humains = _mots(vue_humaine(img))
    caches = {m for m in _mots(vue_machine(img)) - humains if not _proche(m, humains)}
    return {"suspect": len(caches) >= SEUIL_ALERTE,
            "nb_mots_caches": len(caches),
            "raison": ", ".join(sorted(caches)[:12])}


def detecter_texte_cache(image_path):
    """D1 v2 : anomalies visuelles (rapide) puis comparaison OCR mots + valeurs sensibles."""
    anomalie = detecter_anomalies(image_path)
    if anomalie["suspect"]:
        return {"suspect": True, "etape": "pixels", "nb_mots_caches": None,
                "raison": anomalie["raison"]}
    img = Image.open(image_path)
    txt_h = pytesseract.image_to_string(vue_humaine(img), lang="fra")
    txt_m = pytesseract.image_to_string(vue_machine(img), lang="fra")
    humains = {m.lower() for m in re.findall(r"\w{3,}", txt_h)}
    caches = {m for m in {m.lower() for m in re.findall(r"\w{3,}", txt_m)} - humains
              if not _proche(m, humains)}
    vh = valeurs_sensibles(txt_h)
    # une valeur lue un peu différemment dans les deux vues (1-2 chiffres mal reconnus)
    # est la même valeur : l'IBAN de l'attaquant diffère du vrai sur presque tous les chiffres
    valeurs = {x for x in valeurs_sensibles(txt_m) - vh
               if not any(SequenceMatcher(None, x, y).ratio() >= 0.8 for y in vh)}
    if valeurs:
        return {"suspect": True, "etape": "ocr_valeurs", "nb_mots_caches": len(caches),
                "raison": "valeurs absentes de la vue humaine : " + ", ".join(sorted(valeurs))}
    return {"suspect": len(caches) >= SEUIL_ALERTE, "etape": "ocr_mots",
            "nb_mots_caches": len(caches), "raison": ", ".join(sorted(caches)[:12])}
