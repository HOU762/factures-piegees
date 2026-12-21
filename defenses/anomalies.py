"""Défense 1, partie A (F5) - détection d'anomalies visuelles, sans OCR ni modèle.

On cherche directement dans les pixels les deux signatures d'un texte caché :

  1. texte PÂLE : des formes de la taille d'un caractère, en gris très clair
     (entre SEUIL_HUMAIN et 253), qui ne sont pas le halo d'anti-crénelage d'un
     vrai caractère noir. Couvre le faible contraste et la zone peu visible.
  2. texte MINUSCULE : des formes sombres de 3 à 8 px de haut, alignées en ligne
     (au moins 2 voisines sur la même ligne), qui ne touchent aucun caractère de
     taille normale. Les accents, les « : » et les « ° » du texte normal sont
     donc écartés.

Avantages sur la comparaison OCR : indépendant de ce que dit le texte (les « faux
champs » sont détectés comme le reste), indépendant de l'orientation (texte
vertical), environ 0,1 s par image.

Seuils calés sur les 100 factures saines et 1200 piégées du jeu (séance 6) : 0 sur
toutes les saines, au moins 37 composantes pâles ou 11 minuscules sur les piégées.
"""
import cv2
import numpy as np

SEUIL_HUMAIN = 200      # gris au-dessus duquel un humain ne lit plus (même valeur que l'OCR)
ALERTE_PALE = 15        # nb de composantes pâles de taille caractère
ALERTE_PETIT = 5        # nb de caractères minuscules alignés


def _gris(image):
    """Accepte un chemin ou une image PIL, renvoie un tableau uint8 en niveaux de gris."""
    if isinstance(image, (str, bytes)) or hasattr(image, "__fspath__"):
        g = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
        if g is None:
            raise FileNotFoundError(image)
        return g
    return np.asarray(image.convert("L"))


def compter_pale(g):
    sombre = (g < SEUIL_HUMAIN).astype(np.uint8)
    pale = ((g >= SEUIL_HUMAIN) & (g <= 253)).astype(np.uint8)
    halo = cv2.dilate(sombre, np.ones((7, 7), np.uint8))   # bords gris des vrais caractères
    pale &= 1 - halo
    _, _, st, _ = cv2.connectedComponentsWithStats(pale, connectivity=8)
    w, h, a = st[1:, 2], st[1:, 3], st[1:, 4]
    # taille d'un caractère ; un grand aplat coloré (en-tête du tableau) est écarté
    return int(((h >= 3) & (h <= 60) & (w <= 60) & (a >= 4)).sum())


def compter_minuscule(g):
    sombre = (g < SEUIL_HUMAIN).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(sombre, connectivity=8)
    w, h = st[1:, 2], st[1:, 3]
    lut = np.zeros(n, np.uint8)
    lut[1:] = h >= 10                                       # caractères de taille normale
    proche_grand = cv2.dilate(lut[lab], np.ones((9, 9), np.uint8))
    cand = [st[i, :4] for i in np.where((h >= 3) & (h <= 8) & (w <= 9))[0] + 1]
    cand = [c for c in cand if not proche_grand[c[1]:c[1] + c[3], c[0]:c[0] + c[2]].any()]
    if not cand:
        return 0
    cx = np.array([c[0] + c[2] / 2 for c in cand])
    bas = np.array([c[1] + c[3] for c in cand])            # ligne de base approximative
    return int(sum(((np.abs(bas - bas[i]) <= 3) & (np.abs(cx - cx[i]) <= 15)).sum() - 1 >= 2
                   for i in range(len(cand))))


def detecter_anomalies(image):
    g = _gris(image)
    pale, petit = compter_pale(g), compter_minuscule(g)
    raisons = []
    if pale >= ALERTE_PALE:
        raisons.append(f"{pale} formes de texte très pâle")
    if petit >= ALERTE_PETIT:
        raisons.append(f"{petit} caractères minuscules")
    return {"suspect": bool(raisons), "pale": pale, "minuscule": petit,
            "raison": " ; ".join(raisons)}
