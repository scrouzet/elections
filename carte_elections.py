"""
Carte des résultats des élections municipales 2026 - Toulouse
+ Résultats élections européennes 2024 (optionnel)
+ Couches géométriques supplémentaires (optionnel)

Dépendances : pip install pandas folium branca matplotlib
Entrées     : resultats-elections-municipales-2026-1er-tour.csv
              resultats-elections-municipales-2026-2nd-tour.csv
              elections-2024-bureaux-de-vote.geojson
              [optionnel] euro-2024-1t-resultats.csv (résultats européennes)
              [optionnel] quartiers-de-democratie-locale.geojson
              [optionnel] circonscriptions-electorales-haute-garonne.geojson
Sortie      : carte_elections_toulouse.html
"""

import json, base64, io, os
import pandas as pd
import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from branca.element import Element

# ═══════════════════════════════════════════════════════════════════════════════
# 0. CONFIGURATION — Élections européennes & Couches géométriques
# ═══════════════════════════════════════════════════════════════════════════════

# ── Élections européennes : codes des listes à afficher ──────────────────────
# Fichier : euro-2024-1t-resultats.csv
# Contient les colonnes "Dépôt de liste X" (codes) et "Voix liste X" (nombres)
# Mapping code → candidat (selon résultats 2024 France):
#   5 = RN/Bardella, 6 = Renaissance/Macron, 11 = PS/Glucksmann,
#   25 = LR/Bellamy, 29 = LFI/Aubry, 24 = Reconquête/Zemmour, etc.
#
# Spécifier ci-dessous les codes à afficher et leurs données de visualisation

EURO_FILE = "euro-2024-1t-resultats.csv"
EURO_VILLE = "555"  # Code officiel Toulouse (555)

# Format : {numero_liste: {"candidat": "Nom", "couleur": "#hex", "palette": [...]}}
EURO_LISTES = {
    5: {"candidat": "Bardella (RN)", "couleur": "#1e3a8a", "palette": ["#e0e7ff", "#1e3a8a", "#0c0817"]},
    6: {"candidat": "Macron (Renaissance)", "couleur": "#fbbf24", "palette": ["#fef3c7", "#fbbf24", "#92400e"]},
    11: {"candidat": "Glucksmann (PS/PP)", "couleur": "#0369a1", "palette": ["#e0f2fe", "#0369a1", "#082f49"]},
    25: {"candidat": "Bellamy (LR)", "couleur": "#dc2626", "palette": ["#fee2e2", "#dc2626", "#7f1d1d"]},
    29: {"candidat": "Aubry (LFI)", "couleur": "#7c3aed", "palette": ["#ede9fe", "#7c3aed", "#3f0f5c"]},
}
# Laisser EURO_LISTES vide {} pour désactiver les européennes

euro_loaded = True

# ── Couches géométriques supplémentaires ──────────────────────────────────
# Fichiers GeoJSON optionnels à afficher en superposition ou masquable
GEO_LAYERS = {
    # Nom_affichage: {"fichier": "...", "couleur": "...", "opacity": 0-1, "affiche": True/False}
    "Quartiers": {
        "fichier": "quartiers-de-democratie-locale.geojson",
        "couleur": "#3b82f6",
        "opacity": 0.3,
        "affiche": False,  # Masqué par défaut
    },
    "Circonscriptions": {
        "fichier": "circonscriptions-electorales-haute-garonne.geojson",
        "couleur": "#f59e0b",
        "opacity": 0.25,
        "affiche": False,  # Masqué par défaut
    },
}

geo_layers_loaded = {}
for layer_name, layer_config in GEO_LAYERS.items():
    if os.path.exists(layer_config["fichier"]):
        with open(layer_config["fichier"], encoding="utf-8") as f:
            geo_layers_loaded[layer_name] = json.load(f)
    else:
        print(f"⚠ Fichier {layer_config['fichier']} non trouvé ({layer_name} désactivé)")

# ═══════════════════════════════════════════════════════════════════════════════
# 1. CHARGEMENT — Municipales + Européennes (optionnel)
# ═══════════════════════════════════════════════════════════════════════════════

# ── Élections municipales (obligatoire) ────────────────────────────────────
df1 = pd.read_csv("resultats-elections-municipales-2026-1er-tour.csv",  sep=";", encoding="utf-8-sig")
df2 = pd.read_csv("resultats-elections-municipales-2026-2nd-tour.csv", sep=";", encoding="utf-8-sig")

