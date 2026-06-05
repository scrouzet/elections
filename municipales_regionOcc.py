"""
Carte électorale Occitanie - Communes - Comparaison 2020/2026
Objectif : identifier les communes pro-ENR pour prospection AREC

DONNÉES REQUISES (à télécharger manuellement sur data.gouv.fr) :
  - 2026 T1 élus : https://www.data.gouv.fr/datasets/elections-municipales-2026-resultats-du-premier-tour
    → "Municipales 2026 - Candidats Elus - Tour 1_2026-03-20.csv"
  - 2026 T2 élus : https://www.data.gouv.fr/datasets/elections-municipales-2026-resultats-du-second-tour
    → "Municipales 2026 - Candidats Elus - France entière - Tour 2_2026-03-23.csv"
  - 2020 élus   : https://www.data.gouv.fr/datasets/municipales-2020-resultats-2nd-tour
    → "Liste des élus - élections municipales 2020 (1er et 2d tour)" (.txt ou .xlsx)
  - Contours communes : téléchargé automatiquement depuis geo.api.gouv.fr

DÉPENDANCES :
  pip install pandas folium requests geopandas openpyxl
"""

import pandas as pd
import geopandas as gpd
import folium
import json
import requests
from pathlib import Path

# ─── FICHIERS D'ENTRÉE ────────────────────────────────────────────────────────
# Mets ici les chemins vers les fichiers CSV/TXT téléchargés depuis data.gouv.fr

ELUS_2026_T1 = "data/municipales-2026-candidats-elus-france-entiere-tour-1-2026-03-20.csv"
ELUS_2026_T2 = "data/municipales-2026-candidats-elus-france-entiere-tour-2-2026-03-23.csv"
ELUS_2020_T2 = "data/municipales-2020-candidats-elus-france-entiere-tour-2.csv"
OUTPUT_HTML  = "data/carte_occitanie_enr.html"

# ─── DÉPARTEMENTS OCCITANIE ───────────────────────────────────────────────────
DEPS_OCCITANIE = [
    "09",  # Ariège
    "11",  # Aude
    "12",  # Aveyron
    "30",  # Gard
    "31",  # Haute-Garonne
    "32",  # Gers
    "34",  # Hérault
    "46",  # Lot
    "48",  # Lozère
    "65",  # Hautes-Pyrénées
    "66",  # Pyrénées-Orientales
    "81",  # Tarn
    "82",  # Tarn-et-Garonne
]

# ─── SCORE ENR PAR NUANCE POLITIQUE ──────────────────────────────────────────
# Source des nuances : nomenclature officielle du Ministère de l'Intérieur
# Ajuste si besoin selon ta connaissance terrain (certains élus LR sont pro-ENR)

NUANCE_ENR = {
    # 🟢 Favorable ENR
    "LVEC": "favorable",   # Europe Écologie Les Verts / EELV
    "LECO": "favorable",   # Écologistes
    "LGEN": "favorable",   # Génération·s
    "LFI":  "favorable",   # La France Insoumise
    "LCOM": "favorable",   # Parti Communiste
    "LEXG": "favorable",   # Extrême gauche
    "LSOC": "neutre",      # Parti Socialiste
    "LRDG": "neutre",      # Parti Radical de Gauche
    "LDVG": "neutre",      # Divers gauche
    "LMDM": "neutre",      # Modem / centre
    "LREM": "neutre",      # Renaissance / LREM
    "LHOR": "neutre",      # Horizons
    "LDIV": "neutre",      # Divers / sans étiquette
    "LDVD": "peu_favorable",  # Divers droite
    "LLR":  "peu_favorable",  # Les Républicains
    "LUDI": "peu_favorable",  # UDI
    "LREG": "neutre",         # Régionaliste
    "RN":   "peu_favorable",  # Rassemblement National
    "LEXD": "peu_favorable",  # Extrême droite
}

