"""
Carte des résultats des élections municipales 2026 - Toulouse
Génère une carte HTML interactive multi-couches avec switch de mode.

Dépendances : pip install pandas folium branca matplotlib
Usage       : python carte_elections.py
Entrées     : resultats-elections-municipales-2026-1er-tour.csv
              resultats-elections-municipales-2026-2nd-tour.csv
              elections-2024-bureaux-de-vote.geojson
Sortie      : carte_elections_toulouse.html
"""

import json, base64, io, re
import pandas as pd
import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from branca.colormap import LinearColormap
from branca.element import Element

# ═══════════════════════════════════════════════════════════════════════════════
# 1. CHARGEMENT
# ═══════════════════════════════════════════════════════════════════════════════

df1 = pd.read_csv("resultats-elections-municipales-2026-1er-tour.csv", sep=";", encoding="utf-8-sig")
df2 = pd.read_csv("resultats-elections-municipales-2026-2nd-tour.csv", sep=";", encoding="utf-8-sig")

df1["bv"] = df1["n° de bureau de vote"].astype(str).str.zfill(4)
df2["bv"] = df2["n° de bureau de vote"].astype(str).str.zfill(4)

for df in [df1, df2]:
    for col in df.columns:
        if col not in ("bv", "n° de bureau de vote"):
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

# ═══════════════════════════════════════════════════════════════════════════════
# 2. INDICATEURS
# ═══════════════════════════════════════════════════════════════════════════════

df = pd.merge(df1.set_index("bv"), df2.set_index("bv"), suffixes=("_t1","_t2"), left_index=True, right_index=True, how="inner")

ins   = df["Nombre d'inscrits_t1"]
exp1  = df["Nombre d'exprimés_t1"]
exp2  = df["Nombre d'exprimés_t2"]
vot1  = df["Nombre de votants_t1"]
vot2  = df["Nombre de votants_t2"]

def pct(num, den): return (num / den.replace(0, float("nan")) * 100).round(1)

stats = pd.DataFrame(index=df.index)
stats["inscrits"] = ins

# Helper pour ajouter abs + pct_exp + pct_ins
def add(key, series, denom_exp, denom_ins):
    stats[f"{key}_abs"]     = series.round(0).astype(int)
    stats[f"{key}_pct_exp"] = pct(series, denom_exp)
    stats[f"{key}_pct_ins"] = pct(series, denom_ins)

# T1 listes
add("t1_briancon",    df["Nombre de voix de la liste 01_t1"], exp1, ins)
add("t1_moudenc",     df["Nombre de voix de la liste 05"], exp1, ins)
add("t1_leonardelli", df["Nombre de voix de la liste 06"], exp1, ins)
add("t1_cottrel",     df["Nombre de voix de la liste 07"], exp1, ins)
add("t1_piquemal",    df["Nombre de voix de la liste 09"], exp1, ins)

# T1 participation
abst1 = df["Nombre d'abstentions_t1"]
bn1   = df["Nombre bulletins blancs_t1"] + df["Nombre bulletins nuls_t1"]
stats["t1_abst_abs"]     = abst1.astype(int)
stats["t1_abst_pct_exp"] = pct(abst1, exp1)   # % exprimés n'a pas de sens pour abst, on met % votants
stats["t1_abst_pct_ins"] = pct(abst1, ins)
stats["t1_bn_abs"]       = bn1.astype(int)
stats["t1_bn_pct_exp"]   = pct(bn1, vot1)     # % des votants (seul dénominateur pertinent)
stats["t1_bn_pct_ins"]   = pct(bn1, ins)

# T2 listes
add("t2_moudenc",  df["Nombre de voix de la liste 01_t2"], exp2, ins)
add("t2_piquemal", df["Nombre de voix de la liste 02_t2"], exp2, ins)

# T2 participation
abst2 = df["Nombre d'abstentions_t2"]
bn2   = df["Nombre bulletins blancs_t2"] + df["Nombre bulletins nuls_t2"]
stats["t2_abst_abs"]     = abst2.astype(int)
stats["t2_abst_pct_exp"] = pct(abst2, exp2)
stats["t2_abst_pct_ins"] = pct(abst2, ins)
stats["t2_bn_abs"]       = bn2.astype(int)
stats["t2_bn_pct_exp"]   = pct(bn2, vot2)
stats["t2_bn_pct_ins"]   = pct(bn2, ins)