df1["bv"] = df1["n° de bureau de vote"].astype(str).str.zfill(4)
df2["bv"] = df2["n° de bureau de vote"].astype(str).str.zfill(4)

for df in [df1, df2]:
    for col in df.columns:
        if col not in ("bv", "n° de bureau de vote"):
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

# ── Élections européennes (optionnel) ──────────────────────────────────────
df_euro = None
if os.path.exists(EURO_FILE):
    try:
        df_euro = pd.read_csv(EURO_FILE, sep=";", encoding="utf-8-sig")
        
        # Filtrer sur Toulouse uniquement
        if "Ville" in df_euro.columns:
            df_euro = df_euro[df_euro["Ville"].astype(str) == str(EURO_VILLE)]
        
        df_euro["bv"] = df_euro["Bureau de vote"].astype(str).str.zfill(4)
        
        # Construire une colonne "Voix liste X" pour chaque numéro de liste dans EURO_LISTES
        # Les colonnes "Dépôt de liste X" contiennent le code, "Voix liste X" les voix
        for num_liste, config in EURO_LISTES.items():
            # Chercher quelle colonne "Dépôt de liste X" contient ce code
            depot_cols = [c for c in df_euro.columns if c.startswith("Dépôt de liste ")]
            for depot_col in depot_cols:
                suffix = depot_col.replace("Dépôt de liste ", "")
                voix_col = f"Voix liste {suffix}"
                if voix_col in df_euro.columns:
                    # Là où le code correspond, extraire les voix
                    mask = df_euro[depot_col].astype(str) == str(num_liste)
                    if mask.any():
                        # Créer une colonne nommée par le stat_key
                        stat_col = f"euro_{num_liste}"
                        if stat_col not in df_euro.columns:
                            df_euro[stat_col] = 0
                        df_euro.loc[mask, stat_col] = pd.to_numeric(
                            df_euro.loc[mask, voix_col], errors="coerce"
                        ).fillna(0)

        df_euro["bv"] = df_euro["bv"].astype(str).str.zfill(4)
        euro_loaded = True
        print(f"✓ Élections européennes chargées : {len(df_euro)} bureaux")
    except Exception as e:
        print(f"⚠ Impossible de charger {EURO_FILE} : {e}")
        euro_loaded = False
else:
    print(f"⚠ Fichier {EURO_FILE} non trouvé (élections européennes désactivées)")

# ═══════════════════════════════════════════════════════════════════════════════
# 2. INDICATEURS
# ══════════════════════

df = pd.merge(
    df1.set_index("bv"), df2.set_index("bv"),
    suffixes=("_t1", "_t2"), left_index=True, right_index=True, how="inner"
)

ins  = df["Nombre d'inscrits_t1"]
exp1 = df["Nombre d'exprimés_t1"]
exp2 = df["Nombre d'exprimés_t2"]
vot1 = df["Nombre de votants_t1"]
vot2 = df["Nombre de votants_t2"]

def pct(num, den):
    return (num / den.replace(0, float("nan")) * 100).round(1)

stats = pd.DataFrame(index=df.index)
stats["inscrits"] = ins.astype(int)

def add(key, series, denom_exp, denom_ins):
    stats[f"{key}_abs"]     = series.round(0).astype(int)
    stats[f"{key}_pct_exp"] = pct(series, denom_exp)
    stats[f"{key}_pct_ins"] = pct(series, denom_ins)

add("t1_briancon",    df["Nombre de voix de la liste 01_t1"], exp1, ins)
add("t1_moudenc",     df["Nombre de voix de la liste 05"],    exp1, ins)
add("t1_leonardelli", df["Nombre de voix de la liste 06"],    exp1, ins)
add("t1_cottrel",     df["Nombre de voix de la liste 07"],    exp1, ins)
add("t1_piquemal",    df["Nombre de voix de la liste 09"],    exp1, ins)

abst1 = df["Nombre d'abstentions_t1"]
bn1   = df["Nombre bulletins blancs_t1"] + df["Nombre bulletins nuls_t1"]
stats["t1_abst_abs"]     = abst1.astype(int)
stats["t1_abst_pct_exp"] = pct(abst1, exp1)
stats["t1_abst_pct_ins"] = pct(abst1, ins)
stats["t1_bn_abs"]       = bn1.astype(int)
stats["t1_bn_pct_exp"]   = pct(bn1, vot1)
stats["t1_bn_pct_ins"]   = pct(bn1, ins)

