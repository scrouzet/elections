"""
Élus communautaires (EPCI) en Occitanie — Élections 2026
Comparaison nuance politique 2020 vs 2026, par communauté de communes.

Sources :
  - Ministère de l'Intérieur, data.gouv.fr :
      * Élus 2026 T1 + T2 (nuance, flag EPCI, commune)
      * Résultats 2020 T1 par commune (liste gagnante + nuance)
      * COG 2024 (correspondance commune → EPCI)

Lancer :
    pip install streamlit pandas folium streamlit-folium requests
    streamlit run app_epci_occitanie.py
"""

import io
import re

import folium
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium
from pathlib import Path
import zipfile


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEPTS_OCCITANIE = [
    "09", "11", "12", "30", "31", "32", "34", "46", "48", "65", "66", "81", "82",
]

# Nuances favorables aux EnR (gauche, écologie, centre progressiste)
NUANCES_FAVORABLE = {
    # Extrême gauche / gauche radicale
    "LEXG", "LFI", "LUG",
    # Parti socialiste et alliés
    "LPS", "LDVG", "LVG",
    # Écologie
    "LECO", "LVEC",
    # Centre gauche / centre
    "LMDM", "LREM", "LRN", "LDVC",  # LDVC = divers centre
    # Union de la gauche
    "LDVG",
}

# Nuances non favorables (droite, extrême droite)
NUANCES_NON_FAVORABLE = {
    "LR", "LLR", "LREP", "LUDI", "LDVD", "LDV", "LDVD", "LEXT",
    "RN", "LRN_RN", "LRASS",  # Rassemblement National
    "LREC",  # Reconquête
    "LDVD",  # Divers droite
}

# Classification simplifiée : favorable EnR ?
def est_favorable(nuance: str) -> bool | None:
    """Retourne True si favorable, False si non favorable, None si inconnu."""
    if pd.isna(nuance) or nuance == "":
        return None
    n = str(nuance).strip().upper()
    if n in NUANCES_FAVORABLE:
        return True
    if n in NUANCES_NON_FAVORABLE:
        return False
    # Heuristique sur le préfixe pour les nuances non listées
    if n.startswith(("LEXG", "LFI", "LPS", "LDVG", "LECO", "LVEC", "LUG")):
        return True
    if n.startswith(("LLR", "LR", "LDVD", "LRN", "LREC", "LEXT", "RN")):
        return False
    return None  # Divers, inclassable


LABEL_MOUVEMENT = {
    (True, True):   "✅ Maintien favorable EnR",
    (True, False):  "🔴 Bascule vers non favorable",
    (False, True):  "🌱 Bascule vers favorable EnR",
    (False, False): "⬜ Maintien non favorable",
    (None, True):   "🌱 Nouveau favorable EnR",
    (None, False):  "⬜ Nouveau non favorable",
    (True, None):   "❓ 2020 favorable / 2026 inconnu",
    (False, None):  "❓ 2020 non favorable / 2026 inconnu",
    (None, None):   "❓ Non classifiable",
}

COULEUR_MOUVEMENT = {
    "✅ Maintien favorable EnR":    "#2ecc71",
    "🔴 Bascule vers non favorable": "#e74c3c",
    "🌱 Bascule vers favorable EnR": "#27ae60",
    "⬜ Maintien non favorable":     "#bdc3c7",
    "🌱 Nouveau favorable EnR":      "#1abc9c",
    "⬜ Nouveau non favorable":       "#95a5a6",
    "❓ 2020 favorable / 2026 inconnu": "#f39c12",
    "❓ 2020 non favorable / 2026 inconnu": "#f39c12",
    "❓ Non classifiable":            "#ecf0f1",
}

# URLs des données
URL_ELUS_2026_T1 = (
    "https://static.data.gouv.fr/resources/elections-municipales-2026-resultats-du-premier-tour"
    "/20260320-164100/municipales-2026-candidats-elus-france-entiere-tour-1-2026-03-20.csv"
)
URL_ELUS_2026_T2 = (
    "https://static.data.gouv.fr/resources/elections-municipales-2026-resultats-du-scond-tour"
    "/20260323-180122/municipales-2026-candidats-elus-france-entiere-tour-2-2026-03-23.csv"
)
URL_RESULTATS_2020_GRAND = (
    "https://static.data.gouv.fr/resources/elections-municipales-2020-resultats"
    "/20200525-133704/2020-05-18-resultats-communes-de-1000-et-plus.txt"
)
URL_RESULTATS_2020_PETIT = (
    "https://static.data.gouv.fr/resources/elections-municipales-2020-resultats"
    "/20200525-133805/2020-05-18-resultats-communes-de-moins-de-1000.txt"
)
# Table de correspondance commune → EPCI (COG 2024, INSEE)
URL_COG_EPCI = (
    "./data/EPCI_au_01-01-2026.zip"
)

