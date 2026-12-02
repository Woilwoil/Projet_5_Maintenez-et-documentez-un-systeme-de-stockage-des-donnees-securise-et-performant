import pandas as pd

df = pd.read_csv("data/healthcare_dataset.csv")

print("Dimensions :", df.shape)
print("\nColonnes et types :\n", df.dtypes)
print("\nValeurs manquantes :\n", df.isna().sum())
print("\nDoublons exacts :", df.duplicated().sum())
print("\nStatistiques numériques :\n", df.describe())
print("\nValeurs distinctes par colonne :\n", df.nunique())

# Cohérence des noms (casse, espaces)
print("\nNoms avec espaces en trop :", (df["Name"] != df["Name"].str.strip()).sum())
print("Noms en casse irrégulière :", (df["Name"] != df["Name"].str.title()).sum())

# Valeurs aberrantes éventuelles
print("Montants négatifs :", (df["Billing Amount"] < 0).sum())
print("Sortie avant entrée :",
      (pd.to_datetime(df["Discharge Date"]) < pd.to_datetime(df["Date of Admission"])).sum())