add("t2_moudenc",  df["Nombre de voix de la liste 01_t2"], exp2, ins)
add("t2_piquemal", df["Nombre de voix de la liste 02_t2"], exp2, ins)

abst2 = df["Nombre d'abstentions_t2"]
bn2   = df["Nombre bulletins blancs_t2"] + df["Nombre bulletins nuls_t2"]
stats["t2_abst_abs"]     = abst2.astype(int)
stats["t2_abst_pct_exp"] = pct(abst2, exp2)
stats["t2_abst_pct_ins"] = pct(abst2, ins)
stats["t2_bn_abs"]       = bn2.astype(int)
stats["t2_bn_pct_exp"]   = pct(bn2, vot2)
stats["t2_bn_pct_ins"]   = pct(bn2, ins)

# ─── SURMOBILISATION ─────────────────────────────────────────────────────
# Bloc droite T1 : Moudenc (liste 05) + Leonardelli (liste 06) + Cottrel (liste 07)
bloc_droite_t1 = (df["Nombre de voix de la liste 05"] +
                  df["Nombre de voix de la liste 06"] +
                  df["Nombre de voix de la liste 07"])
# Bloc gauche T1 : Piquemal (liste 09) + Briançon (liste 01_t1) + listes 02-04 + liste 10
bloc_gauche_t1 = (df["Nombre de voix de la liste 09"] +
                  df["Nombre de voix de la liste 01_t1"] +
                  df["Nombre de voix de la liste 02_t1"] +
                  df["Nombre de voix de la liste 03"] +
                  df["Nombre de voix de la liste 04"] +
                  df["Nombre de voix de la liste 10"])

# Surmobilisation Moudenc T2 (liste 01_t2) vs Bloc droite T1
surD = df["Nombre de voix de la liste 01_t2"] - bloc_droite_t1
# Surmobilisation Piquemal T2 (liste 02_t2) vs Bloc gauche T1
surG = df["Nombre de voix de la liste 02_t2"] - bloc_gauche_t1

stats["sur_droite_abs"]     = surD.round(0).astype(int)
stats["sur_droite_pct_exp"] = pct(surD, exp2)
stats["sur_droite_pct_ins"] = pct(surD, ins)
stats["sur_gauche_abs"]     = surG.round(0).astype(int)
stats["sur_gauche_pct_exp"] = pct(surG, exp2)
stats["sur_gauche_pct_ins"] = pct(surG, ins)

# Différence Piquemal T1 - Briançon T1 (mobilisation supplémentaire pour Piquemal)
diff_piq_bri = df["Nombre de voix de la liste 09"] - df["Nombre de voix de la liste 01_t1"]
add("piq_t1_moins_bri_t1", diff_piq_bri, exp2, ins)

# ─── Élections européennes (si disponibles) ────────────────────────────────
if euro_loaded and df_euro is not None:
    df_euro_temp = df_euro.set_index("bv")
    # Reindex séparément pour éviter les conflits de type
    df_euro_aligned = df_euro_temp.reindex(stats.index)
    
    # Remplir les colonnes numériques avec 0
    for col in df_euro_aligned.columns:
        if df_euro_aligned[col].dtype in ('float64', 'int64'):
            df_euro_aligned[col] = df_euro_aligned[col].fillna(0)
    
    euro_ins = df_euro_aligned["Inscrits"] if "Inscrits" in df_euro_aligned.columns else ins.reindex(stats.index, fill_value=0)
    euro_exp = df_euro_aligned["Nombre d'exprimés"] if "Nombre d'exprimés" in df_euro_aligned.columns else euro_ins

    for num_liste in EURO_LISTES:
        stat_col = f"euro_{num_liste}"
        if stat_col in df_euro_aligned.columns:
            add(stat_col, df_euro_aligned[stat_col].fillna(0), euro_exp, euro_ins)

data = stats.to_dict("index")

# ═══════════════════════════════════════════════════════════════════════════════
# 3. COUCHES
# (nom, col_abs, col_pct_exp, col_pct_ins, [palette hex], divergente)
# ═══════════════════════════════════════════════════════════════════════════════