# Couleurs pour la carte
COULEUR_ENR = {
    "favorable":     "#2ecc71",   # vert
    "neutre":        "#f39c12",   # orange
    "peu_favorable": "#e74c3c",   # rouge
    "inconnu":       "#bdc3c7",   # gris
}

# ─── FONCTIONS ────────────────────────────────────────────────────────────────

def charger_elus_2026(fichier_t1: str, fichier_t2: str) -> pd.DataFrame:
    """
    Charge et fusionne les élus 2026 T1 et T2.
    Un élu au T2 remplace le T1 pour la même commune.

    Structure attendue (colonnes clés du Ministère de l'Intérieur) :
      Code du département, Code de la commune, Libellé de la commune,
      Nom, Prénom, Nuance Liste, Libellé Abrégé de Liste, Elu (O/N)

    Si les noms de colonnes diffèrent, ajuste le dict COLS_2026 ci-dessous.
    """
    COLS_2026 = {
        "dep":     "Code du département",
        "com":     "Code de la commune",
        "nom_com": "Libellé de la commune",
        "nuance":  "Nuance Liste",
        "liste":   "Libellé Abrégé de Liste",
        "elu":     "Elu",          # 'O' = élu, 'N' = non élu
        "ordre":   "Rang dans la liste",  # pour identifier la tête de liste
    }

    def lire_csv(fichier):
        return pd.read_csv(fichier, sep=";", encoding="latin-1", dtype=str, low_memory=False)

    t1 = lire_csv(fichier_t1)
    t2 = lire_csv(fichier_t2)

    # Garder uniquement les têtes de liste élues (rang 1 = maire)
    def extraire_maires(df, tour):
        col_elu   = COLS_2026["elu"]
        col_ordre = COLS_2026["ordre"]
        col_dep   = COLS_2026["dep"]
        col_com   = COLS_2026["com"]

        elus = df[df[col_elu].str.strip().str.upper() == "O"].copy()
        # Le maire est la tête de liste (rang 1), ou à défaut le 1er élu
        if col_ordre in elus.columns:
            elus[col_ordre] = pd.to_numeric(elus[col_ordre], errors="coerce")
            elus = elus.sort_values(col_ordre)
        # Une seule ligne par commune = la tête de liste
        maires = elus.drop_duplicates(subset=[col_dep, col_com], keep="first")
        maires = maires[[col_dep, col_com, COLS_2026["nom_com"], COLS_2026["nuance"], COLS_2026["liste"]]].copy()
        maires.columns = ["dep", "com", "nom_commune", "nuance", "liste"]
        maires["tour"] = tour
        return maires

    maires_t1 = extraire_maires(t1, "T1")
    maires_t2 = extraire_maires(t2, "T2")

    # T2 remplace T1 pour les communes qui ont eu un second tour
    communes_t2 = set(zip(maires_t2["dep"], maires_t2["com"]))
    maires_t1_seuls = maires_t1[~maires_t1.apply(lambda r: (r["dep"], r["com"]) in communes_t2, axis=1)]

    maires_2026 = pd.concat([maires_t1_seuls, maires_t2], ignore_index=True)
    maires_2026["code_insee"] = maires_2026["dep"] + maires_2026["com"]
    return maires_2026