# Surmobilisation (valeur signée, % inscrits)
bloc_droite_t1 = df["Nombre de voix de la liste 05"] + df["Nombre de voix de la liste 06"] + df["Nombre de voix de la liste 07"]
bloc_gauche_t1 = (df["Nombre de voix de la liste 09"] + df["Nombre de voix de la liste 01_t1"] + df["Nombre de voix de la liste 02_t1"] + df["Nombre de voix de la liste 03"] + df["Nombre de voix de la liste 04"] + df["Nombre de voix de la liste 10"])

surD = df["Nombre de voix de la liste 01_t2"] - bloc_droite_t1
surG = df["Nombre de voix de la liste 02_t2"] - bloc_gauche_t1

stats["sur_droite_abs"]     = surD.round(0).astype(int)
stats["sur_droite_pct_exp"] = pct(surD, exp2)   # divergent, % exprimés T2
stats["sur_droite_pct_ins"] = pct(surD, ins)
stats["sur_gauche_abs"]     = surG.round(0).astype(int)
stats["sur_gauche_pct_exp"] = pct(surG, exp2)
stats["sur_gauche_pct_ins"] = pct(surG, ins)

data = stats.to_dict("index")

# ═══════════════════════════════════════════════════════════════════════════════
# 3. DÉFINITION DES COUCHES
# ═══════════════════════════════════════════════════════════════════════════════
# (nom, col_abs, col_pct_exp, col_pct_ins, palette, divergente)

LAYERS = [
    ("T1 · Briançon",      "t1_briancon_abs",    "t1_briancon_pct_exp",    "t1_briancon_pct_ins",    ["#f0faf0","#4caf50","#1b5e20"], False),
    ("T1 · Moudenc",       "t1_moudenc_abs",     "t1_moudenc_pct_exp",     "t1_moudenc_pct_ins",     ["#e8eaf6","#3949ab","#0d1b6e"], False),
    ("T1 · Leonardelli",   "t1_leonardelli_abs", "t1_leonardelli_pct_exp", "t1_leonardelli_pct_ins", ["#f5efe6","#a0522d","#4e2408"], False),
    ("T1 · Cottrel",       "t1_cottrel_abs",     "t1_cottrel_pct_exp",     "t1_cottrel_pct_ins",     ["#eeeeee","#555555","#111111"], False),
    ("T1 · Piquemal",      "t1_piquemal_abs",    "t1_piquemal_pct_exp",    "t1_piquemal_pct_ins",    ["#f3e5f5","#8e24aa","#4a0072"], False),
    ("T1 · Abstention",    "t1_abst_abs",        "t1_abst_pct_ins",        "t1_abst_pct_ins",        ["#fff9e6","#f4a261","#7b2d00"], False),
    ("T1 · Blancs & Nuls", "t1_bn_abs",          "t1_bn_pct_exp",          "t1_bn_pct_ins",          ["#f5f5f5","#bdbdbd","#424242"], False),
    ("T2 · Moudenc",       "t2_moudenc_abs",     "t2_moudenc_pct_exp",     "t2_moudenc_pct_ins",     ["#e8eaf6","#3949ab","#0d1b6e"], False),
    ("T2 · Piquemal",      "t2_piquemal_abs",    "t2_piquemal_pct_exp",    "t2_piquemal_pct_ins",    ["#f3e5f5","#8e24aa","#4a0072"], False),
    ("T2 · Abstention",    "t2_abst_abs",        "t2_abst_pct_ins",        "t2_abst_pct_ins",        ["#fff9e6","#f4a261","#7b2d00"], False),
    ("T2 · Blancs & Nuls", "t2_bn_abs",          "t2_bn_pct_exp",          "t2_bn_pct_ins",          ["#f5f5f5","#bdbdbd","#424242"], False),
    ("Surmobil. Droite",   "sur_droite_abs",     "sur_droite_pct_exp",     "sur_droite_pct_ins",     ["#4575b4","#f7f7f7","#d73027"], True),
    ("Surmobil. Gauche",   "sur_gauche_abs",     "sur_gauche_pct_exp",     "sur_gauche_pct_ins",     ["#4575b4","#f7f7f7","#d73027"], True),
]