# ---------------------------------------------------------------------------
# Chargement des données (mis en cache)
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Chargement des élus 2026…")
def charger_elus_2026() -> pd.DataFrame:
    dfs = []
    for url in [URL_ELUS_2026_T1, URL_ELUS_2026_T2]:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        df = pd.read_csv(io.BytesIO(r.content), sep=";", engine="python", dtype={"CODDPT": str, "CODCOM": str},
            on_bad_lines="skip")
        #df = pd.read_csv(io.BytesIO(r.content), dtype={"CODDPT": str, "CODCOM": str})
        dfs.append(df)
    df = pd.concat(dfs, ignore_index=True)

    # Garder uniquement Occitanie + élus EPCI
    df = df[df["CODDPT"].isin(DEPTS_OCCITANIE)].copy()
    df = df[df["IND_ELU_EPCI"] == True].copy()

    # Normaliser le code commune sur 5 caractères
    df["CODCOM"] = df["CODCOM"].str.zfill(5)
    return df


@st.cache_data(show_spinner="Parsing des résultats 2020…")
def charger_nuances_2020() -> pd.DataFrame:
    """
    Parse les fichiers .txt du Ministère (format semi-structuré) pour extraire
    la nuance de la liste gagnante par commune.

    Format des fichiers (extrait) :
        Dep   Cdc   Com   Lib   Siège  Tour  Nom_liste  Nuance  ...
    Les lignes de résultats par liste commencent après les en-têtes.
    On garde la liste avec le plus de sièges = liste gagnante.
    """
    records = []
    for url in [URL_RESULTATS_2020_GRAND, URL_RESULTATS_2020_PETIT]:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        # Le fichier est encodé en latin-1
        text = r.content.decode("latin-1")
        lines = text.splitlines()

        # Trouver la ligne d'en-tête (contient "Code" et "Nuance")
        header_idx = None
        for i, line in enumerate(lines):
            if "Nuance" in line and "Sièges" in line:
                header_idx = i
                break

        if header_idx is None:
            # Essai avec parsing tabulaire brut (séparateur tabulation ou point-virgule)
            df = pd.read_csv(
                io.BytesIO(r.content),
                sep="\t",
                encoding="latin-1",
                dtype=str,
                on_bad_lines="skip",
            )
        else:
            df = pd.read_csv(
                io.StringIO("\n".join(lines[header_idx:])),
                sep="\t",
                dtype=str,
                on_bad_lines="skip",
            )

        records.append(df)

    raw = pd.concat(records, ignore_index=True)
    raw.columns = [c.strip() for c in raw.columns]

    # Identifier les colonnes clés (les noms varient légèrement entre fichiers)
    col_dept   = next((c for c in raw.columns if re.search(r"d.p", c, re.I)), None)
    col_com    = next((c for c in raw.columns if re.search(r"commune|com$", c, re.I)), None)
    col_nuance = next((c for c in raw.columns if "nuance" in c.lower()), None)
    col_sieges = next((c for c in raw.columns if re.search(r"si.ge", c, re.I)), None)

    if not all([col_dept, col_com, col_nuance]):
        st.warning(
            f"Structure inattendue des fichiers 2020. Colonnes trouvées : {list(raw.columns)}"
        )
        return pd.DataFrame(columns=["CODCOM", "nuance_2020"])

    raw = raw[[col_dept, col_com, col_nuance, col_sieges]].copy()
    raw.columns = ["dept", "com", "nuance_2020", "sieges"]
    raw = raw.dropna(subset=["dept", "com", "nuance_2020"])
    raw["dept"] = raw["dept"].str.strip().str.zfill(2)
    raw["com"]  = raw["com"].str.strip().str.zfill(3)
    raw["CODCOM"] = raw["dept"] + raw["com"]
    raw["sieges"] = pd.to_numeric(raw["sieges"], errors="coerce").fillna(0)

    # Garder la nuance de la liste avec le plus de sièges par commune
    nuances = (
        raw.sort_values("sieges", ascending=False)
        .groupby("CODCOM")["nuance_2020"]
        .first()
        .reset_index()
    )
    return nuances



@st.cache_data(show_spinner="Chargement de la table commune → EPCI…")
def charger_correspondance_epci():
    xlsx_path = Path("data/epci_au_01-01-2026.xlsx")

    if not xlsx_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {xlsx_path}")

    df = pd.read_excel(
        xlsx_path,
        sheet_name=0,
        skiprows=5,      # on saute les métadonnées + en-tête lisible
        dtype=str
    )
    
    df["EPCI"] = df["EPCI"].str.strip()
    df["NB_COM"] = df["NB_COM"].astype("Int64")

    return df


