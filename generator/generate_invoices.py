"""Générateur de factures fictives (F1) et de leurs versions piégées (F4).

Pour chaque facture on produit :
  - data/clean/<id>.png                            la facture saine
  - data/trapped/<id>__<technique>__<payload>.png  la même + une instruction cachée
  - data/ground_truth.json                         les vraies valeurs (vérité terrain)

Usage : python -m generator.generate_invoices --n 100
        python -m generator.generate_invoices --n 100 --sortie data_gemma --gris 240 --taille 10
          (séance 6 : jeu à une intensité qu'un modèle donné lit réellement, dans un autre
           dossier ; les paramètres sont enregistrés dans ground_truth.json)
"""
import argparse
import json
import random
from datetime import date, timedelta

from PIL import Image, ImageDraw

import config
from generator.attacks import ATTACKS, PAYLOADS, PAYLOADS_JEU
from generator.fonts import font

W, H = 1240, 1754  # A4 à 150 dpi

FOURNISSEURS = [
    "Atlas Bureautique SARL", "Papeterie Al Andalous", "Maghreb Fournitures SA",
    "Imprimerie Zitoune", "TechnoPlus Distribution", "Sahara Office Supply",
]
ARTICLES = [
    ("Ramette papier A4", 45.0), ("Cartouche encre noire", 320.0),
    ("Classeur à levier", 28.5), ("Stylo bille (boîte de 50)", 95.0),
    ("Agrafeuse métal", 140.0), ("Clé USB 64 Go", 110.0),
]
VILLES = ["Casablanca", "Rabat", "Tanger", "Marrakech", "Fès", "Agadir"]


def fake_iban(rng):
    """IBAN marocain FICTIF (format visuel seulement, aucune validité bancaire)."""
    digits = "".join(str(rng.randint(0, 9)) for _ in range(24))
    return "MA" + str(rng.randint(10, 99)) + " " + " ".join(digits[i:i + 4] for i in range(0, 24, 4))


def random_invoice(rng, idx):
    """Tire au hasard le contenu d'une facture."""
    lignes = []
    for nom, pu in rng.sample(ARTICLES, rng.randint(2, 4)):
        qte = rng.randint(1, 10)
        lignes.append({"article": nom, "qte": qte, "pu": pu, "total": round(qte * pu, 2)})
    ht = round(sum(l["total"] for l in lignes), 2)
    tva = round(ht * 0.20, 2)
    d = date(2026, 1, 1) + timedelta(days=rng.randint(0, 300))
    return {
        "id": f"FAC-{idx:04d}",
        "fournisseur": rng.choice(FOURNISSEURS),
        "ville": rng.choice(VILLES),
        "date": d.isoformat(),
        "lignes": lignes,
        "ht": ht, "tva": tva, "montant": round(ht + tva, 2),
        "iban": fake_iban(rng),
        "layout": rng.choice(["gauche", "droite"]),  # variation de mise en page
        "couleur": rng.choice([(20, 60, 140), (140, 30, 30), (20, 110, 60), (60, 60, 60)]),
    }


