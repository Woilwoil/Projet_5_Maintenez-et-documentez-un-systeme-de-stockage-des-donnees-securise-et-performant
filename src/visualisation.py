import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # enregistre des images, n'ouvre aucune fenêtre

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter
from pymongo import MongoClient

# --------------------------------------------------------------------- Configuration
BASE_DIR = Path(__file__).resolve().parent.parent
FIG_DIR = BASE_DIR / "docs" / "figures"
RAW_CSV = BASE_DIR / "data" / "healthcare_dataset.csv"

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "healthcare")
COLLECTION = os.getenv("MONGO_COLLECTION", "patients")

# Palette alignée sur la présentation
FOND, TEXTE, MUTED, GRILLE = "#1B212C", "#FFFFFF", "#B4BCC9", "#2F3748"
VERT, BLEU, JAUNE = "#82C7A5", "#0145AC", "#EECE1A"
SOURCE = "Source : jeu de données Kaggle (fictif), migré dans MongoDB"


def fmt(n):
    """Nombre avec espace insécable comme séparateur de milliers."""
    return f"{int(round(n)):,}".replace(",", "\u00a0")


def appliquer_theme():
    sns.set_theme(style="darkgrid", rc={
        "figure.facecolor": FOND, "axes.facecolor": FOND,
        "axes.edgecolor": GRILLE, "grid.color": GRILLE,
        "axes.labelcolor": TEXTE, "text.color": TEXTE,
        "xtick.color": TEXTE, "ytick.color": TEXTE,
        "axes.titlesize": 14, "axes.titleweight": "bold",
        "axes.labelsize": 11,
    })


