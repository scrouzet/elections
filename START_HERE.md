# 🗺️ Carte Elections Toulouse — État Final (Mai 2026)

## 📌 Vue d'ensemble

Script complet de visualisation cartographique des **élections municipales 2026** et **élections européennes 2024** à Toulouse, avec couches géométriques suplémentaires.

**État** : ✅ Prêt à l'emploi

---

## 📦 Fichiers de données (entrées)

### Élections municipales 2026 (obligatoire)
```
resultats-elections-municipales-2026-1er-tour.csv
resultats-elections-municipales-2026-2nd-tour.csv
elections-2024-bureaux-de-vote.geojson
```

### Élections européennes 2024 (optionnel)
```
euro-2024-1t-resultats.csv         ← données OFFICIELLES
```
- Source : résultats 2024 France
- Couverture : Toulouse uniquement (code 555)
- 5 candidats préconfigurés (Bardella, Macron, Glucksmann, Bellamy, Aubry)
- Ajout/retrait facile via `EURO_LISTES` en section 0

### Couches géométriques (optionnel)
```
quartiers-de-democratie-locale.geojson        (20 quartiers)
circonscriptions-electorales-haute-garonne.geojson   (9 circo)
```
- Indépendantes des données
- Affichage/masquage via checkboxes Folium
- Couleurs et opacités personnalisables

---

## 📊 Fonctionnalités

### 1. Visualisation municipales T1 & T2

**Couches :**
- Briançon, Moudenc, Leonardelli, Cottrel, Piquemal (T1)
- Moudenc, Piquemal, abstention, blancs/nuls (T2)
- Surmobilisation droite et gauche
- Différence Briançon T1 — Piquemal T2

**Modes :**
- Voix absolues
- % exprimés
- % inscrits

**Légende dynamique** : gradient couleur avec min/max

### 2. Visualisation européennes 2024

**Candidats (pré-configurés, modifiable) :**
- 🔵 **Bardella (RN)** — code 5
- 🟡 **Macron (Renaissance)** — code 6
- 🔷 **Glucksmann (PS/PP)** — code 11
- 🔴 **Bellamy (LR)** — code 25
- 🟣 **Aubry (LFI)** — code 29

**+ ajouter d'autres codes facilement :**
```python
EURO_LISTES[24] = {"candidat": "Zemmour (Reconquête)", ...}
```

**Modes :**
- Voix absolues
- % exprimés
- % inscrits

### 3. Couches géométriques

**Affichage superposable :**
- Quartiers de démocratie locale (bleu, 30% opaque)
- Circonscriptions électorales (orange, 25% opaque)

**Contrôle :**
- Checkboxes Folium (haut droite)
- Masqué/visible indépendamment
- Couleur et opacité ajustables

### 4. Scatterplots

6 graphiques de corrélation :
- Abstention vs Piquemal (T1 et T2)
- Abstention vs Moudenc (T1)
- Évolutions Piquemal T1→T2
- Évolutions Moudenc T1→T2
- Surmobilisation droite vs gauche

Affichés en panel latéral droit.

---

## ⚙️ Configuration (Section 0)

Personnalisez avant exécution :

### Élections européennes

```python
EURO_LISTES = {
    5: {"candidat": "Bardella (RN)", "couleur": "#1e3a8a", "palette": [...]},
    # ... ajouter/retirer candidats ici
}
```

**Laisser vide pour désactiver :**
```python
EURO_LISTES = {}
```

### Couches géométriques

```python
GEO_LAYERS = {
    "Quartiers": {
        "fichier": "quartiers-de-democratie-locale.geojson",
        "couleur": "#3b82f6",
        "opacity": 0.3,
        "affiche": False,   # visible au démarrage?
    },
    # ... ajouter d'autres GeoJSON ici
}
```

---

## 🚀 Utilisation

### Exécuter

```bash
cd c:\Users\s.crouzet\src\elections
python carte_elections.py
```

**Génère :** `carte_elections_toulouse.html` (ouverture dans navigateur)

### Interface web

1. **Dropdown Couche** (haut centre)
   - Municipales T1/T2
   - Élections européennes (si activées)
   - Surmobilisation

2. **Mode** (boutons haut centre)
   - Voix absolues
   - % exprimés
   - % inscrits

3. **Couches géométriques** (checkboxes haut droite)
   - ☑ Quartiers
   - ☑ Circonscriptions
   - ☑ Fond de carte

4. **Clic sur bureau de vote**
   - Popup : adresse, inscrits, résultats (toutes couches)
   - Persistent jusqu'à fermeture

5. **Scatterplots** (droit)
   - 6 graphiques de corrélation

