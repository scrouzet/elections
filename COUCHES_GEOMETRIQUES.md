# Couches Géométriques Supplémentaires

## 📍 Vue d'ensemble

Le script supporte maintenant des **couches géométriques superposables** en plus des données de bureaux de vote et élections.

### Couches disponibles

| Nom | Fichier | Nœuds | Utilité |
|-----|---------|-------|---------|
| **Quartiers** | `quartiers-de-democratie-locale.geojson` | 20 | Visualiser par quartier |
| **Circonscriptions** | `circonscriptions-electorales-haute-garonne.geojson` | 9 | Repères électoraux |

## ⚙️ Configuration

Section **0. CONFIGURATION** du fichier `carte_elections.py` :

```python
GEO_LAYERS = {
    "Quartiers": {
        "fichier": "quartiers-de-democratie-locale.geojson",
        "couleur": "#3b82f6",       # Bleu
        "opacity": 0.3,              # Transparence 30%
        "affiche": False,            # Masqué par défaut
    },
    "Circonscriptions": {
        "fichier": "circonscriptions-electorales-haute-garonne.geojson",
        "couleur": "#f59e0b",        # Orange
        "opacity": 0.25,             # Transparence 75%
        "affiche": False,            # Masqué par défaut
    },
}
```

## 🎨 Personnalisation

### Ajouter une couche

```python
GEO_LAYERS["Mairie"] = {
    "fichier": "mairies-toulouse.geojson",
    "couleur": "#ef4444",     # Rouge
    "opacity": 0.5,
    "affiche": True,          # Visible par défaut
}
```

### Modifier l'apparence

```python
# Changer la couleur et l'opacité
GEO_LAYERS["Quartiers"]["couleur"] = "#10b981"   # Vert
GEO_LAYERS["Quartiers"]["opacity"] = 0.5

# Afficher par défaut au lieu de masqué
GEO_LAYERS["Quartiers"]["affiche"] = True
```

### Retirer une couche

```python
del GEO_LAYERS["Circonscriptions"]
```

## 📊 Contenu des fichiers

### quartiers-de-democratie-locale.geojson
- **Type** : Polygones (MultiPolygon)
- **Nombre de features** : 20 quartiers
- **Propriétés** :
  - `quartier` : numéro ou identifiant
  - `nom_quartier` : nom du quartier
  - `geo_point_2d` : point de référence

**Quartiers inclus** :
Centre-ville, Périphérie Nord, Sud-Est, etc.

### circonscriptions-electorales-haute-garonne.geojson
- **Type** : Polygones (MultiPolygon)
- **Nombre de features** : 9 circonscriptions
- **Propriétés** :
  - `circonscription` : numéro (1-9)
  - `code_circo` : code officiel
  - `geo_point_2d` : point de référence

**Circonscriptions** : couvrent tout le département 31, Toulouse en fait partie

## 🎛️ Contrôle sur la carte

Les couches géométriques apparaissent dans le **contrôle de couches** de Folium (en haut à droite) :

- ☑️ Cocher pour afficher
- ☐ Décocher pour masquer
- Fonctionnent indépendamment de la sélection de données (municipales/européennes)

## 🔧 Comportement du script

| Situation | Résultat |
|-----------|----------|
| Fichier existe + configuré | ✓ Couche chargée et affichée (selon `affiche`) |
| Fichier manquant | ℹ Message d'information, script continue |
| Non configuré dans `GEO_LAYERS` | ℹ Ignoré silencieusement |
| `opacity` = 0 | Invisible (recommandé pour masquer) |
| `opacity` = 1 | Opaque |

## 💡 Cas d'usage

### Analyse par quartier
- Afficher les **Quartiers** pour voir si les résultats varient selon les secteurs
- Croiser avec les données municipales (couleur des bureaux)

### Repères circontextionnels
- Afficher les **Circonscriptions** pour comprendre le découpage électoral
- Utile pour les analyses par secteur

### Superposition multiple
```python
# Afficher à la fois quartiers ET circonscriptions
GEO_LAYERS["Quartiers"]["affiche"] = True
GEO_LAYERS["Circonscriptions"]["affiche"] = True
# Avec des opacités différentes pour mieux les distinguer
GEO_LAYERS["Quartiers"]["opacity"] = 0.3
GEO_LAYERS["Circonscriptions"]["opacity"] = 0.2
```

## 📝 Notes techniques

- Les couches géométriques sont **indépendantes** des données de résultats
- Elles ne modifient pas les statistiques calculées
- Le style est appliqué uniformément à tous les éléments d'une couche
- L'ordre d'affichage : données (bureaux) → couches géo
- Les popups sur les bureaux restent accessibles au-dessus des couches géo

## ⚠️ Limitations

- Pas d'interaction par couche géométrique (pas de filtrage)
- Pas d'agrégation automatique de statistiques par quartier/circonscription
- Les couches sont **décoratives** et non analytiques