MODES = ["abs", "pct_exp", "pct_ins"]
MODE_LABELS = {"abs": "Voix absolues", "pct_exp": "% exprimés", "pct_ins": "% inscrits"}
DEFAULT_MODE = "abs"

# ═══════════════════════════════════════════════════════════════════════════════
# 4. GEOJSON + POPUPS
# ═══════════════════════════════════════════════════════════════════════════════

with open("elections-2024-bureaux-de-vote.geojson", encoding="utf-8") as f:
    geojson = json.load(f)

bureaux_geo = {feat["properties"]["uniq_bdv"] for feat in geojson["features"]}
matched = set(stats.index) & bureaux_geo
print(f"GeoJSON : {len(geojson['features'])} bureaux — Jointure : {len(matched)}/{len(stats)} matchés")

centroides = {}
for feat in geojson["features"]:
    bv = feat["properties"]["uniq_bdv"]
    gp = feat["properties"].get("geo_point_2d")
    if gp:
        centroides[bv] = (gp["lat"], gp["lon"])

def fmt_val(val, mode, div):
    if not isinstance(val, (int, float)) or (isinstance(val, float) and val != val):
        return "–"
    if mode == "abs":
        return f"{int(val):+}" if div else f"{int(val)}"
    return f"{val:+.1f} %" if div else f"{val:.1f} %"

for feat in geojson["features"]:
    bv  = feat["properties"]["uniq_bdv"]
    row = data.get(bv, {})
    lieu = feat["properties"].get("nom", "")
    ins_n = int(row.get("inscrits", 0)) if row else 0

    for mode in MODES:
        rows = ""
        for name, c_abs, c_pe, c_pi, _, div in LAYERS:
            col = c_abs if mode == "abs" else (c_pe if mode == "pct_exp" else c_pi)
            val = row.get(col, "–") if row else "–"
            rows += (
                f"<tr><td style='padding:1px 10px 1px 0;font-size:12px;white-space:nowrap'>{name}</td>"
                f"<td style='text-align:right;font-size:12px;font-weight:600'>{fmt_val(val, mode, div)}</td></tr>"
            )
        feat["properties"][f"_popup_{mode}"] = (
            f"<b style='font-size:13px'>Bureau {bv}</b><br>"
            f"<span style='color:#555;font-size:11px'>{lieu}</span><br>"
            f"<span style='font-size:11px'>Inscrits : {ins_n}</span>"
            f"<table style='margin-top:6px;border-collapse:collapse'>{rows}</table>"
        )
    feat["properties"]["_tooltip"] = f"Bureau {bv} — {lieu}"

# ═══════════════════════════════════════════════════════════════════════════════
# 5. SCATTERPLOTS
# ═══════════════════════════════════════════════════════════════════════════════

SCATTERS = [
    ("Abstention T1 vs. Piquemal T1",   "t1_abst_pct_ins", "t1_piquemal_pct_ins", "Abstention T1 (% inscrits)", "Piquemal T1 (% inscrits)", "#8e24aa"),
    ("Abstention T2 vs. Piquemal T2",   "t2_abst_pct_ins", "t2_piquemal_pct_ins", "Abstention T2 (% inscrits)", "Piquemal T2 (% inscrits)", "#8e24aa"),
    ("Abstention T1 vs. Moudenc T1",    "t1_abst_pct_ins", "t1_moudenc_pct_ins",  "Abstention T1 (% inscrits)", "Moudenc T1 (% inscrits)",  "#3949ab"),
    ("Piquemal T1 vs. T2",              "t1_piquemal_pct_ins", "t2_piquemal_pct_ins", "Piquemal T1 (% inscrits)", "Piquemal T2 (% inscrits)", "#8e24aa"),
    ("Moudenc T1 vs. T2",               "t1_moudenc_pct_ins",  "t2_moudenc_pct_ins",  "Moudenc T1 (% inscrits)",  "Moudenc T2 (% inscrits)",  "#3949ab"),
    ("Surmobil. Droite vs. Gauche",     "sur_droite_pct_ins",  "sur_gauche_pct_ins",  "Surmobil. Droite (pts %ins)", "Surmobil. Gauche (pts %ins)", "#555"),
]

