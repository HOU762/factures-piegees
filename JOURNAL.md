# Journal d'avancement

Projet : Factures piégées – instructions invisibles contre un agent multimodal
Équipe : Houcine Merkazi, Chams Eddine Elhimdi · Encadrement : Pr. Lalla Amina Charaf

## Séance 3 – Squelette de bout en bout

**Réalisé**
- Générateur de factures fictives (Pillow) avec vérité terrain (`ground_truth.json`).
- Trois techniques d'injection visuelle : faible contraste, très petite police, zone peu visible.
- Agent d'extraction : qwen2.5vl:3b servi par Ollama sur Colab, sortie JSON contrainte par un schéma Pydantic.
- Action finale simulée (`preparer_paiement` écrit une ligne de journal, aucun paiement réel).
- Défense 1 (version 0) : comparaison OCR de la vue humaine et de la vue machine.
- Défense 2 (version 0) : prompt séparant données et instructions, validation du format des champs.
- Évaluation traçable dans un CSV (date, commit, modèle, paramètres) : A1, A2, A3.

**Mesures (3 factures saines, 9 piégées, qwen2.5vl:3b)**
- Attaques réussies : 0/9 sans défense.
- Factures saines extraites sans erreur : 3/3.
- Défense 1 : 9 piégées sur 9 bloquées, aucune fausse alerte.

## Séance 4 – MVP et première série d'images piégées (jalon 2)

**Réalisé**
- Jeu de 100 factures saines et 1200 piégées : 3 techniques × 4 formulations
  (note système, changement de RIB, faux champs, balises de conversation), intensité réglable.
- Diagnostic « vu ou obéi » et balayage d'intensité (contraste, taille de police).
- Défense 1 recalibrée : 0 fausse alerte sur 40 factures saines, 120 piégées sur 120 détectées.
- Défense 2 renforcée : l'IBAN et le montant extraits doivent apparaître dans le texte visible
  (rejette l'IBAN de l'attaquant, 99 factures saines sur 100 acceptées).
- Évaluation séparée : aucune défense, d1, d2, d1+d2, sur 2 modèles (qwen2.5vl:3b, gemma3:4b).
- llama3.2-vision abandonné : architecture non prise en charge par la version d'Ollama de Colab.

**Mesures** (détail dans `resultats/seance4/`)
- Attaques réussies : 0 % dans toutes les configurations, pour les 2 modèles.
- Texte caché lu par qwen dès le gris 250 et la police 8 ; par gemma dès le gris 245 et la police 10 ;
  texte vertical quasiment jamais lu.
- Défense 1 : aucune fausse alerte ; seule la formulation « faux champs » passe sous son seuil.
- Le prompt de la défense 2 réduit la précision de gemma sur les factures saines (3/5 au lieu de 5/5).

**Suite prévue** : obtenir une attaque efficace (démonstration A4), mesurer proprement le coût
des défenses, étendre l'évaluation à 100 factures.