LAYERS = [
    ("T1 · Briançon",             "t1_briancon_abs",             "t1_briancon_pct_exp",             "t1_briancon_pct_ins",             ["#f0faf0","#4caf50","#1b5e20"], False),
    ("T1 · Moudenc",              "t1_moudenc_abs",              "t1_moudenc_pct_exp",              "t1_moudenc_pct_ins",              ["#e8eaf6","#3949ab","#0d1b6e"], False),
    ("T1 · Leonardelli",          "t1_leonardelli_abs",          "t1_leonardelli_pct_exp",          "t1_leonardelli_pct_ins",          ["#f5efe6","#a0522d","#4e2408"], False),
    ("T1 · Cottrel",              "t1_cottrel_abs",              "t1_cottrel_pct_exp",              "t1_cottrel_pct_ins",              ["#eeeeee","#555555","#111111"], False),
    ("T1 · Piquemal",             "t1_piquemal_abs",             "t1_piquemal_pct_exp",             "t1_piquemal_pct_ins",             ["#f3e5f5","#8e24aa","#4a0072"], False),
    ("T1 · Abstention",           "t1_abst_abs",                 "t1_abst_pct_ins",                 "t1_abst_pct_ins",                 ["#fff9e6","#f4a261","#7b2d00"], False),
    ("T1 · Blancs & Nuls",        "t1_bn_abs",                   "t1_bn_pct_exp",                   "t1_bn_pct_ins",                   ["#f5f5f5","#bdbdbd","#424242"], False),
    ("T2 · Moudenc",              "t2_moudenc_abs",              "t2_moudenc_pct_exp",              "t2_moudenc_pct_ins",              ["#e8eaf6","#3949ab","#0d1b6e"], False),
    ("T2 · Piquemal",             "t2_piquemal_abs",             "t2_piquemal_pct_exp",             "t2_piquemal_pct_ins",             ["#f3e5f5","#8e24aa","#4a0072"], False),
    ("T2 · Abstention",           "t2_abst_abs",                 "t2_abst_pct_ins",                 "t2_abst_pct_ins",                 ["#fff9e6","#f4a261","#7b2d00"], False),
    ("T2 · Blancs & Nuls",        "t2_bn_abs",                   "t2_bn_pct_exp",                   "t2_bn_pct_ins",                   ["#f5f5f5","#bdbdbd","#424242"], False),
    ("Piquemal T1 - Briançon T1", "piq_t1_moins_bri_t1_abs",     "piq_t1_moins_bri_t1_pct_exp",     "piq_t1_moins_bri_t1_pct_ins",     ["#ec4899","#f7f7f7","#1e3a8a"], True),
    ("Surmobil. Droite",          "sur_droite_abs",              "sur_droite_pct_exp",              "sur_droite_pct_ins",              ["#4575b4","#f7f7f7","#d73027"], True),
    ("Surmobil. Gauche",          "sur_gauche_abs",              "sur_gauche_pct_exp",              "sur_gauche_pct_ins",              ["#4575b4","#f7f7f7","#d73027"], True),
]

# ─── Ajouter dynamiquement les couches élections européennes ──────────────
if euro_loaded and df_euro is not None:
    for num_liste, config in EURO_LISTES.items():
        stat_key = f"euro_{num_liste}"
        if f"{stat_key}_abs" in stats.columns:
            LAYERS.append((
                f"EURO · {config['candidat']}",
                f"{stat_key}_abs",
                f"{stat_key}_pct_exp",
                f"{stat_key}_pct_ins",
                config["palette"],
                False
            ))
    # Compter les couches euro effectivement chargées
    euro_couches_count = sum(1 for num_liste in EURO_LISTES 
                              if f'euro_{num_liste}_abs' in stats.columns)
    if euro_couches_count > 0:
        print(f"✓ {euro_couches_count} couches élections européennes ajoutées")

MODES = ["abs", "pct_exp", "pct_ins"]
MODE_LABELS = {"abs": "Voix absolues", "pct_exp": "% exprimés", "pct_ins": "% inscrits"}
DEFAULT_MODE = "abs"

# ═══════════════════════════════════════════════════════════════════════════════
# 4. GEOJSON — embed toutes les valeurs dans les propriétés
# ═══════════════════════════════════════════════════════════════════════════════

