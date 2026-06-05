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
  pip install pandas folium requests geopandas duckdb
"""

import pandas as pd
import geopandas as gpd
import folium
import json
import requests
import duckdb
from pathlib import Path

# ─── FICHIERS D'ENTRÉE ────────────────────────────────────────────────────────
# Mets ici les chemins vers les fichiers CSV/TXT téléchargés depuis data.gouv.fr

ELUS_2026_T1  = "data/municipales-2026-candidats-elus-france-entiere-tour-1-2026-03-20.csv"
ELUS_2026_T2  = "data/municipales-2026-candidats-elus-france-entiere-tour-2-2026-03-23.csv"
NUANCES_2020  = "data/rne-enrichi-couleur-politique.csv"

OUTPUT_HTML  = "carte_occitanie_enr.html"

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
    Charge les maires 2026 (T1 + T2) via DuckDB.
    Le fichier "Candidats Elus" ne contient QUE les élus — pas de filtre Elu nécessaire.
    On prend la 1ère ligne par commune (= tête de liste = maire).
    T2 est prioritaire sur T1 quand une commune a eu les deux tours.
    """
    # Noms de colonnes réels du fichier Ministère 2026
    COL_DEP    = "CODDPT"
    COL_COM    = "CODCOM"
    COL_NUANCE = "CODE_NUANCE_DE_LISTE"
    COL_LISTE  = "NOMPSN"   # On utilise le nom de la tête de liste comme label

    deps = ", ".join(f"'{d}'" for d in DEPS_OCCITANIE)

    con = duckdb.connect()
    con.execute(f"CREATE VIEW t1 AS SELECT * FROM read_csv_auto('{fichier_t1}', delim=';', header=true, ignore_errors=true)")
    con.execute(f"CREATE VIEW t2 AS SELECT * FROM read_csv_auto('{fichier_t2}', delim=';', header=true, ignore_errors=true)")

    query = f"""
        WITH brut AS (
            SELECT
                {COL_DEP}    AS dep,
                {COL_COM}    AS com,
                {COL_NUANCE} AS nuance,
                {COL_LISTE}  AS liste,
                'T1'         AS tour
            FROM t1
            WHERE {COL_DEP} IN ({deps})

            UNION ALL

            SELECT
                {COL_DEP}    AS dep,
                {COL_COM}    AS com,
                {COL_NUANCE} AS nuance,
                {COL_LISTE}  AS liste,
                'T2'         AS tour
            FROM t2
            WHERE {COL_DEP} IN ({deps})
        )
        SELECT dep, com, nuance, liste, tour
        FROM brut
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY dep, com
            ORDER BY tour DESC   -- T2 prioritaire sur T1
        ) = 1
    """

    df = con.execute(query).df()
    con.close()
    df["dep"] = df["dep"].str.zfill(2)
    df["com"] = df["com"].str.zfill(3)
    df["code_insee"] = df["dep"] + df["com"]
    df["nom_commune"] = ""   # pas disponible dans ce fichier, complété par le GeoJSON
    print(f"  DuckDB 2026 : {len(df)} communes chargées")
    return df


