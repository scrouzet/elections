# Résumé des Modifications — Mai 2026

## 📋 Fichiers modifiés

### `carte_elections.py` (principal)

**Nouvelles sections :**

1. **Section 0 — CONFIGURATION** (étendus)
   - Configuration des élections européennes (codes de liste)
   - Configuration des couches géométriques supplémentaires
   - Listes de candidates avec couleurs et palettes

2. **Chargement données** (section 1)
   - Chargement CSV `euro-2024-1t-resultats.csv` (officiel)
   - Filtrage par ville Toulouse (code 555)
   - Chargement GeoJSON quartiers et circonscriptions

3. **Calcul indicateurs** (section 2)
   - Intégration des données euro dans le dataframe `stats`
   - Calculs des voix absolues et pourcentages pour chaque candidat euro

4. **Couches** (section 3)
   - Ajout dynamique des couches élections européennes
   - Affichage des couches avec nombres de features chargées

5. **Injection Folium** (section 6)
   - Ajout des GeoJSON quartiers et circonscriptions avec styles
   - Contrôle de visibilité (checkboxes Folium)

**Fichiers d'entrée (nouveaux) :**
```
euro-2024-1t-resultats.csv              (officiels 2024)
quartiers-de-democratie-locale.geojson  (20 quartiers)
circonscriptions-electorales-haute-garonne.geojson (9 circo)
```

---

## 🎯 Fonctionnalités

### 1️⃣ Élections Européennes 2024 (données réelles)

**Caractéristiques :**
- Source : données officielles Toulouse
- Candidats : RN, Renaissance, PS, LR, LFI (+ autres)
- Visualisation : couches individuelles par candidat
- Modes : voix absolues, % exprimés, % inscrits

**Configuration :**
```python
EURO_LISTES = {
    5: {"candidat": "Bardella (RN)", "couleur": "#...", "palette": [...]},
    6: {"candidat": "Macron (Renaissance)", ...},
    # ... ajouter/retirer candidats ici
}
```

**Résultat :**
- Dropdown augmenté : `EURO · Bardella (RN)`, etc.
- Couches masquables individuellement
- Affichage contrôlable via contrôle Folium

### 2️⃣ Couches Géométriques Supplémentaires

**Disponibles :**
- Quartiers de démocratie locale (20 secteurs)
- Circonscriptions électorales HG (9 circo)

**Caractéristiques :**
- Indépendantes des données de résultats
- Affichage/masquage via checkboxes Folium
- Opacité réglable par couche
- Couleurs personnalisables

**Configuration :**
```python
GEO_LAYERS = {
    "Quartiers": {
        "fichier": "quartiers-de-democratie-locale.geojson",
        "couleur": "#3b82f6",
        "opacity": 0.3,
        "affiche": False,  # masqué par défaut
    },
    # ... ajouter d'autres GeoJSON ici
}
```

**Résultat :**
- Contrôle de couches enrichi
- Superposition visuelle avec données municipales
- Utile pour analyses spatiales par secteur

---

## 📊 Données Chargées

### CSV euro-2024-1t-resultats.csv

Structure :
```
Bureau de vote | Inscrits | Nombre d'exprimés | Dépôt de liste X | Voix liste X
0015           | 879      | 510              | 5                | 50
0015           | 879      | 510              | 6                | 46
...
```

Processing :
1. Filtre : Ville = "555" (Toulouse)
2. Pivot : regroupement par BV
3. Mapping : codes liste → noms candidats
4. Calcul : stats (abs, pct_exp, pct_ins)

### GeoJSON Quartiers & Circonscriptions

Structure :
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": { "type": "MultiPolygon", "coordinates": [...] },
      "properties": { "quartier": "...", "nom_quartier": "..." }
    }
  ]
}
```

Rendering :
- Style uniforme par couche (couleur, opacité)
- Contrôle Folium (show/hide)
- Z-index : au-dessus des bureaux

---

## 🎬 Utilisation

### Démarrer

```bash
cd c:\Users\s.crouzet\src\elections
python carte_elections.py
# Génère : carte_elections_toulouse.html
```

### Personnaliser avant exécution

#### Ajouter un candidat euro
```python
EURO_LISTES[24] = {
    "candidat": "Zemmour (Reconquête)",
    "couleur": "#8b7355",
    "palette": ["#d4c5b9", "#8b7355", "#3d2817"]
}
```

#### Activer les quartiers par défaut
```python
GEO_LAYERS["Quartiers"]["affiche"] = True
```

#### Désactiver élections européennes
```python
EURO_LISTES = {}
```

### Dans la carte générée

1. **Sélecteur Couche** (dropdown haut centre)
   - Municipales T1/T2, Européennes, Surmobilisation
   
2. **Sélecteur Mode** (boutons haut centre)
   - Voix absolues, % exprimés, % inscrits

3. **Contrôle Couches** (haut droite)
   - ☑ Quartiers
   - ☑ Circonscriptions
   - ☑ Fond de carte

4. **Légende** (bas centre)
   - Gradient de couleurs
   - Min/Max des valeurs

5. **Scatterplots** (droite)
   - 6 graphiques de corrélation

---

## 📚 Documentation

Fichiers de référence créés :

- **EUROPEENNES_INTEGRATION.md** : configuration élections européennes
- **COUCHES_GEOMETRIQUES.md** : configuration couches géo
- **SURMOBILISATION_EXPLICATIONS.md** : définitions élections municipales

---

## ✅ Checklist

Avant utilisation :

- [x] Fichiers CSV/GeoJSON présents :
  - `euro-2024-1t-resultats.csv` ✓
  - `quartiers-de-democratie-locale.geojson` ✓
  - `circonscriptions-electorales-haute-garonne.geojson` ✓

- [x] Configuration EURO_LISTES : candidats voulus à afficher

- [x] Configuration GEO_LAYERS : couches géo visibles/masquées

- [x] Script prêt : `python carte_elections.py`

---

## 🔍 Validation

Tests recommandés après exécution :

1. ✓ Fichier HTML généré : `carte_elections_toulouse.html`
2. ✓ Dropdown couches : toutes les élections européennes présentes
3. ✓ Quartiers affichable/masquable
4. ✓ Circonscriptions affichable/masquable
5. ✓ Mode change OK (abs/pct_exp/pct_ins)
6. ✓ Scatterplots présents à droite
7. ✓ Popups BV affichent données euro + municipales