def charger_elus_2020(fichier: str) -> pd.DataFrame:
    """
    Charge les élus 2020.

    Structure attendue du fichier TXT (séparateur tabulation) :
      Code du département, Code de la commune, Libellé de la commune,
      Nuance Liste, Libellé Abrégé de Liste, Ordre, ...

    Si tu as le .xlsx, change sep="\t" par pd.read_excel().
    """
    COLS_2020 = {
        "dep":     "Code du département",
        "com":     "Code de la commune",
        "nom_com": "Libellé de la commune",
        "nuance":  "Nuance Liste",
        "liste":   "Libellé Abrégé de Liste",
        "ordre":   "Ordre",
    }

    if fichier.endswith(".xlsx"):
        df = pd.read_excel(fichier, dtype=str)
    else:
        df = pd.read_csv(fichier, sep="\t", encoding="latin-1", dtype=str, low_memory=False)

    col_dep   = COLS_2020["dep"]
    col_com   = COLS_2020["com"]
    col_ordre = COLS_2020["ordre"]

    if col_ordre in df.columns:
        df[col_ordre] = pd.to_numeric(df[col_ordre], errors="coerce")
        df = df.sort_values(col_ordre)

    maires = df.drop_duplicates(subset=[col_dep, col_com], keep="first")
    maires = maires[[col_dep, col_com, COLS_2020["nom_com"], COLS_2020["nuance"], COLS_2020["liste"]]].copy()
    maires.columns = ["dep", "com", "nom_commune", "nuance", "liste"]
    maires["code_insee"] = maires["dep"] + maires["com"]
    return maires


