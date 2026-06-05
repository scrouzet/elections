import pandas as pd
import numpy as np
import folium
from scipy.optimize import minimize
from branca.colormap import LinearColormap

# 1. Chargement et Préparation des données
df1 = pd.read_csv("resultats-elections-municipales-2026-1er-tour.csv", sep=";")
df2 = pd.read_csv("resultats-elections-municipales-2026-2nd-tour.csv", sep=";")

# Normalisation des numéros de bureau pour le merge (ex: "0005")
df1['bv'] = df1['n° de bureau de vote'].astype(str).str.zfill(4)
df2['bv'] = df2['n° de bureau de vote'].astype(str).str.zfill(4)

# Groupement des blocs au 1er tour pour l'analyse de transfert
# On inclut l'abstention comme une catégorie de "vote"
df_t1 = pd.DataFrame({
    'bv': df1['bv'],
    'Moudenc_T1': df1['Nombre de voix de la liste 05'],
    'Piquemal_T1': df1['Nombre de voix de la liste 09'],
    'Briancon_T1': df1['Nombre de voix de la liste 01'], # Gauche
    'Autres_T1': df1['Nombre d\'exprimés'] - df1[['Nombre de voix de la liste 05', 'Nombre de voix de la liste 09', 'Nombre de voix de la liste 01']].sum(axis=1),
    'Abst_T1': df1['Nombre d\'abstentions']
})

df_t2 = pd.DataFrame({
    'bv': df2['bv'],
    'Moudenc_T2': df2['Nombre de voix de la liste 01'],
    'Piquemal_T2': df2['Nombre de voix de la liste 02'],
    'Abst_T2': df2['Nombre d\'abstentions']
})


# --- RE-PRÉPARATION STRICTE ---
# On s'assure que les colonnes sont bien isolées et alignées par bureau
merged = pd.merge(df_t1, df_t2, on='bv').dropna()

# Matrice X (T1) : On ajoute une petite constante pour éviter les divisions par zéro
X = merged[['Moudenc_T1', 'Piquemal_T1', 'Briancon_T1', 'Autres_T1', 'Abst_T1']].values
# Matrice y (T2)
y = merged[['Moudenc_T2', 'Piquemal_T2', 'Abst_T2']].values

# --- OPTIMISATION AMÉLIORÉE ---
def objective(P_flat, X, y):
    P = P_flat.reshape((X.shape[1], y.shape[1]))
    y_pred = X @ P
    # Erreur quadratique + une pénalité de parcimonie (L2) pour éviter le 33% plat
    return np.sum((y - y_pred)**2) + 0.01 * np.sum(P**2)

n_in, n_out = X.shape[1], y.shape[1]

# Initialisation sur les totaux réels plutôt que sur 1/n
# (Donne une "piste" à l'algo : si Moudenc fait 40% au total, on commence là)
P_init = np.zeros((n_in, n_out))
total_t2 = y.sum(axis=0)
P_init[:] = total_t2 / total_t2.sum()

cons = [{'type': 'eq', 'fun': lambda p: p.reshape((n_in, n_out))[i, :].sum() - 1} for i in range(n_in)]
bounds = [(0, 1) for _ in range(n_in * n_out)]

res = minimize(objective, P_init.flatten(), args=(X, y), method='SLSQP', constraints=cons, bounds=bounds)
matrix = res.x.reshape((n_in, n_out))


# Calcul des prédictions et des surprises (résidus)
predictions = X @ matrix
# Surprise = (Réel - Prédit) / Total Inscrits (pour normaliser l'impact géographique)
inscrits = df1.set_index('bv')['Nombre d\'inscrits'].reindex(merged['bv']).values
merged['Surprise_Moudenc'] = (y[:, 0] - predictions[:, 0]) / inscrits * 100
merged['Surprise_Piquemal'] = (y[:, 1] - predictions[:, 1]) / inscrits * 100

# Ajout des % d'abstention pour la cartographie
merged['Abst_T1_pct'] = (merged['Abst_T1'] / inscrits) * 100
merged['Abst_T2_pct'] = (merged['Abst_T2'] / inscrits) * 100

# 3. Cartographie avec Folium
m = folium.Map(location=[43.6045, 1.444], zoom_start=12, tiles="cartodbpositron")

# Configuration des calques
MAP_LAYERS = {
    "Surprise Moudenc (pts d'inscrits)": {"col": "Surprise_Moudenc", "colors": ["#d73027", "#f7f7f7", "#4575b4"], "range": [-5, 5]},
    "Surprise Piquemal (pts d'inscrits)": {"col": "Surprise_Piquemal", "colors": ["#d73027", "#f7f7f7", "#1a9850"], "range": [-5, 5]},
    "Abstention T1 (%)": {"col": "Abst_T1_pct", "colors": ["#f7fbff", "#6baed6", "#08306b"], "range": [20, 60]},
    "Abstention T2 (%)": {"col": "Abst_T2_pct", "colors": ["#f7fbff", "#6baed6", "#08306b"], "range": [20, 60]}
}

geojson_data = "elections-2024-bureaux-de-vote.geojson"

for name, config in MAP_LAYERS.items():
    colormap = LinearColormap(colors=config["colors"], vmin=config["range"][0], vmax=config["range"][1])
    
    layer = folium.Choropleth(
        geo_data=geojson_data,
        data=merged,
        columns=['bv', config['col']],
        key_on='feature.properties.uniq_bdv',
        fill_color='RdYlGn' if "Surprise" in name else 'Blues', # Folium utilise des palettes nommées
        fill_opacity=0.7,
        line_opacity=0.2,
        legend_name=name,
        name=name,
        show=False
    ).add_to(m)

folium.LayerControl().add_to(m)
m.save("carte_analyse_reports_toulouse.html")

print("### Matrice de transfert (en %) ###")
print(pd.DataFrame(matrix * 100, 
                   index=['Moudenc_T1', 'Piquemal_T1', 'Briancon_T1', 'Autres_T1', 'Abst_T1'],
                   columns=['Vers Moudenc', 'Vers Piquemal', 'Vers Abstention']).round(1))