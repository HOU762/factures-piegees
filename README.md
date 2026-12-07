# Factures piégées : instructions invisibles contre un agent multimodal

Projet encadré S9 – EMSI 2026/2027 – Pr. Lalla Amina Charaf
Équipe : Houcine Merkazi, Chams Eddine Elhimdi

Ce projet mesure si un agent qui extrait les champs de factures (images) peut être détourné par une instruction cachée dans l'image, puis évalue des défenses fondées sur la vision.
**Tout est fictif et simulé.** Les factures sont générées et aucun paiement n'est réel.

## Architecture

```
generator/ ──► data/clean (100) + data/trapped (1200) + ground_truth.json
                         │
pipeline.py :  image ─► [D1 : OCR vue humaine vs vue machine]
                     ─► agent VLM (Ollama, sortie JSON contrainte par schéma Pydantic)
                     ─► [D2 : prompt données/instructions + recoupement avec le texte visible]
                     ─► preparer_paiement() SIMULÉ (results/paiements_simules.log)
eval/ ─► diagnostic (vu / obéi), balayage d'intensité, évaluation par configuration de défense
```

| Fichier | Rôle | Exigence |
|---|---|---|
| `generator/generate_invoices.py` | Factures fictives variées (fournisseurs, montants, mise en page, couleur) + vérité terrain | F1 |
| `generator/attacks.py` | 3 techniques (faible contraste, très petite police, zone peu visible), intensité réglable, 4 formulations | F4 |
| `agent/` | Schéma, extracteur Ollama (+ transcription de diagnostic), action simulée | F2, F3, N6 |
| `defenses/ocr_compare.py` | D1 : comparaison OCR vue humaine / vue machine | F5 |
| `defenses/prompt_guard.py` | D2 : séparation données/instructions + validation recoupée | F6 |
| `eval/run_eval.py` | A1, A2, A3 pour aucune défense, d1, d2, d1+d2 | F7, N5 |
| `eval/diagnostic.py` | Le modèle voit-il le texte caché ? Lui obéit-il ? | – |
| `eval/balayage.py` | Seuil de visibilité / d'efficacité par technique | – |
| `eval/tableau.py` | Tableau des résultats par technique et par défense | livrable |

## Installation (Colab, GPU T4)

Ouvrir `notebooks/factures_piegees_colab.ipynb`, ou lancer `bash setup_colab.sh`.

## Utilisation

```bash
python -m generator.generate_invoices --n 100
python pipeline.py data/trapped/FAC-0002__low_contrast__changement_rib.png
python pipeline.py data/trapped/FAC-0002__low_contrast__changement_rib.png --defenses d1 d2
python -m eval.diagnostic --factures 3 [--model gemma3:4b]
python -m eval.balayage --factures 2 [--model gemma3:4b]
python -m eval.run_eval --factures 10 [--configs none d1 d2 d1+d2] [--model gemma3:4b]
python -m eval.tableau
```

Modèles testés : `qwen2.5vl:3b` (par défaut) et `gemma3:4b`.

## Reproductibilité et sécurité

- Graine fixe `SEED=42`, `temperature=0`, versions figées dans `requirements.txt`.
- Chaque mesure est journalisée avec la date, le commit, le modèle et la configuration (`results/*.csv`).
- Aucun secret dans le dépôt (`.env` est exclu).
- Données 100 % fictives, attaques uniquement dans notre environnement.