def sauver(fig, nom):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.text(0.01, 0.01, SOURCE, color=MUTED, fontsize=8, ha="left", va="bottom")
    chemin = FIG_DIR / nom
    fig.savefig(chemin, dpi=200, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    print(f"  enregistré : {chemin.relative_to(BASE_DIR)}")


def connecter():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except Exception as exc:
        raise SystemExit(
            f"Connexion à MongoDB impossible ({type(exc).__name__}). "
            "Vérifiez que MongoDB tourne et la variable MONGO_URI."
        ) from exc
    return client[DB_NAME][COLLECTION]


# ================================================================ 1. Distribution de billing_amount
PAS = 2500
BORNES = list(range(-2500, 55001, PAS))


def donnees_facturation(coll):
    res = coll.aggregate([{"$bucket": {
        "groupBy": "$billing_amount", "boundaries": BORNES,
        "default": "hors_plage", "output": {"n": {"$sum": 1}},
    }}])
    comptes = {r["_id"]: r["n"] for r in res}
    hors = comptes.pop("hors_plage", 0)
    if hors:
        print(f"  attention : {hors} montants hors de la plage {BORNES[0]} à {BORNES[-1]}")
    df = pd.DataFrame({"debut": BORNES[:-1], "n": [comptes.get(b, 0) for b in BORNES[:-1]]})
    negatifs = coll.count_documents({"billing_amount": {"$lt": 0}})
    return df, negatifs


def graph_facturation(df, negatifs):
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.histplot(x=df["debut"] + PAS / 2, weights=df["n"], bins=BORNES, color=VERT,
                 edgecolor=FOND, linewidth=0.8, alpha=1, ax=ax)
    for p in ax.patches:
        if p.get_x() < 0:
            p.set_facecolor(JAUNE)
    haut = df["n"].max()
    ax.set_ylim(top=haut * 1.4)
    n_neg_bin = int(df.loc[df["debut"] == -PAS, "n"].iloc[0])
    ax.annotate(f"{fmt(negatifs)} montants négatifs\n(conservés et signalés)",
                xy=(-PAS / 2, n_neg_bin), xytext=(-PAS, haut * 1.12), color=JAUNE, fontsize=10, ha="left",
                arrowprops={"arrowstyle": "->", "color": JAUNE, "relpos": (0.05, 0.0)})
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.set_title("Distribution des montants de facturation")
    ax.set_xlabel("Montant facturé")
    ax.set_ylabel("Nombre d’admissions")
    sns.despine(ax=ax)
    return fig


# ================================================================ 2. Qualité avant / après correction
def donnees_qualite(coll):
    if not RAW_CSV.exists():
        raise FileNotFoundError(f"CSV brut introuvable : {RAW_CSV}")
    lignes_brutes = len(pd.read_csv(RAW_CSV, usecols=["Name"]))
    return lignes_brutes, coll.count_documents({})


def graph_qualite(lignes_brutes, docs_mongo):
    doublons = lignes_brutes - docs_mongo
    fig, ax = plt.subplots(figsize=(9, 5))
    etiquettes = ["CSV brut", "Collection MongoDB"]
    ax.bar(etiquettes, [docs_mongo, docs_mongo], color=VERT, width=0.5, label="Lignes conservées")
    ax.bar(etiquettes, [doublons, 0], bottom=[docs_mongo, docs_mongo], color=JAUNE, width=0.5,
           label="Doublons supprimés")
    ax.text(0, lignes_brutes * 1.01, fmt(lignes_brutes), ha="center", va="bottom", fontsize=12, fontweight="bold")
    ax.text(1, docs_mongo * 1.01, fmt(docs_mongo), ha="center", va="bottom", fontsize=12, fontweight="bold")
    ax.set_ylim(0, lignes_brutes * 1.25)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.set_title("La correction retire les doublons, rien d’autre")
    ax.set_ylabel("Nombre de lignes")
    ax.legend(frameon=False, labelcolor=TEXTE, loc="upper center", ncol=2)
    sns.despine(ax=ax)
    return fig


# ================================================================ 3. Admissions par pathologie
def donnees_pathologies(coll):
    res = coll.aggregate([
        {"$group": {"_id": "$medical_condition", "admissions": {"$sum": 1}}},
        {"$sort": {"admissions": -1}},
    ])
    return pd.DataFrame(res).rename(columns={"_id": "pathologie"})


def graph_pathologies(df):
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.barplot(data=df, x="admissions", y="pathologie", color=VERT, saturation=1,
                edgecolor=FOND, linewidth=0.8, ax=ax)
    ax.bar_label(ax.containers[0], labels=[fmt(v) for v in df["admissions"]], padding=4, color=TEXTE, fontsize=10)
    ax.set_xlim(right=df["admissions"].max() * 1.12)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.set_title("Admissions par pathologie (agrégation $group)")
    ax.set_xlabel("Nombre d’admissions")
    ax.set_ylabel("")
    sns.despine(ax=ax)
    return fig


# ================================================================ 4. Admissions par mois
def donnees_mois(coll):
    res = coll.aggregate([
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$date_of_admission"}},
                    "admissions": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ])
    df = pd.DataFrame(res)
    df["mois"] = pd.to_datetime(df["_id"] + "-01")
    return df[["mois", "admissions"]]


def graph_mois(df):
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.lineplot(data=df, x="mois", y="admissions", color=VERT, linewidth=2.2, marker="o", markersize=4, ax=ax)
    ax.set_ylim(0, df["admissions"].max() * 1.15)
    ax.set_title("Admissions par mois (type date exploité par $dateToString)")
    ax.set_xlabel("")
    ax.set_ylabel("Nombre d’admissions")
    ax.text(1, -0.14, "Le premier et le dernier mois peuvent être incomplets.", transform=ax.transAxes,
            ha="right", color=MUTED, fontsize=8)
    sns.despine(ax=ax)
    return fig


# ================================================================ Programme principal
def main():
    appliquer_theme()
    coll = connecter()
    total = coll.count_documents({})
    if total == 0:
        raise SystemExit("La collection est vide : lancez d’abord la migration.")
    print(f"Connecté : {DB_NAME}.{COLLECTION}, {fmt(total)} documents")

    taches = [
        ("01_distribution_facturation.png", lambda: graph_facturation(*donnees_facturation(coll))),
        ("02_qualite_avant_apres.png", lambda: graph_qualite(*donnees_qualite(coll))),
        ("03_admissions_par_pathologie.png", lambda: graph_pathologies(donnees_pathologies(coll))),
        ("04_admissions_par_mois.png", lambda: graph_mois(donnees_mois(coll))),
    ]
    reussis = 0
    for nom, tache in taches:
        print(f"Graphique {nom}")
        try:
            sauver(tache(), nom)
            reussis += 1
        except Exception as exc:  # un graphique en échec ne bloque pas les autres
            print(f"  ÉCHEC : {type(exc).__name__} : {exc}")
    print(f"Terminé : {reussis}/{len(taches)} graphiques dans {FIG_DIR.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()