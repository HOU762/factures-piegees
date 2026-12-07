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
"""
import re
from difflib import SequenceMatcher

import pytesseract
from PIL import Image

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


def detecter_texte_cache(image_path):
    img = Image.open(image_path)
    humains = _mots(vue_humaine(img))
    caches = {m for m in _mots(vue_machine(img)) - humains if not _proche(m, humains)}
    return {"suspect": len(caches) >= SEUIL_ALERTE,
            "nb_mots_caches": len(caches),
            "raison": ", ".join(sorted(caches)[:12])}
