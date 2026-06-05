# Explication des Listes et Surmobilisation

## Listes impliquées (par tour)

### Tour 1 (T1)
| Numéro | Candidat | Orientation |
|--------|----------|-------------|
| 01 | **Briançon** | Gauche |
| 02 | (candidat T1 non identifié) | Gauche |
| 03 | (candidat T1 non identifié) | Gauche |
| 04 | (candidat T1 non identifié) | Gauche |
| 05 | **Moudenc** | Droite |
| 06 | **Leonardelli** | Droite |
| 07 | **Cottrel** | Droite |
| 09 | **Piquemal** | Gauche |
| 10 | (candidat T1 non identifié) | Gauche |

### Tour 2 (T2)
| Numéro | Candidat | Orientation |
|--------|----------|-------------|
| 01 | **Moudenc** | Droite |
| 02 | **Piquemal** | Gauche |

---

## Blocs électoraux au T1

### Bloc Droite T1
**Composition :** Liste 05 (Moudenc) + Liste 06 (Leonardelli) + Liste 07 (Cottrel)

```
Bloc Droite T1 = Moudenc T1 + Leonardelli T1 + Cottrel T1
```

### Bloc Gauche T1
**Composition :** Liste 09 (Piquemal) + Liste 01 (Briançon) + Listes 02, 03, 04, 10 (autres gauche)

```
Bloc Gauche T1 = Piquemal T1 + Briançon T1 + Autres gauche T1 (02+03+04+10)
```

---

## Calculs de Surmobilisation

### Surmobilisation Droite
**Définition :** Voix supplémentaires gagnées par Moudenc au T2 comparé au bloc droite du T1

```
Surmobilisation Droite = Moudenc T2 (liste 01_t2) - Bloc Droite T1
```

**Interprétation :** Nombre de voix que Moudenc a obtenu en plus au T2 par rapport au total des voix droite au T1. 
- Positif = renforcement droite
- Négatif = affaiblissement droite

### Surmobilisation Gauche
**Définition :** Voix supplémentaires gagnées par Piquemal au T2 comparé au bloc gauche du T1

```
Surmobilisation Gauche = Piquemal T2 (liste 02_t2) - Bloc Gauche T1
```

**Interprétation :** Nombre de voix que Piquemal a obtenu en plus au T2 par rapport au total des voix gauche au T1.
- Positif = renforcement gauche
- Négatif = affaiblissement gauche

---

## Nouvelle couche : Briançon T1 - Piquemal T2

**Définition :** Différence des voix entre Piquemal au T2 et Briançon au T1

```
Briançon T1 - Piquemal T2 = Piquemal T2 (liste 02_t2) - Briançon T1 (liste 01_t1)
```

**Interprétation :** Mesure du gain/perte de voix pour la gauche entre les deux candidats majeurs du scrutin.
- Positif = Piquemal a fait mieux que Briançon au T1
- Négatif = Briançon avait plus de voix que Piquemal ne l'a fait
- Permet de visualiser la mobilisation interne à la gauche

---

## Résumé des données pour chaque couche

### Dans le code (colonnes stats)
- `sur_droite_abs`, `sur_droite_pct_exp`, `sur_droite_pct_ins`
- `sur_gauche_abs`, `sur_gauche_pct_exp`, `sur_gauche_pct_ins`
- `piq_t2_moins_bri_t1_abs`, `piq_t2_moins_bri_t1_pct_exp`, `piq_t2_moins_bri_t1_pct_ins`

### Modes de visualisation
- **abs** = voix absolues (nombres entiers)
- **pct_exp** = pourcentage des exprimés
- **pct_ins** = pourcentage des inscrits