def charger_nuances_2020(fichier: str) -> pd.DataFrame:
    """
    Charge les nuances politiques 2020 par commune depuis le CSV Datactivist.
    Source : https://www.data.gouv.fr/datasets/communes-enrichies-avec-la-nuance-politique-france
    1.4 MB — contient code_insee et nuance pour toutes les communes de France.

    On affichera les colonnes au premier run si ça plante (décommenter le print).
    """
    df = pd.read_csv(fichier, dtype=str, sep=",")
    # print(df.columns.tolist())  # décommenter si KeyError

    # Colonnes attendues du fichier Datactivist — à ajuster si nécessaire
    COL_INSEE  = "cog_commune"   # "insee_com" ou "code_insee" selon la version
    COL_NUANCE = "nuance_mun"  # nuance du maire élu en 2020
    COL_LISTE  = "lib_nuance"  # libellé de la nuance

    # Essai avec fallback si les noms de colonnes varient
    for candidate in ["insee_com", "code_insee", "COM", "codecommune"]:
        if candidate in df.columns:
            COL_INSEE = candidate
            break

    for candidate in ["nuance_mun", "nuance", "CODE_NUANCE", "nuance_politique"]:
        if candidate in df.columns:
            COL_NUANCE = candidate
            break

    for candidate in ["lib_nuance", "libelle_nuance", "LIBNUA", "libelle"]:
        if candidate in df.columns:
            COL_LISTE = candidate
            break

    # Filtrer Occitanie : le code INSEE commence par le code département
    mask = df[COL_INSEE].str[:2].isin(DEPS_OCCITANIE)
    df = df[mask].copy()

    result = pd.DataFrame({
        "code_insee": df[COL_INSEE].values,
        "nuance":     df[COL_NUANCE].values,
        "liste":      df[COL_LISTE].values if COL_LISTE in df.columns else "",
        "nom_commune": "",
    })
    print(f"  Nuances 2020 : {len(result)} communes chargées")
    return result


def afficher_colonnes(fichier: str, delim: str = ";"):
    """Affiche les noms de colonnes exacts du fichier — utile pour débugger."""
    con = duckdb.connect()
    con.execute(f"CREATE VIEW _diag AS SELECT * FROM read_csv_auto('{fichier}', delim='{delim}', header=true, ignore_errors=true)")
    cols = con.execute("DESCRIBE _diag").fetchall()
    con.close()
    print(f"\nColonnes de {fichier} (delim={repr(delim)}) :")
    for c in cols:
        print(f"  repr={repr(c[0])}")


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
    ...
    def popup_commune(feature):
        ...
        return folium.Popup(html, max_width=320)

    # ✅ TOUT ce bloc doit être indenté
    for _, row in gdf.iterrows():
        if row.geometry is None:
            continue
        centroid = row.geometry.centroid
        couleur = row.get("couleur", "#bdc3c7")
        popup_html = f"""
        <b>{row.get('nom', row['code_insee'])}</b><br>
        2026 : {row.get('liste_2026', 'N/D')} ({row.get('nuance_2026', '')})<br>
        2020 : {row.get('liste_2020', 'N/D')} ({row.get('nuance_2020', '')})<br>
        <b>{row.get('changement', '')}</b>
        """
        folium.CircleMarker(
            location=[centroid.y, centroid.x],
            radius=4,
            fill=True,
            fill_color=couleur,
            color="black",
            weight=0.3,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=250),
        ).add_to(carte)

    # ✅ la légende aussi
    carte.get_root().html.add_child(folium.Element(legende))
    folium.LayerControl().add_to(carte)

    return carte

# def creer_carte(gdf_communes, maires_2026, maires_2020):
#     """Crée la carte Folium interactive."""

#     # Fusionner les données électorales sur le GeoDataFrame
#     gdf = gdf_communes.merge(
#         maires_2026[["code_insee", "nuance", "liste", "score_enr"]].rename(
#             columns={"nuance": "nuance_2026", "liste": "liste_2026", "score_enr": "enr_2026"}
#         ),
#         on="code_insee", how="left"
#     ).merge(
#         maires_2020[["code_insee", "nuance", "liste", "score_enr"]].rename(
#             columns={"nuance": "nuance_2020", "liste": "liste_2020", "score_enr": "enr_2020"}
#         ),
#         on="code_insee", how="left"
#     )

#     gdf["enr_2026"] = gdf["enr_2026"].fillna("inconnu")
#     gdf["enr_2020"] = gdf["enr_2020"].fillna("inconnu")
#     gdf["couleur"]  = gdf["enr_2026"].map(COULEUR_ENR)

#     gdf["changement"] = gdf.apply(
#         lambda r: comparer_nuances(r.get("nuance_2020", ""), r.get("nuance_2026", "")),
#         axis=1
#     )

#     # Carte centrée sur l'Occitanie
#     carte = folium.Map(
#         location=[43.6, 2.5],
#         zoom_start=7,
#         tiles="CartoDB positron"
#     )

