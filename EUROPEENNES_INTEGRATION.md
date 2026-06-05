# Intégration des Élections Européennes (Données réelles 2024)

## 📊 Données

Le script charge maintenant les **résultats officiels 2024** des élections européennes à Toulouse depuis le fichier CSV :

```
euro-2024-1t-resultats.csv
```

**Format du CSV :**
- Une ligne par bureau de vote à Toulouse (31-555)
- Colonnes clés :
  - `Bureau de vote` : numéro du BV (4 chiffres)
  - `Inscrits` : nombre d'inscrits
  - `Nombre d'exprimés` : suffrages exprimés
  - `Dépôt de liste X` : code de la liste (5, 6, 11, 25, 29, etc.)
  - `Voix liste X` : nombre de voix pour cette liste

## ⚙️ Configuration

En haut du fichier `carte_elections.py`, section **0. CONFIGURATION** :

```python
EURO_FILE = "euro-2024-1t-resultats.csv"
EURO_VILLE = "555"  # Code officiel Toulouse

EURO_LISTES = {
    5: {"candidat": "Bardella (RN)", "couleur": "#1e3a8a", "palette": [...]},
    6: {"candidat": "Macron (Renaissance)", "couleur": "#fbbf24", "palette": [...]},
    11: {"candidat": "Glucksmann (PS/PP)", "couleur": "#0369a1", "palette": [...]},
    25: {"candidat": "Bellamy (LR)", "couleur": "#dc2626", "palette": [...]},
    29: {"candidat": "Aubry (LFI)", "couleur": "#7c3aed", "palette": [...]},
}
```

### Codes des listes (résultats 2024 France)

| Code | Candidat | Positionnement |
|------|----------|----------------|
| 5 | Bardella / RN | Extrême-droite |
| 6 | Macron / Renaissance | Centre |
| 11 | Glucksmann / PS-Place Publique | Centre-gauche |
| 24 | Zemmour / Reconquête | Droite souverainiste |
| 25 | Bellamy / LR | Droite libérale |
| 29 | Aubry / LFI-NUPES | Gauche radicale |
| 38 | Autres listes | - |

## 🎨 Personnalisation

### Ajouter/Retirer un candidat

```python
# Ajouter un candidat (ex: Zemmour)
EURO_LISTES[24] = {
    "candidat": "Zemmour (Reconquête)",
    "couleur": "#8b7355",
    "palette": ["#d4c5b9", "#8b7355", "#3d2817"]
}

# Retirer un candidat
del EURO_LISTES[29]
```

### Modifier les couleurs

- `"couleur"` : couleur principale (format hex `#RRGGBB`)
- `"palette"` : array de 3 couleurs pour gradient [clair, moyen, foncé]

### Désactiver complètement

```python
EURO_LISTES = {}  # Laisser vide
```

## 📈 Visualisation

Les candidats configurés apparaissent automatiquement comme couches dans la carte :

1. Dans le dropdown **Couche** : `EURO · Bardella (RN)`, `EURO · Macron (Renaissance)`, etc.
2. Disponibles en tous les modes : Voix absolues, % exprimés, % inscrits

## 📝 Colonnes générées

Pour chaque candidat, le script crée 3 colonnes dans `stats` :

```
euro_bardella_rn_abs      → Voix absolues
euro_bardella_rn_pct_exp  → % des exprimés
euro_bardella_rn_pct_ins  → % des inscrits
```

Ces colonnes sont automatiquement mappées aux couches de la carte.

## ⚠️ Notes techniques

- Le matching BV se fait sur la colonne `Bureau de vote` du CSV
- Si un BV du CSV n'existe pas dans les municipales, il est ignoré
- Les valeurs manquantes sont converties en 0
- L'onglet du CSV est unique (pas de multi-onglets)