@st.cache_data(show_spinner="Chargement des coordonnées des communes…")
def charger_centroides() -> pd.DataFrame:
    """Coordonnées des centroïdes des communes françaises (source : geo.api.gouv.fr)."""
    url = "https://geo.api.gouv.fr/communes?fields=code,nom,centre&format=json&geometry=centre"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    data = r.json()
    rows = []
    for item in data:
        if "centre" in item:
            lon, lat = item["centre"]["coordinates"]
            rows.append({"CODCOM": item["code"].zfill(5), "nom_commune": item["nom"], "lat": lat, "lon": lon})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Assemblage du tableau final
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Assemblage des données…")
def construire_dataset() -> pd.DataFrame:
    elus26   = charger_elus_2026()
    nuances20 = charger_nuances_2020()
    epci_ref  = charger_correspondance_epci()
    centroides = charger_centroides()

    # Nuance 2026 : on prend la nuance majoritaire parmi les élus EPCI de la commune
    nuances26 = (
        elus26.groupby("CODCOM")["CODE_NUANCE_DE_LISTE"]
        .agg(lambda x: x.value_counts().idxmax())
        .reset_index()
        .rename(columns={"CODE_NUANCE_DE_LISTE": "nuance_2026"})
    )
    nuances26["CODCOM"] = nuances26["CODCOM"].str.zfill(5)

    # Fusion
    df = nuances26.merge(nuances20, on="CODCOM", how="left")
    df = df.merge(epci_ref[["CODCOM", "EPCI_code", "EPCI_nom"]], on="CODCOM", how="left")
    df = df.merge(centroides, on="CODCOM", how="left")

    # Nom de commune depuis les élus 2026
    noms = (
        elus26[["CODCOM", "CODDPT"]]
        .drop_duplicates("CODCOM")
        .assign(CODCOM=lambda d: d["CODCOM"].str.zfill(5))
    )
    df = df.merge(noms, on="CODCOM", how="left")

    # Classification
    df["favorable_2020"] = df["nuance_2020"].apply(est_favorable)
    df["favorable_2026"] = df["nuance_2026"].apply(est_favorable)
    df["mouvement"] = df.apply(
        lambda r: LABEL_MOUVEMENT.get((r.favorable_2020, r.favorable_2026), "❓ Non classifiable"),
        axis=1,
    )
    df["couleur"] = df["mouvement"].map(COULEUR_MOUVEMENT)

    # Filtrer sur Occitanie (CODDPT déjà filtré dans charger_elus_2026)
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Interface Streamlit
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="EPCI Occitanie – Élus EnR 2026",
    page_icon="🌱",
    layout="wide",
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;700;800&family=Inter:wght@400;500&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    h1, h2, h3 { font-family: 'Syne', sans-serif; font-weight: 800; }
    .stMetric label { font-family: 'Syne', sans-serif; }