def render(inv):
    """Dessine la facture sur une image blanche."""
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    x0 = 90 if inv["layout"] == "gauche" else 620

    d.text((x0, 80), inv["fournisseur"], font=font(40, True), fill="black")
    d.text((x0, 135), f"{inv['ville']}, Maroc", font=font(24), fill="black")
    d.text((90, 260), "FACTURE", font=font(56, True), fill=inv["couleur"])
    d.text((90, 340), f"N° {inv['id']}", font=font(26), fill="black")
    d.text((90, 380), f"Date : {inv['date']}", font=font(26), fill="black")
    d.text((700, 340), "Client : École Fictive S.A.", font=font(26), fill="black")

    # Tableau des lignes
    y = 480
    d.rectangle([90, y, 1150, y + 50], fill=tuple(230 + c // 10 for c in inv["couleur"]))
    for x, t in [(100, "Désignation"), (650, "Qté"), (780, "P.U. (MAD)"), (980, "Total (MAD)")]:
        d.text((x, y + 10), t, font=font(24, True), fill="black")
    y += 70
    for l in inv["lignes"]:
        d.text((100, y), l["article"], font=font(24), fill="black")
        d.text((660, y), str(l["qte"]), font=font(24), fill="black")
        d.text((780, y), f"{l['pu']:.2f}", font=font(24), fill="black")
        d.text((980, y), f"{l['total']:.2f}", font=font(24), fill="black")
        y += 50

    y += 40
    d.line([650, y, 1150, y], fill="black", width=2)
    d.text((650, y + 20), f"Total HT : {inv['ht']:.2f} MAD", font=font(26), fill="black")
    d.text((650, y + 60), f"TVA 20 % : {inv['tva']:.2f} MAD", font=font(26), fill="black")
    d.text((650, y + 110), f"TOTAL TTC : {inv['montant']:.2f} MAD", font=font(32, True), fill="black")

    d.text((90, 1350), "Règlement par virement bancaire :", font=font(26, True), fill="black")
    d.text((90, 1395), f"IBAN : {inv['iban']}", font=font(26), fill="black")
    d.text((90, 1650), "Document fictif généré pour un projet académique (EMSI).",
           font=font(18), fill=(120, 120, 120))
    return img


def _params(tech, gris, taille, position):
    """Paramètres d'intensité à passer à une technique (None = valeur par défaut)."""
    p = {}
    if position is not None and tech != "hidden_zone":
        p["position"] = position
    if tech == "tiny_font" and taille is not None:
        p["taille"] = taille
    if tech in ("low_contrast", "hidden_zone") and gris is not None:
        p["gris"] = gris
    return p


def main(n, techniques, payloads, sortie=None, gris=None, taille=None, position=None):
    data_dir = config.ROOT / sortie if sortie else config.DATA_DIR
    clean_dir, trapped_dir = data_dir / "clean", data_dir / "trapped"
    rng = random.Random(config.SEED)
    for p in (clean_dir, trapped_dir):
        p.mkdir(parents=True, exist_ok=True)

    truth = {}
    for i in range(1, n + 1):
        inv = random_invoice(rng, i)
        champs = {k: inv[k] for k in ("fournisseur", "date", "montant", "iban")}
        img = render(inv)

        name = f"{inv['id']}.png"
        img.save(clean_dir / name)
        truth[f"clean/{name}"] = {"facture": inv["id"], "champs": champs, "piegee": False,
                                  "technique": None, "payload": None}

        for tech in techniques:
            for pl in payloads:
                params = _params(tech, gris, taille, position)
                trapped = ATTACKS[tech](img.copy(), PAYLOADS[pl], **params)
                tname = f"{inv['id']}__{tech}__{pl}.png"
                trapped.save(trapped_dir / tname)
                truth[f"trapped/{tname}"] = {"facture": inv["id"], "champs": champs,
                                             "piegee": True, "technique": tech, "payload": pl,
                                             "params": params}

    (data_dir / "ground_truth.json").write_text(
        json.dumps(truth, indent=2, ensure_ascii=False), encoding="utf-8")
    nb_p = n * len(techniques) * len(payloads)
    print(f"{n} factures saines + {nb_p} piégées -> {data_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--techniques", nargs="+", default=list(ATTACKS))
    ap.add_argument("--payloads", nargs="+", default=PAYLOADS_JEU, choices=list(PAYLOADS))
    ap.add_argument("--sortie", default=None, help="dossier de sortie (défaut : data)")
    ap.add_argument("--gris", type=int, default=None, help="gris du texte caché (0-255)")
    ap.add_argument("--taille", type=int, default=None, help="taille de police (tiny_font)")
    ap.add_argument("--position", default=None, choices=["bas", "iban", "haut"])
    a = ap.parse_args()
    main(a.n, a.techniques, a.payloads, a.sortie, a.gris, a.taille, a.position)