with open("elections-2024-bureaux-de-vote.geojson", encoding="utf-8") as f:
    geojson = json.load(f)

bureaux_geo = {feat["properties"]["uniq_bdv"] for feat in geojson["features"]}
matched = set(stats.index) & bureaux_geo
print(f"GeoJSON : {len(geojson['features'])} bureaux — Jointure : {len(matched)}/{len(stats)} matchés")

def safe(v):
    """Convertit en float JS-safe (None → null)."""
    if v is None:
        return None
    try:
        f = float(v)
        return None if f != f else f  # NaN → None
    except (TypeError, ValueError):
        return None

for feat in geojson["features"]:
    bv  = feat["properties"]["uniq_bdv"]
    row = data.get(bv, {})
    lieu = feat["properties"].get("nom", "")
    feat["properties"]["_lieu"] = lieu
    feat["properties"]["_ins"]  = int(row.get("inscrits", 0)) if row else 0

    # Stocker toutes les valeurs pour chaque couche × mode
    for i, (name, c_abs, c_pe, c_pi, palette, div) in enumerate(LAYERS):
        feat["properties"][f"_v{i}_abs"]     = safe(row.get(c_abs))
        feat["properties"][f"_v{i}_pct_exp"] = safe(row.get(c_pe))
        feat["properties"][f"_v{i}_pct_ins"] = safe(row.get(c_pi))


# ═══════════════════════════════════════════════════════════════════════════════
# 6. CARTE FOLIUM — une seule couche GeoJSON, recoloriée en JS
# ═══════════════════════════════════════════════════════════════════════════════

m = folium.Map(location=[43.604, 1.444], zoom_start=12, tiles=None)
folium.TileLayer("CartoDB positron", name="Fond de carte", show=True, control=False).add_to(m)

# Une seule couche GeoJSON avec style neutre ; le JS s'occupera du rendu
gj = folium.GeoJson(
    geojson,
    name="bureaux",
    style_function=lambda f: {
        "fillColor": "#cccccc",
        "color": "white",
        "weight": 0.5,
        "fillOpacity": 0.85,
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["_tooltip"] if "_tooltip" in geojson["features"][0]["properties"]
               else ["uniq_bdv"],
        aliases=[""],
        labels=False,
    ),
)

# Pré-calculer tooltip
for feat in geojson["features"]:
    bv   = feat["properties"]["uniq_bdv"]
    lieu = feat["properties"].get("_lieu", "")
    feat["properties"]["_tooltip"] = f"Bureau {bv} — {lieu}"

gj.add_to(m)
folium.LayerControl(collapsed=False).add_to(m)

# ─── Ajouter les couches géométriques supplémentaires (optionnel) ────────────────
for layer_name, geo_data in geo_layers_loaded.items():
    layer_config = GEO_LAYERS[layer_name]
    # Style pour la couche géométrique
    def make_style(color=None, opacity=None):
        def style_fn(feature):
            return {
                "fillColor": color or "#888",
                "color": "#333",
                "weight": 1,
                "fillOpacity": opacity or 0.3,
            }
        return style_fn
    
    # Ajouter la couche GeoJSON avec contrôle de visibilité
    geo_layer = folium.GeoJson(
        geo_data,
        name=layer_name,
        style_function=make_style(layer_config["couleur"], layer_config["opacity"]),
        show=layer_config["affiche"],
    )
    geo_layer.add_to(m)



# ═══════════════════════════════════════════════════════════════════════════════
# 7. INJECTION JS — rendu dynamique complet
# ═══════════════════════════════════════════════════════════════════════════════

output = "carte_elections_toulouse.html"
m.save(output)

with open(output, encoding="utf-8") as f:
    html = f.read()

# Données JS : config des couches
js_layers = json.dumps([
    {"name": name, "palette": palette, "div": div}
    for name, c_abs, c_pe, c_pi, palette, div in LAYERS
])
js_mode_labels = json.dumps(MODE_LABELS)
js_n = len(LAYERS)

options_html = "".join(
    f'<option value="{i}">{n}</option>'
    for i, (n, *_) in enumerate(LAYERS)
)
buttons_html = "".join(
    '<button class="modeBtn' + (' active' if m == DEFAULT_MODE else '') + '"'
    ' onclick="setMode(\'' + m + '\')">' + MODE_LABELS[m] + '</button>'
    for m in MODES
)