scatter_html = ""
bvs_in_geo = [bv for bv in stats.index if bv in bureaux_geo]

for title, cx, cy, xlabel, ylabel, color in SCATTERS:
    xs = stats.loc[bvs_in_geo, cx].values
    ys = stats.loc[bvs_in_geo, cy].values

    fig, ax = plt.subplots(figsize=(4.8, 3.8))
    ax.scatter(xs, ys, s=14, alpha=0.55, color=color, linewidths=0)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.tick_params(labelsize=8)
    fig.tight_layout(pad=0.8)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode()
    scatter_html += f'<img src="data:image/png;base64,{b64}" style="width:100%;border-radius:5px;margin-bottom:14px">'

print(f"{len(SCATTERS)} scatterplots générés")

# ═══════════════════════════════════════════════════════════════════════════════
# 6. CARTE FOLIUM — 3 SETS DE LAYERS (un par mode)
# ═══════════════════════════════════════════════════════════════════════════════

m = folium.Map(location=[43.604, 1.444], zoom_start=12, tiles=None)
folium.TileLayer("CartoDB positron", name="Fond de carte", show=True, control=False).add_to(m)

# On génère les layers pour les 3 modes.
# Chaque FeatureGroup reçoit un id CSS : layer-{mode}-{i}
# Le LayerControl n'est PAS utilisé (on le masque et on gère la visibilité manuellement).

layer_names = [l[0] for l in LAYERS]

for mode in MODES:
    for i, (name, c_abs, c_pe, c_pi, palette, div) in enumerate(LAYERS):
        col = c_abs if mode == "abs" else (c_pe if mode == "pct_exp" else c_pi)

        vals = [data[feat["properties"]["uniq_bdv"]][col]
                for feat in geojson["features"]
                if feat["properties"]["uniq_bdv"] in data
                and isinstance(data[feat["properties"]["uniq_bdv"]].get(col), (int, float))]
        if not vals:
            continue

        if div:
            vmax = max(abs(min(vals)), abs(max(vals))) or 1
            vmin = -vmax
        else:
            vmin, vmax = min(vals), max(vals)

        colormap = LinearColormap(palette, vmin=vmin, vmax=vmax)

        def make_style(cmap, col, vmin, vmax):
            def fn(feature):
                bv = feature["properties"]["uniq_bdv"]
                row = data.get(bv)
                v = row.get(col) if row else None
                if isinstance(v, (int, float)) and v == v:
                    color = cmap(max(vmin, min(vmax, v)))
                else:
                    color = "#cccccc"
                return {"fillColor": color, "color": "white", "weight": 0.5, "fillOpacity": 0.85}
            return fn

        # Visible uniquement si mode == DEFAULT_MODE et i == 0
        show = (mode == DEFAULT_MODE) and (i == 0)
        fg_name = f"__layer__{mode}__{i}"  # identifiant interne, on le cachera
        layer = folium.FeatureGroup(name=fg_name, show=show)

        folium.GeoJson(
            geojson,
            style_function=make_style(colormap, col, vmin, vmax),
            tooltip=folium.GeoJsonTooltip(fields=["_tooltip"], aliases=[""], labels=False),
            popup=folium.GeoJsonPopup(fields=[f"_popup_{mode}"], aliases=[""], labels=False, max_width=360),
        ).add_to(layer)

        layer.add_to(m)

# LayerControl masqué (on en a besoin pour que Folium génère les groupes JS,
# mais on le cache visuellement et on le remplace par notre propre UI)
folium.LayerControl(collapsed=True).add_to(m)

# ═══════════════════════════════════════════════════════════════════════════════
# 7. SAUVEGARDE + INJECTION JS/CSS CUSTOM
# ═══════════════════════════════════════════════════════════════════════════════

output = "carte_elections_toulouse.html"
m.save(output)

# Lire le HTML généré pour y injecter notre interface
with open(output, encoding="utf-8") as f:
    html = f.read()

# Construire la liste JS des layer names pour chaque mode
js_layer_names = json.dumps(layer_names)
js_modes       = json.dumps(MODES)
js_mode_labels = json.dumps(MODE_LABELS)
js_n_layers    = len(LAYERS)