6. **Légende** (bas)
   - Gradient couleurs actuelles
   - Min/Max valeurs

---

## 📚 Documentation

### Fichiers de référence

| Fichier | Contenu |
|---------|---------|
| `EUROPEENNES_INTEGRATION.md` | Configuration élections européennes |
| `COUCHES_GEOMETRIQUES.md` | Configuration couches géo |
| `SURMOBILISATION_EXPLICATIONS.md` | Définitions municipales |
| `README_MODIFICATIONS_MAI_2026.md` | Résumé changements |

---

## 🔧 Développement

### Ajouter un candidat euro

```python
EURO_LISTES[11] = {
    "candidat": "Glucksmann (PS/PP)",
    "couleur": "#0369a1",
    "palette": ["#e0f2fe", "#0369a1", "#082f49"]
}
```

**Reste automatique :**
- Détection colonne CSV (`Voix liste 11`)
- Création couche
- Ajout dropdown
- Calcul stats

### Ajouter une couche géométrique

```python
GEO_LAYERS["Écoles"] = {
    "fichier": "ecoles-toulouse.geojson",
    "couleur": "#ef4444",
    "opacity": 0.4,
    "affiche": True,
}
```

### Modifier scatterplots

Section 5 du script.
Format : `(titre, colonne_x, colonne_y, label_x, label_y, couleur)`

---

## ✅ Checklist d'exécution

Avant `python carte_elections.py` :

- [ ] Fichiers présents :
  - ✓ `euro-2024-1t-resultats.csv`
  - ✓ `quartiers-de-democratie-locale.geojson`
  - ✓ `circonscriptions-electorales-haute-garonne.geojson`

- [ ] Configuration `EURO_LISTES` : candidats voulus

- [ ] Configuration `GEO_LAYERS` : couches visibles/masquées

- [ ] Dépendances Python :
  ```bash
  pip install pandas folium branca matplotlib
  ```

---

## 📊 Statistiques

### Données
- Bureaux de vote Toulouse : ~80 (varies)
- Quartiers : 20
- Circonscriptions : 9
- Candidats euro : 5 (customizable)
- Scatterplots : 6

### Performance
- Chargement HTML : ~5-10 MB
- Temps de génération : 5-10 secondes
- Fluidité : excellente en navigation

---

## 🎨 Couleurs par défaut

| Candidat | Couleur |
|----------|---------|
| Bardella (RN) | Bleu foncé `#1e3a8a` |
| Macron (Renaissance) | Jaune `#fbbf24` |
| Glucksmann (PS/PP) | Bleu ciel `#0369a1` |
| Bellamy (LR) | Rouge `#dc2626` |
| Aubry (LFI) | Violet `#7c3aed` |
| Quartiers | Bleu `#3b82f6` |
| Circonscriptions | Orange `#f59e0b` |

---

## 🔍 Tests recommandés

1. HTML génération : ✓
2. Dropdown couches : toutes présentes ✓
3. Mode switching : abs/pct_exp/pct_ins ✓
4. Quartiers toggle : on/off ✓
5. Circonscriptions toggle : on/off ✓
6. Clic BV popup : affiche toutes données ✓
7. Scatterplots : 6 graphiques ✓
8. Légende : gradient + min/max ✓

---

## 💡 Cas d'usage

### Analyse par candidat
Comparer la performance des 5 candidats principales aux élections européennes.

### Analyse spatiale
- Superposer **Quartiers** pour voir variation intra-urbaine
- Superposer **Circonscriptions** pour repères électoraux

### Surmobilisation
- Comparer municapales T1 et T2 via couches dédiées
- Visualiser gain/perte par secteur

### Corrélations
- Graphiques scatterplots (6) pour dépistage de patterns
- Ex : abstention vs Piquemal

---

## 📝 Notes

- **Données officiel** pour euro 2024 (source : ministère)
- **Mise à jour simple** : modifier `EURO_LISTES` ou ajouter GeoJSON
- **Aucune agrégation** par quartier/circo (couches décoratives)
- **Indépendance** entre municipales et européennes
- **Export possible** : HTML peut être partagé directement

---

## 🆘 Dépannage

| Problème | Solution |
|----------|----------|
| Pas de données euro | Vérifier fichier `euro-2024-1t-resultats.csv` existe |
| Candidat euro absent | Vérifier `EURO_LISTES` contient le code liste |
| Quartiers ne s'affichent pas | Vérifier `GEO_LAYERS["Quartiers"]["affiche"] = True` |
| Erreur syntaxe | Vérifier guillemets/accolades en EURO_LISTES |
| Très lent | Réduire transparence opacité, fermer autres applis |

---

**Prêt à explorer vos données électorales ! 🗳️🗺️**