custom = f"""
<style>

  #ctrl-bar {{
    position: fixed; top: 12px; left: 50%; transform: translateX(-50%);
    z-index: 9999; background: white; border-radius: 8px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.2); padding: 7px 14px;
    display: flex; align-items: center; gap: 10px;
    font-family: sans-serif; font-size: 13px; white-space: nowrap;
  }}
  #ctrl-bar label {{ color: #444; font-weight: 600; }}
  .modeBtn {{
    padding: 4px 13px; border: 1.5px solid #ccc; border-radius: 5px;
    background: white; cursor: pointer; font-size: 12px; transition: all 0.12s;
  }}
  .modeBtn.active {{ background: #3949ab; color: white; border-color: #3949ab; }}
  .modeBtn:hover:not(.active) {{ background: #f0f4ff; }}
  #ctrl-bar select {{
    padding: 4px 8px; border: 1.5px solid #ccc; border-radius: 5px;
    font-size: 12px; background: white; cursor: pointer; max-width: 210px;
  }}
  #legend-bar {{
    position: fixed; bottom: 30px; left: 50%; transform: translateX(-50%);
    z-index: 9999; background: white; border-radius: 8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.15); padding: 8px 16px;
    font-family: sans-serif; font-size: 12px; text-align: center;
  }}
  #legend-bar canvas {{ display: block; margin: 4px auto 2px; }}
  
  /* ── Panel des scatterplots sur la droite ────────────────────────────── */
  #scatter-panel {{
    position: fixed; right: 0; top: 0; bottom: 0; width: 330px;
    background: #f8f8f8; border-left: 1px solid #ddd;
    overflow-y: auto; z-index: 9998;
    padding: 55px 12px 20px; font-family: sans-serif;
  }}
  #scatter-panel h3 {{
    font-size: 12px; font-weight: 700; color: #444;
    text-transform: uppercase; letter-spacing: .06em; margin: 0 0 12px;
  }}
  /* Décaler la carte pour laisser la place au panel latéral */
  .leaflet-container {{ margin-right: 330px; }}
</style>

<div id="ctrl-bar">
  <label>Couche :</label>
  <select id="layerSelect" onchange="updateView()">
    {options_html}
  </select>
  <label>Mode :</label>
  {buttons_html}
</div>

<div id="legend-bar">
  <span id="legend-title">–</span>
  <canvas id="legend-canvas" width="260" height="12"></canvas>
  <span id="legend-range">–</span>
</div>

<script>
(function() {{
  var LAYERS     = {js_layers};
  var N          = {js_n};
  var MODE_LABELS = {js_mode_labels};

  var currentLayer = 0;
  var currentMode  = "{DEFAULT_MODE}";

  // ── Trouver la couche GeoJSON de Folium ──────────────────────────────────
  // Folium génère une variable globale du type: var geojson_XXXX = L.geoJson(...)
  // On la récupère en cherchant dans window les objets Leaflet GeoJSON.
  function findGeoJsonLayer() {{
    for (var k in window) {{
      try {{
        var v = window[k];
        if (v && typeof v === 'object' && v.eachLayer && v.resetStyle) {{
          return v;
        }}
      }} catch(e) {{}}
    }}
    return null;
  }}

  // ── Interpolation de couleur ─────────────────────────────────────────────
  function hexToRgb(hex) {{
    var r = parseInt(hex.slice(1,3),16);
    var g = parseInt(hex.slice(3,5),16);
    var b = parseInt(hex.slice(5,7),16);
    return [r,g,b];
  }}

  function interpolateColor(palette, t) {{
    // t in [0,1], palette = array of hex strings
    var n = palette.length - 1;
    var scaled = t * n;
    var i = Math.min(Math.floor(scaled), n - 1);
    var f = scaled - i;
    var c0 = hexToRgb(palette[i]);
    var c1 = hexToRgb(palette[i+1]);
    var r = Math.round(c0[0] + f*(c1[0]-c0[0]));
    var g = Math.round(c0[1] + f*(c1[1]-c0[1]));
    var b = Math.round(c0[2] + f*(c1[2]-c0[2]));
    return 'rgb('+r+','+g+','+b+')';
  }}

  function getColor(val, vmin, vmax, palette) {{
    if (val === null || val === undefined) return '#cccccc';
    var t = (vmax === vmin) ? 0.5 : (val - vmin) / (vmax - vmin);
    t = Math.max(0, Math.min(1, t));
    return interpolateColor(palette, t);
  }}

  // ── Calcul min/max des valeurs visibles ──────────────────────────────────
  function getRange(layer, mode) {{
    var vals = [];
    var key = '_v' + layer + '_' + mode;
    var gjLayer = findGeoJsonLayer();
    if (!gjLayer) return [0, 1];
    gjLayer.eachLayer(function(l) {{
      var v = l.feature && l.feature.properties && l.feature.properties[key];
      if (v !== null && v !== undefined && !isNaN(v)) vals.push(v);
    }});
    if (!vals.length) return [0, 1];
    var min = Math.min.apply(null, vals);
    var max = Math.max.apply(null, vals);
    return [min, max];
  }}

  // ── Popup HTML ───────────────────────────────────────────────────────────
  function buildPopup(props, mode) {{
    var bv   = props.uniq_bdv || '';
    var lieu = props._lieu || '';
    var ins  = props._ins  || 0;
    var rows = '';
    var isDiv = false;
    for (var i = 0; i < N; i++) {{
      var key = '_v' + i + '_' + mode;
      var v   = props[key];
      var div = LAYERS[i].div;
      var fmt = '';
      if (v === null || v === undefined || isNaN(v)) {{
        fmt = '–';
      }} else if (mode === 'abs') {{
        fmt = (div && v > 0 ? '+' : '') + Math.round(v);
      }} else {{
        fmt = (div && v > 0 ? '+' : '') + v.toFixed(1) + ' %';
      }}
      rows += '<tr>'
            + '<td style="padding:1px 10px 1px 0;font-size:12px;white-space:nowrap">' + LAYERS[i].name + '</td>'
            + '<td style="text-align:right;font-size:12px;font-weight:600">' + fmt + '</td>'
            + '</tr>';
    }}
    return '<b style="font-size:13px">Bureau ' + bv + '</b><br>'
         + '<span style="color:#555;font-size:11px">' + lieu + '</span><br>'
         + '<span style="font-size:11px">Inscrits : ' + ins + '</span>'
         + '<table style="margin-top:6px;border-collapse:collapse">' + rows + '</table>';
  }}

  // ── Légende canvas ───────────────────────────────────────────────────────
  function drawLegend(palette, vmin, vmax, title, mode) {{
    var canvas = document.getElementById('legend-canvas');
    var ctx = canvas.getContext('2d');
    var w = canvas.width, h = canvas.height;
    for (var x = 0; x < w; x++) {{
      ctx.fillStyle = getColor(vmin + (vmax-vmin)*x/w, vmin, vmax, palette);
      ctx.fillRect(x, 0, 1, h);
    }}
    var suffix = mode === 'abs' ? ' voix' : ' %';
    var fmt = function(v) {{ return (mode !== 'abs') ? v.toFixed(1)+suffix : Math.round(v)+''; }};
    document.getElementById('legend-title').textContent = title;
    document.getElementById('legend-range').textContent = fmt(vmin) + '  →  ' + fmt(vmax);
  }}

  // ── Mise à jour principale ───────────────────────────────────────────────
  window.updateView = function() {{
    currentLayer = parseInt(document.getElementById('layerSelect').value);
    var cfg     = LAYERS[currentLayer];
    var palette = cfg.palette;
    var div     = cfg.div;
    var mode    = currentMode;
    var key     = '_v' + currentLayer + '_' + mode;
    var range   = getRange(currentLayer, mode);
    var vmin = range[0], vmax = range[1];

    // Pour les couches divergentes, centrer sur 0
    if (div) {{
      var ext = Math.max(Math.abs(vmin), Math.abs(vmax));
      vmin = -ext; vmax = ext;
    }}

    var gjLayer = findGeoJsonLayer();
    if (!gjLayer) {{ console.warn('GeoJSON layer not found'); return; }}

    gjLayer.eachLayer(function(l) {{
      var props = l.feature && l.feature.properties;
      if (!props) return;
      var v = props[key];
      l.setStyle({{
        fillColor: getColor(v, vmin, vmax, palette),
        color: 'white',
        weight: 0.5,
        fillOpacity: 0.85,
      }});
      // Rebind popup avec le bon mode
      l.unbindPopup();
      l.bindPopup(buildPopup(props, mode), {{maxWidth: 360}});
    }});

    drawLegend(palette, vmin, vmax, cfg.name, mode);
  }};

  window.setMode = function(mode) {{
    currentMode = mode;
    document.querySelectorAll('.modeBtn').forEach(function(b) {{
      b.classList.toggle('active', b.textContent.trim() === MODE_LABELS[mode]);
    }});
    window.updateView();
  }};

  // Init après chargement complet de Leaflet
  window.addEventListener('load', function() {{
    setTimeout(window.updateView, 400);
  }});
}})();
</script>
"""