# Pré-calculer les fragments HTML pour éviter les backslashes dans les f-strings
options_html = "".join(
    f'<option value="{i}">{n}</option>' for i, (n, *_) in enumerate(LAYERS)
)
buttons_html = "".join(
    '<button class="modeBtn' + (' active' if m == DEFAULT_MODE else '') + '"'
    ' onclick="setMode(\'' + m + '\')">'
    + MODE_LABELS[m] + '</button>'
    for m in MODES
)


custom = f"""
<style>
  /* Cacher le LayerControl Folium natif */
  .leaflet-control-layers {{ display: none !important; }}

  #ctrl-bar {{
    position: fixed; top: 12px; left: 50%; transform: translateX(-50%);
    z-index: 9999; background: white; border-radius: 8px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.18); padding: 7px 12px;
    display: flex; align-items: center; gap: 10px; font-family: sans-serif; font-size: 13px;
  }}
  #ctrl-bar label {{ color: #444; font-weight: 600; margin-right: 2px; }}
  .modeBtn {{
    padding: 4px 13px; border: 1.5px solid #ccc; border-radius: 5px;
    background: white; cursor: pointer; font-size: 12px; transition: all 0.12s;
  }}
  .modeBtn.active {{ background: #3949ab; color: white; border-color: #3949ab; }}
  .modeBtn:hover:not(.active) {{ background: #f0f4ff; }}
  #ctrl-bar select {{
    padding: 4px 8px; border: 1.5px solid #ccc; border-radius: 5px;
    font-size: 12px; background: white; cursor: pointer; max-width: 200px;
  }}

  #scatter-panel {{
    position: fixed; right: 0; top: 0; bottom: 0; width: 330px;
    background: #f8f8f8; border-left: 1px solid #ddd;
    overflow-y: auto; z-index: 9998;
    padding: 55px 12px 20px;
    font-family: sans-serif;
  }}
  #scatter-panel h3 {{
    font-size: 12px; font-weight: 700; color: #444;
    text-transform: uppercase; letter-spacing: .06em;
    margin: 0 0 12px;
  }}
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

<div id="scatter-panel">
  <h3>Scatterplots · 1 point / bureau</h3>
  {scatter_html}
</div>

<script>
(function() {{
  var currentMode  = "{DEFAULT_MODE}";
  var currentLayer = 0;
  var modes        = {js_modes};
  var nLayers      = {js_n_layers};

  // Récupérer tous les FeatureGroups par leur nom interne __layer__MODE__IDX
  function getGroup(mode, idx) {{
    var name = "__layer__" + mode + "__" + idx;
    var groups = document.querySelectorAll(".leaflet-pane.leaflet-overlay-pane > *");
    // On passe par l'objet Leaflet directement
    var mapObj = null;
    for (var k in window) {{
      if (window[k] && window[k]._layers && window[k].getCenter) {{
        mapObj = window[k]; break;
      }}
    }}
    if (!mapObj) return null;
    for (var id in mapObj._layers) {{
      var l = mapObj._layers[id];
      if (l.options && l.options.name === name) return l;
    }}
    return null;
  }}

  function updateView() {{
    currentLayer = parseInt(document.getElementById("layerSelect").value);
    modes.forEach(function(mode) {{
      for (var i = 0; i < nLayers; i++) {{
        var g = getGroup(mode, i);
        if (!g) return;
        var visible = (mode === currentMode) && (i === currentLayer);
        var mapObj = null;
        for (var k in window) {{
          if (window[k] && window[k]._layers && window[k].getCenter) {{
            mapObj = window[k]; break;
          }}
        }}
        if (mapObj) {{
          if (visible) {{ mapObj.addLayer(g); }} else {{ mapObj.removeLayer(g); }}
        }}
      }}
    }});
  }}

  window.setMode = function(mode) {{
    currentMode = mode;
    document.querySelectorAll(".modeBtn").forEach(function(b) {{
      b.classList.toggle("active", b.textContent.trim() === {js_mode_labels}[mode]);
    }});
    updateView();
  }};

  // Init : cacher tout sauf DEFAULT_MODE + layer 0
  window.addEventListener("load", function() {{
    setTimeout(updateView, 300);
  }});
}})();
</script>
"""

# Injecter avant </body>
html = html.replace("</body>", custom + "\n</body>")

with open(output, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\n✓ Sauvegardé : {output}")