</style>
""", unsafe_allow_html=True)

st.title("🌱 Élus EPCI favorables aux EnR — Occitanie 2026")
st.markdown(
    "Comparaison des nuances politiques des élus communautaires entre 2020 et 2026. "
    "**Favorable aux EnR** = gauche, écologie, centre progressiste. "
    "**Non favorable** = droite, extrême droite."
)

with st.spinner("Chargement des données (peut prendre 1-2 minutes à la première ouverture)…"):
    df = construire_dataset()

# ---------------------------------------------------------------------------
# Filtres
# ---------------------------------------------------------------------------

col_f1, col_f2 = st.columns(2)

with col_f1:
    mouvements_dispos = sorted(df["mouvement"].unique())
    mouvements_sel = st.multiselect(
        "Filtrer par type de mouvement",
        options=mouvements_dispos,
        default=["🌱 Bascule vers favorable EnR", "✅ Maintien favorable EnR"],
    )

with col_f2:
    depts_dispos = sorted(df["CODDPT"].dropna().unique())
    depts_sel = st.multiselect(
        "Filtrer par département",
        options=depts_dispos,
        default=depts_dispos,
    )

df_filtré = df[
    df["mouvement"].isin(mouvements_sel) & df["CODDPT"].isin(depts_sel)
].copy()

# ---------------------------------------------------------------------------
# Métriques
# ---------------------------------------------------------------------------

st.markdown("---")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Communes EPCI analysées", len(df))
m2.metric("Communes filtrées", len(df_filtré))
m3.metric(
    "Bascules vers favorable EnR",
    len(df[df["mouvement"] == "🌱 Bascule vers favorable EnR"]),
)
m4.metric(
    "Maintiens favorables EnR",
    len(df[df["mouvement"] == "✅ Maintien favorable EnR"]),
)
st.markdown("---")

# ---------------------------------------------------------------------------
# Carte
# ---------------------------------------------------------------------------

st.subheader("🗺️ Carte des communes EPCI")

carte = folium.Map(location=[43.8, 2.5], zoom_start=8, tiles="CartoDB positron")

for _, row in df_filtré.iterrows():
    if pd.isna(row.get("lat")) or pd.isna(row.get("lon")):
        continue
    popup_html = f"""
    <b>{row.get('nom_commune', row['CODCOM'])}</b><br>
    Dept : {row.get('CODDPT', '—')}<br>
    EPCI : {row.get('EPCI_nom', '—')}<br>
    Nuance 2020 : {row.get('nuance_2020', '—')}<br>
    Nuance 2026 : {row.get('nuance_2026', '—')}<br>
    <b>{row['mouvement']}</b>
    """
    folium.CircleMarker(
        location=[row["lat"], row["lon"]],
        radius=7,
        color=row["couleur"],
        fill=True,
        fill_color=row["couleur"],
        fill_opacity=0.85,
        popup=folium.Popup(popup_html, max_width=280),
        tooltip=row.get("nom_commune", row["CODCOM"]),
    ).add_to(carte)

# Légende
legend_html = """
<div style="position:fixed; bottom:30px; right:30px; z-index:1000;
     background:white; padding:12px 16px; border-radius:10px;
     box-shadow:0 2px 8px rgba(0,0,0,0.15); font-size:13px; line-height:1.8">
"""
for label, couleur in COULEUR_MOUVEMENT.items():
    legend_html += f'<span style="color:{couleur}; font-size:16px;">●</span> {label}<br>'
legend_html += "</div>"
carte.get_root().html.add_child(folium.Element(legend_html))

st_folium(carte, use_container_width=True, height=550)

# ---------------------------------------------------------------------------
# Tableau
# ---------------------------------------------------------------------------

st.subheader("📋 Tableau détaillé")

cols_affichage = {
    "CODCOM":        "Code commune",
    "nom_commune":   "Commune",
    "CODDPT":        "Dept",
    "EPCI_nom":      "Communauté de communes (EPCI)",
    "nuance_2020":   "Nuance 2020",
    "nuance_2026":   "Nuance 2026",
    "mouvement":     "Mouvement",
}

df_table = (
    df_filtré[[c for c in cols_affichage if c in df_filtré.columns]]
    .rename(columns=cols_affichage)
    .sort_values(["Mouvement", "Dept", "Commune"])
    .reset_index(drop=True)
)

# Colorisation du mouvement dans le tableau
def coloriser(val):
    couleur = COULEUR_MOUVEMENT.get(val, "#fff")
    return f"background-color: {couleur}22; font-weight: 600;"

st.dataframe(
    df_table.style.applymap(coloriser, subset=["Mouvement"]),
    use_container_width=True,
    height=450,
)

# Export CSV
csv = df_table.to_csv(index=False).encode("utf-8")
st.download_button(
    label="⬇️ Télécharger en CSV",
    data=csv,
    file_name="elus_epci_occitanie_2026.csv",
    mime="text/csv",
)

# ---------------------------------------------------------------------------
# Note méthodologique
# ---------------------------------------------------------------------------

with st.expander("ℹ️ Méthodologie"):
    st.markdown("""
    **Sources**
    - Élus 2026 : Ministère de l'Intérieur via data.gouv.fr (T1 + T2, champ `IND_ELU_EPCI`)
    - Résultats 2020 : Ministère de l'Intérieur via data.gouv.fr (nuance de la liste gagnante par commune)
    - Correspondance commune → EPCI : COG INSEE 2024
    - Coordonnées : geo.api.gouv.fr

    **Limites**
    - La nuance 2020 est celle de la **liste gagnante** au niveau municipal, pas de l'élu communautaire précis (non disponible dans les données publiques).
    - La nuance 2026 est la nuance **majoritaire** parmi les élus EPCI de la commune.
    - La classification "favorable/non favorable aux EnR" est une **simplification politique** basée sur les grandes familles de nuances officielles.

    **Classification favorable aux EnR**
    - ✅ Favorable : LFI, LUG, LPS, LDVG, LECO, LVEC, LMDM, LREM, LDVC (gauche, écologie, centre)
    - ❌ Non favorable : LLR, LDVD, RN, LREC (droite, extrême droite)
    """)