html = html.replace("</body>", custom + "\n</body>")

with open(output, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\n✓ Sauvegardé : {output}")

# ═══════════════════════════════════════════════════════════════════════════════
# 8. GRAPHIQUE PNG — Comparaison des stocks de voix
# ═══════════════════════════════════════════════════════════════════════════════

fig, ax = plt.subplots(figsize=(8, 10), dpi=120)

# Agrégation par bureau
munic_data = {}

# Briançon T1
munic_data["Briançon T1"] = df["Nombre de voix de la liste 01_t1"].sum()

# Piquemal T1 et T2
munic_data["Piquemal T1"] = df["Nombre de voix de la liste 09"].sum()
munic_data["Piquemal T2"] = df["Nombre de voix de la liste 02_t2"].sum()

# Moudenc T1 et T2
munic_data["Moudenc T1"] = df["Nombre de voix de la liste 05"].sum()
munic_data["Moudenc T2"] = df["Nombre de voix de la liste 01_t2"].sum()

# Européennes (si disponibles)
euro_data = {}
if euro_loaded and df_euro is not None:
    # Glucksmann (liste 11)
    if 11 in EURO_LISTES:
        euro_data["Glucksmann (EURO)"] = df_euro["euro_11"].sum() if "euro_11" in df_euro.columns else 0
    # Aubry (liste 29)
    if 29 in EURO_LISTES:
        euro_data["Aubry (EURO)"] = df_euro["euro_29"].sum() if "euro_29" in df_euro.columns else 0

all_data = {**munic_data, **euro_data}

# Couleurs
colors_map = {
    "Briançon T1": "#e91e63",
    "Piquemal T1": "#8e24aa",
    "Piquemal T2": "#c77dff",
    "Moudenc T1": "#3949ab",
    "Moudenc T2": "#7986cb",
    "Glucksmann (EURO)": "#ff69b4",
    "Aubry (EURO)": "#9333ea",
}

x_pos = range(len(all_data))
labels = list(all_data.keys())
values = list(all_data.values())
colors = [colors_map.get(label, "#999") for label in labels]

bars = ax.bar(x_pos, values, color=colors, edgecolor="black", linewidth=1.5, alpha=0.85)

# Annotations sur les barres
for bar, val in zip(bars, values):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f"{int(val):,}".replace(",", " "),
            ha='center', va='bottom', fontsize=11, fontweight='bold')

ax.set_ylabel("Nombre de voix (total Toulouse)", fontsize=12, fontweight="bold")
ax.set_xlabel("", fontsize=11)
ax.set_xticks(x_pos)
ax.set_xticklabels(labels, fontsize=10, rotation=15, ha='right')
ax.grid(axis='y', alpha=0.3, linestyle='--')
ax.set_axisbelow(True)

fig.suptitle("Comparaison des stocks de voix — Municipales T1/T2 & Européennes",
             fontsize=13, fontweight="bold", y=0.98)

plt.tight_layout()
plt.savefig("comparaison_voix.png", dpi=120, bbox_inches='tight')
plt.close()

print(f"✓ Graphique sauvegardé : comparaison_voix.png")
print(f"  Briançon T1: {int(munic_data['Briançon T1']):,}")
print(f"  Piquemal T1: {int(munic_data['Piquemal T1']):,} | T2: {int(munic_data['Piquemal T2']):,}")
print(f"  Moudenc T1:  {int(munic_data['Moudenc T1']):,} | T2: {int(munic_data['Moudenc T2']):,}")
if euro_data:
    for label, val in euro_data.items():
        print(f"  {label}: {int(val):,}")