def ajouter_score_enr(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute une colonne 'score_enr' selon la nuance politique."""
    df = df.copy()
    df["score_enr"] = df["nuance"].map(NUANCE_ENR).fillna("inconnu")
    return df


def telecharger_geojson_occitanie() -> gpd.GeoDataFrame:
    """
    Télécharge les contours des communes d'Occitanie depuis l'API géo officielle.
    Utilise un cache local pour éviter de retélécharger à chaque run.
    """
    cache = Path("communes_occitanie.geojson")
    if cache.exists():
        print("Chargement GeoJSON depuis le cache...")
        return gpd.read_file(cache)

    print("Téléchargement des contours communes Occitanie...")
    features = []
    for dep in DEPS_OCCITANIE:
        url = f"https://geo.api.gouv.fr/departements/{dep}/communes?geometry=contour&format=geojson&type=commune-actuelle"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        features.extend(data["features"])
        print(f"  Dép. {dep} : {len(data['features'])} communes")

    geojson = {"type": "FeatureCollection", "features": features}
    with open(cache, "w") as f:
        json.dump(geojson, f)

    gdf = gpd.GeoDataFrame.from_features(features)
    gdf["code_insee"] = gdf["code"]
    return gdf


def comparer_nuances(nuance_2020: str, nuance_2026: str) -> str:
    """Retourne le sens du changement politique entre 2020 et 2026."""
    score = {"favorable": 2, "neutre": 1, "peu_favorable": 0, "inconnu": -1}
    s20 = score.get(NUANCE_ENR.get(nuance_2020, "inconnu"), -1)
    s26 = score.get(NUANCE_ENR.get(nuance_2026, "inconnu"), -1)
    if s20 < 0 or s26 < 0:
        return "données manquantes"
    if s26 > s20:
        return "⬆️ plus favorable ENR"
    if s26 < s20:
        return "⬇️ moins favorable ENR"
    return "➡️ stable"


def creer_carte(gdf_communes, maires_2026, maires_2020):
    """Crée la carte Folium interactive."""

    # Fusionner les données électorales sur le GeoDataFrame
    gdf = gdf_communes.merge(
        maires_2026[["code_insee", "nuance", "liste", "score_enr"]].rename(
            columns={"nuance": "nuance_2026", "liste": "liste_2026", "score_enr": "enr_2026"}
        ),
        on="code_insee", how="left"
    ).merge(
        maires_2020[["code_insee", "nuance", "liste", "score_enr"]].rename(
            columns={"nuance": "nuance_2020", "liste": "liste_2020", "score_enr": "enr_2020"}
        ),
        on="code_insee", how="left"
    )

    gdf["enr_2026"] = gdf["enr_2026"].fillna("inconnu")
    gdf["enr_2020"] = gdf["enr_2020"].fillna("inconnu")
    gdf["couleur"]  = gdf["enr_2026"].map(COULEUR_ENR)

    gdf["changement"] = gdf.apply(
        lambda r: comparer_nuances(r.get("nuance_2020", ""), r.get("nuance_2026", "")),
        axis=1
    )

    # Carte centrée sur l'Occitanie
    carte = folium.Map(
        location=[43.6, 2.5],
        zoom_start=7,
        tiles="CartoDB positron"
    )

    # Calque 2026 - score ENR
    def style_commune(feature):
        code = feature["properties"].get("code_insee", "")
        row = gdf[gdf["code_insee"] == code]
        couleur = row["couleur"].values[0] if len(row) > 0 else "#bdc3c7"
        return {
            "fillColor": couleur,
            "color": "#666",
            "weight": 0.5,
            "fillOpacity": 0.75,
        }

    def popup_commune(feature):
        props = feature["properties"]
        code  = props.get("code_insee", "")
        nom   = props.get("nom", props.get("name", code))
        row   = gdf[gdf["code_insee"] == code]
        if len(row) == 0:
            return folium.Popup(f"<b>{nom}</b><br>Pas de données", max_width=280)

        r = row.iloc[0]
        html = f"""
        <div style="font-family: sans-serif; font-size: 13px; min-width: 220px">
          <b style="font-size:15px">{nom}</b> ({code})<br>
          <hr style="margin:4px 0">
          <b>2026</b> — {r.get('liste_2026', 'N/D')}
            <span style="color:{COULEUR_ENR.get(r.get('enr_2026','inconnu'), '#999')}">■</span>
            <i>{r.get('nuance_2026', 'N/D')}</i><br>
          <b>2020</b> — {r.get('liste_2020', 'N/D')}
            <span style="color:{COULEUR_ENR.get(r.get('enr_2020','inconnu'), '#999')}">■</span>
            <i>{r.get('nuance_2020', 'N/D')}</i><br>
          <br>
          <b>Évolution ENR :</b> {r.get('changement', '?')}<br>
          <b>Score ENR 2026 :</b>
            <span style="
              background:{COULEUR_ENR.get(r.get('enr_2026','inconnu'), '#999')};
              color:white; padding:1px 6px; border-radius:4px
            ">{r.get('enr_2026', 'inconnu').replace('_', ' ')}</span>
        </div>
        """
        return folium.Popup(html, max_width=320)

    # Ajouter les polygones
    geojson_layer = folium.GeoJson(
        gdf.__geo_interface__,
        name="Communes Occitanie",
        style_function=style_commune,
        tooltip=folium.GeoJsonTooltip(
            fields=["nom"],
            aliases=["Commune :"],
            localize=True,
        ),
    )
    for feature in geojson_layer.data["features"]:
        code = feature["properties"].get("code", feature["properties"].get("code_insee", ""))
        feature["properties"]["code_insee"] = code
        feature["properties"]["nom"] = feature["properties"].get("nom", feature["properties"].get("name", ""))

    geojson_layer.add_to(carte)

    # Popups individuels par commune
    for _, row in gdf.iterrows():
        if row.geometry is None:
            continue
        centroid = row.geometry.centroid
        popup_html = f"""
        <div style="font-family: sans-serif; font-size: 13px; min-width: 220px">
          <b style="font-size:15px">{row.get('nom', row['code_insee'])}</b> ({row['code_insee']})<br>
          <hr style="margin:4px 0">
          <b>2026</b> — {row.get('liste_2026', 'N/D')}
            &nbsp;<span style="color:{COULEUR_ENR.get(row.get('enr_2026','inconnu'), '#999')}">■</span>
            <i>{row.get('nuance_2026', 'N/D')}</i><br>
          <b>2020</b> — {row.get('liste_2020', 'N/D')}
            &nbsp;<span style="color:{COULEUR_ENR.get(row.get('enr_2020','inconnu'), '#999')}">■</span>
            <i>{row.get('nuance_2020', 'N/D')}</i><br>
          <br>
          <b>Évolution ENR :</b> {row.get('changement', '?')}<br>
          <b>Score ENR 2026 :</b>
            <span style="
              background:{COULEUR_ENR.get(row.get('enr_2026','inconnu'), '#999')};
              color:white; padding:1px 6px; border-radius:4px
            ">{str(row.get('enr_2026', 'inconnu')).replace('_', ' ')}</span>
        </div>
        """
        folium.CircleMarker(
            location=[centroid.y, centroid.x],
            radius=1,
            color="transparent",
            fill=False,
            popup=folium.Popup(popup_html, max_width=320),
        ).add_to(carte)

    # Légende
    legende = """
    <div style="
        position: fixed; bottom: 30px; left: 30px; z-index: 1000;
        background: white; padding: 12px 16px; border-radius: 8px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.2); font-family: sans-serif; font-size: 13px;
    ">
      <b>Score ENR 2026</b><br>
      <span style="color:#2ecc71">■</span> Favorable<br>
      <span style="color:#f39c12">■</span> Neutre / incertain<br>
      <span style="color:#e74c3c">■</span> Peu favorable<br>
      <span style="color:#bdc3c7">■</span> Données inconnues<br>
    </div>
    """
    carte.get_root().html.add_child(folium.Element(legende))

    folium.LayerControl().add_to(carte)
    return carte


def exporter_csv_prospects(maires_2026, maires_2020, output="prospects_enr.csv"):
    """
    Exporte un CSV des communes 'favorites' : favorables ENR en 2026,
    triées par : favorable > neutre, et par évolution positive depuis 2020.
    """
    merged = maires_2026.merge(
        maires_2020[["code_insee", "nuance", "score_enr"]].rename(
            columns={"nuance": "nuance_2020", "score_enr": "enr_2020"}
        ),
        on="code_insee", how="left"
    )

    merged["changement"] = merged.apply(
        lambda r: comparer_nuances(r.get("nuance_2020", ""), r.get("nuance", "")),
        axis=1
    )

    # Priorité : favorable, puis ceux qui ont progressé vers ENR
    ordre_enr = {"favorable": 0, "neutre": 1, "peu_favorable": 2, "inconnu": 3}
    merged["_sort"] = merged["score_enr"].map(ordre_enr).fillna(3)
    merged = merged.sort_values("_sort")

    prospects = merged[merged["score_enr"].isin(["favorable", "neutre"])].copy()
    prospects = prospects.drop(columns=["_sort"])
    prospects.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"✅ {len(prospects)} communes exportées dans {output}")
    return prospects


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print("=== Carte ENR Occitanie - Municipales 2020/2026 ===\n")

    # 1. Charger les élus
    print("Chargement des élus 2026...")
    maires_2026 = charger_elus_2026(ELUS_2026_T1, ELUS_2026_T2)
    maires_2026 = ajouter_score_enr(maires_2026)
    maires_2026 = maires_2026[maires_2026["dep"].isin(DEPS_OCCITANIE)]
    print(f"  → {len(maires_2026)} communes en Occitanie (2026)")

    print("Chargement des élus 2020...")
    maires_2020 = charger_elus_2020(ELUS_2020)
    maires_2020 = ajouter_score_enr(maires_2020)
    maires_2020 = maires_2020[maires_2020["dep"].isin(DEPS_OCCITANIE)]
    print(f"  → {len(maires_2020)} communes en Occitanie (2020)")

    # 2. Contours géographiques
    print("Chargement des contours communes...")
    gdf = telecharger_geojson_occitanie()
    gdf["code_insee"] = gdf["code"]
    # Assurer que 'nom' existe
    if "nom" not in gdf.columns and "name" in gdf.columns:
        gdf["nom"] = gdf["name"]

    # 3. Carte
    print("Génération de la carte...")
    carte = creer_carte(gdf, maires_2026, maires_2020)
    carte.save(OUTPUT_HTML)
    print(f"✅ Carte sauvegardée : {OUTPUT_HTML}")

    # 4. Export prospects
    print("Export CSV des prospects AREC...")
    exporter_csv_prospects(maires_2026, maires_2020)

    print("\nTerminé !")


if __name__ == "__main__":
    main()