#     # Calque 2026 - score ENR
#     def style_commune(feature):
#         code = feature["properties"].get("code_insee", "")
#         row = gdf[gdf["code_insee"] == code]
#         couleur = row["couleur"].values[0] if len(row) > 0 else "#bdc3c7"
#         return {
#             "fillColor": couleur,
#             "color": "#666",
#             "weight": 0.5,
#             "fillOpacity": 0.75,
#         }

#     def popup_commune(feature):
#         props = feature["properties"]
#         code  = props.get("code_insee", "")
#         nom   = props.get("nom", props.get("name", code))
#         row   = gdf[gdf["code_insee"] == code]
#         if len(row) == 0:
#             return folium.Popup(f"<b>{nom}</b><br>Pas de données", max_width=280)

#         r = row.iloc[0]
#         html = f"""
#         <div style="font-family: sans-serif; font-size: 13px; min-width: 220px">
#           <b style="font-size:15px">{nom}</b> ({code})<br>
#           <hr style="margin:4px 0">
#           <b>2026</b> — {r.get('liste_2026', 'N/D')}
#             <span style="color:{COULEUR_ENR.get(r.get('enr_2026','inconnu'), '#999')}">■</span>
#             <i>{r.get('nuance_2026', 'N/D')}</i><br>
#           <b>2020</b> — {r.get('liste_2020', 'N/D')}
#             <span style="color:{COULEUR_ENR.get(r.get('enr_2020','inconnu'), '#999')}">■</span>
#             <i>{r.get('nuance_2020', 'N/D')}</i><br>
#           <br>
#           <b>Évolution ENR :</b> {r.get('changement', '?')}<br>
#           <b>Score ENR 2026 :</b>
#             <span style="
#               background:{COULEUR_ENR.get(r.get('enr_2026','inconnu'), '#999')};
#               color:white; padding:1px 6px; border-radius:4px
#             ">{r.get('enr_2026', 'inconnu').replace('_', ' ')}</span>
#         </div>
#         """
#         return folium.Popup(html, max_width=320)

for _, row in gdf.iterrows():
    if row.geometry is None:
        continue

    centroid = row.geometry.centroid

    couleur = row.get("couleur", "#bdc3c7")

    popup_html = f"""
    <b>{row.get('nom', row['code_insee'])}</b><br>
    2026 : {row.get('liste_2026', 'N/D')} ({row.get('nuance_2026', '')})<br>
    2020 : {row.get('liste_2020', 'N/D')} ({row.get('nuance_2020', '')})<br>
    <b>{row.get('changement', '')}</b>
    """

    folium.CircleMarker(
        location=[centroid.y, centroid.x],
        radius=4,
        fill=True,
        fill_color=couleur,
        color="black",
        weight=0.3,
        fill_opacity=0.8,
        popup=folium.Popup(popup_html, max_width=250),
    ).add_to(carte)

    # # Ajouter les polygones
    # geojson_layer = folium.GeoJson(
    #     gdf.__geo_interface__,
    #     name="Communes Occitanie",
    #     style_function=style_commune,
    #     tooltip=folium.GeoJsonTooltip(
    #         fields=["nom"],
    #         aliases=["Commune :"],
    #         localize=True,
    #     ),
    # )
    # for feature in geojson_layer.data["features"]:
    #     code = feature["properties"].get("code", feature["properties"].get("code_insee", ""))
    #     feature["properties"]["code_insee"] = code
    #     feature["properties"]["nom"] = feature["properties"].get("nom", feature["properties"].get("name", ""))

    # geojson_layer.add_to(carte)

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
    #return carte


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
    print(maires_2026["code_insee"].head())
    #print(gdf["code_insee"].head())
    print(len(set(maires_2026["code_insee"]) & set(gdf["code_insee"])))
    maires_2026 = ajouter_score_enr(maires_2026)
    print(f"  → {len(maires_2026)} communes en Occitanie (2026)")

    print("Chargement des nuances 2020...")
    maires_2020 = charger_nuances_2020(NUANCES_2020)
    maires_2020 = ajouter_score_enr(maires_2020)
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