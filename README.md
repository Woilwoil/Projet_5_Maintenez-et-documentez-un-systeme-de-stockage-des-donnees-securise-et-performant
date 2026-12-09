# Migration de données médicales vers MongoDB (Python + Docker)

Projet 5 de la formation Data Engineer (OpenClassrooms), réalisé pour la mission **DataSoluTech** : migrer un jeu de données médicales de patients depuis un fichier CSV vers une base **MongoDB**, puis conteneuriser la migration avec **Docker** pour qu’elle soit portable et reproductible.

## Sommaire

1. [Contexte et objectifs](#1-contexte-et-objectifs)
2. [Architecture du projet](#2-architecture-du-projet)
3. [Prérequis](#3-prérequis)
4. [Données et audit qualité](#4-données-et-audit-qualité)
5. [Partie 1 : migration en local avec Python](#5-partie-1--migration-en-local-avec-python)
6. [Schéma de la base de données](#6-schéma-de-la-base-de-données)
7. [Partie 2 : conteneurisation avec Docker](#7-partie-2--conteneurisation-avec-docker)
8. [Authentification et rôles utilisateurs](#8-authentification-et-rôles-utilisateurs)
9. [Choix techniques et justifications](#9-choix-techniques-et-justifications)
10. [Notions clés](#10-notions-clés)
11. [Recherches sur le déploiement AWS](#11-recherches-sur-le-déploiement-aws)
12. [Difficultés rencontrées et solutions](#12-difficultés-rencontrées-et-solutions)

## 1. Contexte et objectifs

Le client rencontre des problèmes de **scalabilité** avec ses traitements quotidiens. DataSoluTech lui propose une solution Big Data **scalable horizontalement** : MongoDB, une base NoSQL orientée documents.

Ce dépôt couvre :

- l’audit et la correction du CSV source ;
- la migration des données vers MongoDB par un script Python ;
- l’export des données et la vérification de l’aller-retour ;
- la conteneurisation (MongoDB + script de migration) avec Docker Compose ;
- un système d’authentification avec des rôles à moindre privilège ;
- une recherche documentée sur le déploiement sur AWS.

**Jeu de données** : [Healthcare Dataset (Kaggle)](https://www.kaggle.com/datasets/prasad22/healthcare-dataset), un jeu public et fictif de 55 500 lignes et 15 colonnes.

## 2. Architecture du projet

```
Migration_python_vers_mongo/
├── data/
│   ├── healthcare_dataset.csv          # CSV brut (source)
│   ├── healthcare_dataset_clean.csv    # CSV corrigé (généré par correction.py)
│   ├── negative_billing_report.csv     # montants négatifs signalés (généré)
│   └── export/
│       ├── patients_export.csv         # export depuis MongoDB (utilisé par Docker)
│       └── patients_export.json
├── src/
│   ├── explore.py                      # audit du CSV brut
│   ├── correction.py                   # nettoyage, typage, déduplication
│   ├── migration.py                    # import CSV corrigé -> MongoDB local
│   ├── export.py                       # export MongoDB -> CSV et JSON
│   └── verify_roundtrip.py             # contrôle CSV corrigé = export
├── docker/
│   ├── docker-compose.yml              # orchestration des 3 services
│   ├── Dockerfile                      # image du script de migration
│   ├── migrate_docker.py               # migration configurée par variables d’environnement
│   ├── requirements.txt                # dépendances minimales de l’image
│   ├── mongo-init/init-users.js        # création des utilisateurs et rôles
│   ├── .env.example                    # modèle de configuration (sans secrets)
│   └── .dockerignore
├── requirements.txt                    # dépendances de l’environnement local
├── .gitignore
└── README.md
```

Flux de données en local :

```mermaid
flowchart LR
    A["CSV brut<br>healthcare_dataset.csv"] --> B["correction.py"]
    B --> C["CSV corrigé"]
    C --> D["migration.py"]
    D --> E[("MongoDB local<br>port 27017")]
    E --> F["export.py"]
    F --> G["patients_export.csv<br>et .json"]
```

## 3. Prérequis

- Python 3.12 (ou version compatible avec les dépendances)
- [MongoDB Community Server](https://www.mongodb.com/try/download/community) en local (partie 1) et, au choix, MongoDB Compass ou `mongosh`
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) avec Docker Compose (partie 2)
- VS Code (recommandé) avec les extensions Python et Docker

## 4. Données et audit qualité

Le script `src/explore.py` produit le rapport d’audit du CSV brut. Résultats obtenus :

| Contrôle | Résultat | Décision |
|---|---|---|
| Dimensions | 55 500 lignes, 15 colonnes | |
| Valeurs manquantes | 0 | Rien à traiter |
| Doublons exacts | **534** | Suppression |
| Noms en casse irrégulière | 55 467 | Normalisation de la casse |
| Espaces parasites dans les noms | 0 | `strip` conservé par précaution |
| Âges | de 13 à 89 | Cohérents |
| Sortie avant entrée | 0 | Dates cohérentes |
| Montants de facturation négatifs | **108** (minimum : −2 008,49) | **Conservés et signalés**, à valider avec le client |
| Valeurs distinctes | `doctor` : 40 341, `hospital` : 39 876, `medical_condition` : 6, `admission_type` : 3 | Guide le choix des index |

Après correction, le jeu contient **54 966 lignes** (55 500 − 534 doublons).

Les montants négatifs peuvent correspondre à des remboursements, des avoirs ou des erreurs de saisie : ils ne sont pas modifiés, mais listés dans `data/negative_billing_report.csv`.

## 5. Partie 1 : migration en local avec Python

### Installation

```powershell
git clone <URL-du-dépôt>
cd Migration_python_vers_mongo
python -m venv .venv
.venv\Scripts\activate          # macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```

Placer le CSV brut dans `data/healthcare_dataset.csv` et démarrer MongoDB en local.

### Exécution

```powershell
python src/explore.py           # 1. audit du CSV brut
python src/correction.py        # 2. correction -> data/healthcare_dataset_clean.csv
python src/migration.py         # 3. import dans MongoDB (base healthcare, collection patients)
python src/export.py            # 4. export -> data/export/patients_export.csv et .json
python src/verify_roundtrip.py  # 5. vérification de l’aller-retour
```

Le script de migration se connecte à `mongodb://localhost:27017` (instance locale, sans authentification).

### Ce que fait `correction.py`

1. Renomme les colonnes en `snake_case` (`Blood Type` devient `blood_type`).
2. Supprime les espaces parasites dans les colonnes texte.
3. Normalise la casse des noms, en préservant les suffixes comme `MD`, `DDS` ou `PhD`.
4. Type explicitement les champs : entiers (`age`, `room_number`), flottant arrondi à 2 décimales (`billing_amount`), dates (`date_of_admission`, `discharge_date`).
5. Supprime les doublons **après** la normalisation, pour détecter les doublons cachés.
6. Signale les montants négatifs sans les modifier.
7. Exécute des contrôles automatiques (15 colonnes, aucune valeur manquante, aucun doublon, sortie jamais avant l’entrée, âges plausibles, pas d’espaces parasites). Une anomalie interrompt le script.
8. Écrit `data/healthcare_dataset_clean.csv`. Le fichier brut n’est jamais modifié.

### Ce que fait `migration.py`

1. Lit le CSV corrigé avec les colonnes de dates interprétées comme des dates.
2. Supprime la collection existante (`drop`) : le script est **idempotent**, on peut le relancer sans créer de doublons.
3. Insère les documents par **lots de 5 000** (`insert_many`) pour limiter la mémoire utilisée.
4. Crée les index (voir section 6).

### Vérification de l’intégrité

- `correction.py` contrôle les données **avant** migration.
- `export.py` relit l’intégralité de la collection, puis `verify_roundtrip.py` compare le CSV corrigé et l’export : même nombre de lignes, contenu identique, mêmes montants totaux. Résultat obtenu : tout est identique.

## 6. Schéma de la base de données

- **Base** : `healthcare`
- **Collection** : `patients`
- **Document** : une admission d’un patient (une ligne du CSV). Un même patient peut avoir plusieurs documents.

```mermaid
erDiagram
    PATIENTS {
        ObjectId _id PK
        string name
        int32 age
        string gender
        string blood_type
        string medical_condition
        date date_of_admission
        string doctor
        string hospital
        string insurance_provider
        double billing_amount
        int32 room_number
        string admission_type
        date discharge_date
        string medication
        string test_results
    }
```

| Champ | Type BSON | Description |
|---|---|---|
| `_id` | ObjectId | Identifiant technique généré par MongoDB |
| `name` | string | Nom du patient (casse normalisée) |
| `age` | int | Âge |
| `gender` | string | Sexe |
| `blood_type` | string | Groupe sanguin (8 valeurs) |
| `medical_condition` | string | Pathologie (6 valeurs) |
| `date_of_admission` | date | Date d’admission |
| `doctor` | string | Médecin |
| `hospital` | string | Établissement |
| `insurance_provider` | string | Assureur (5 valeurs) |
| `billing_amount` | double | Montant facturé (peut être négatif, voir section 4) |
| `room_number` | int | Numéro de chambre |
| `admission_type` | string | Type d’admission (3 valeurs) |
| `discharge_date` | date | Date de sortie |
| `medication` | string | Médicament (5 valeurs) |
| `test_results` | string | Résultat des examens (3 valeurs) |

### Index

| Index | Justification |
|---|---|
| `name` + `date_of_admission` (composé) | Un nom n’est pas unique : le couple retrouve l’historique d’un patient |
| `doctor` | Très sélectif (plus de 40 000 valeurs) |
| `hospital` | Très sélectif (près de 40 000 valeurs) |
| `medical_condition` | Filtre fréquent en analyse, mais peu sélectif (6 valeurs) : utile surtout combiné à d’autres critères |

## 7. Partie 2 : conteneurisation avec Docker

La migration est ensuite rejouée dans des conteneurs, à partir de `data/export/patients_export.csv`.

```mermaid
flowchart LR
    CSV["data/export/<br>patients_export.csv"] -->|copie| L["csv_loader<br>alpine:3.20"]
    L --> V1[("volume<br>healthcare_csv_data")]
    V1 -->|lecture seule| M["migration<br>python 3.12"]
    M -->|migration_user| DB["mongo:8.0"]
    DB --- V2[("volume<br>healthcare_mongo_data")]
```

### Services

| Service | Image | Rôle |
|---|---|---|
| `mongo` | `mongo:8.0` | Base MongoDB, authentifiée, avec healthcheck |
| `csv_loader` | `alpine:3.20` | Copie le CSV dans le volume `healthcare_csv_data`, puis s’arrête |
| `migration` | `healthcare-migrate:1.0` (construite depuis le `Dockerfile`) | Lit le CSV et insère les données, puis s’arrête (job ponctuel) |

### Volumes et réseau

- `healthcare_mongo_data` : persistance de la base de données.
- `healthcare_csv_data` : fichier CSV à migrer.
- Réseau `healthcare_net` : le script joint MongoDB par le nom de service `mongo`.
- Le port `27017` du conteneur est publié sur le port **27018** de la machine, pour ne pas entrer en conflit avec un MongoDB local.

### Configuration

Depuis le dossier `docker/`, créer le fichier `.env` à partir du modèle et choisir des mots de passe (simples, sans caractères spéciaux, car le healthcheck les passe au shell) :

```powershell
cd docker
Copy-Item .env.example .env     # macOS / Linux : cp .env.example .env
```

| Variable | Rôle |
|---|---|
| `MONGO_ROOT_USER` / `MONGO_ROOT_PASSWORD` | Compte administrateur (root) |
| `MIGRATION_PASSWORD` | Mot de passe de `migration_user` |
| `ANALYST_PASSWORD` | Mot de passe de `analyst_user` |

Le fichier `.env` est dans le `.gitignore` : aucun secret n’est versionné.

### Lancement

```powershell
docker compose up -d --build
docker compose logs migration
docker compose ps -a
```

Résultat attendu :

- `mongo` : `Up (healthy)`
- `csv_loader` et `migration` : `Exited (0)` (ce sont des jobs ponctuels, c’est normal)
- dans les logs : `Documents insérés : 54966` et la liste des 5 index

Comment le script démarre-t-il ? Le `Dockerfile` construit l’image (Python, dépendances, script) et sa commande par défaut (`CMD`) lance `migrate_docker.py` au démarrage du conteneur. L’ordre de démarrage est garanti par `depends_on` : la migration attend que MongoDB soit `healthy` et que la copie du CSV soit terminée.

### Démonstration que la migration fonctionne

Le mot de passe est demandé à l’écran (`-p` sans valeur).

```powershell
# 1. Nombre de documents : 54966
docker exec -it healthcare_mongo mongosh -u analyst_user -p --authenticationDatabase healthcare healthcare --eval "db.patients.countDocuments({})"

# 2. Un document et les index
docker exec -it healthcare_mongo mongosh -u analyst_user -p --authenticationDatabase healthcare healthcare --eval "printjson(db.patients.findOne()); printjson(db.patients.getIndexes())"

# 3. Les volumes
docker volume ls
```

**Persistance** : détruire les conteneurs sans toucher aux volumes, puis relancer uniquement MongoDB.

```powershell
docker compose down                 # sans -v : les volumes sont conservés
docker compose up -d mongo
# recompter les documents (commande 1) : le résultat est toujours 54966
```

**Idempotence** : relancer la migration ne crée pas de doublons.

```powershell
docker compose run --rm migration
```

> `docker compose down -v` supprime aussi les volumes, donc les données et les utilisateurs. À réserver aux remises à zéro.

## 8. Authentification et rôles utilisateurs

L’authentification est activée sur le MongoDB conteneurisé. Trois comptes existent, selon le **principe du moindre privilège** :

| Compte | Base d’authentification | Rôle MongoDB | Usage |
|---|---|---|---|
| `admin` (nom défini dans `.env`) | `admin` | `root` | Administration uniquement |
| `migration_user` | `healthcare` | `readWrite` sur `healthcare` | Exécution de la migration (suppression, insertion, index) |
| `analyst_user` | `healthcare` | `read` sur `healthcare` | Consultation et analyse, sans droit d’écriture |

Mise en place : le compte root est créé par l’image `mongo` à partir de `MONGO_INITDB_ROOT_USERNAME` et `MONGO_INITDB_ROOT_PASSWORD`. Les deux autres comptes sont créés par `docker/mongo-init/init-users.js`, que l’image exécute **une seule fois**, à la première initialisation d’un volume vide. Les mots de passe viennent des variables d’environnement.

Le healthcheck s’authentifie avec `migration_user` : il ne passe au vert qu’une fois les comptes créés, ce qui évite que la migration démarre trop tôt.

### Preuve que les droits sont appliqués

```powershell
# L’analyste peut lire : 54966
docker exec -it healthcare_mongo mongosh -u analyst_user -p --authenticationDatabase healthcare healthcare --eval "db.patients.countDocuments({})"

# L’analyste ne peut pas écrire : erreur "not authorized"
docker exec -it healthcare_mongo mongosh -u analyst_user -p --authenticationDatabase healthcare healthcare --eval "db.patients.insertOne({test: 1})"

# Sans identifiants : "requires authentication"
docker exec -it healthcare_mongo mongosh healthcare --eval "db.patients.countDocuments({})"

# L’administrateur liste les comptes et leurs rôles
docker exec -it healthcare_mongo mongosh -u admin -p --authenticationDatabase admin healthcare --eval "db.getUsers()"
```

## 9. Choix techniques et justifications

| Choix | Justification |
|---|---|
| **MongoDB** | Modèle document sans jointures, adapté à des lectures par admission ; scalabilité horizontale (réplication, sharding) |
| **`mongo:8.0` (version fixée)** | Version majeure supportée plus longtemps que la 7.0 ; une version fixée rend le déploiement reproductible, contrairement à `latest` |
| **Un document par admission** | Fidèle au CSV source, lecture directe sans jointure |
| **Correction séparée de la migration** | Chaque étape est testable et traçable ; le CSV brut n’est jamais modifié |
| **Typage explicite** | Dates stockées en vrai type date (filtres par période), montants en double, entiers pour `age` et `room_number` |
| **Insertion par lots de 5 000** | Limite l’empreinte mémoire |
| **Migration idempotente** | Relancer le script donne toujours le même résultat |
| **Docker et Compose** | Portabilité : même résultat sur toute machine ; un conteneur = une responsabilité |
| **Deux volumes nommés** | Données de la base et CSV indépendants du cycle de vie des conteneurs |
| **Healthcheck et `depends_on`** | Ordre de démarrage fiable |
| **Rôles dédiés et secrets dans `.env`** | Moindre privilège ; aucun secret dans Git |
| **Cache MongoDB limité à 1 Go** | Évite que la base réserve une grande part de la mémoire de la machine |

## 10. Notions clés

**Concepts MongoDB**

- **Base de données** : conteneur de plus haut niveau (`healthcare`).
- **Collection** : groupe de documents, équivalent approximatif d’une table SQL mais sans schéma imposé (`patients`).
- **Document** : enregistrement au format BSON, proche du JSON, équivalent d’une ligne.

**Conteneur et machine virtuelle**

| | Conteneur | Machine virtuelle |
|---|---|---|
| Isolation | Processus isolés (namespaces, cgroups) | Système complet virtualisé |
| Noyau | Partagé avec l’hôte | Propre à chaque VM (hyperviseur) |
| Taille | Quelques dizaines à centaines de Mo | Plusieurs Go |
| Démarrage | Secondes | Minutes |
| Isolation de sécurité | Plus faible (noyau commun) | Plus forte |

**Le démon Docker et ses limites**

- Le démon (`dockerd`) gère images, conteneurs, réseaux et volumes ; le client `docker` lui envoie des requêtes.
- Il tourne avec des droits élevés : l’accès à sa socket équivaut à un accès administrateur à l’hôte.
- Point unique de défaillance sur une machine : si le démon s’arrête, les conteneurs sont impactés.
- Il ne gère pas seul la haute disponibilité sur plusieurs machines (il faut un orchestrateur : Swarm, Kubernetes, ECS).

## 11. Recherches sur le déploiement AWS

Un travail de recherche (sans déploiement) a été mené sur AWS : création de compte, tarification, S3, DocumentDB, MongoDB sur ECS, sauvegardes et surveillance. Le détail est dans `docs/recherches_aws.md`. Points principaux :

| Sujet | Constat |
|---|---|
| **Amazon RDS** | Ne propose **pas** MongoDB : uniquement des bases relationnelles (PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, Db2, Aurora) |
| **Amazon DocumentDB** | Service managé qui émule l’API MongoDB (pas un vrai MongoDB) ; sauvegardes automatiques et restauration à la seconde ; compatibilité à valider par des tests |
| **MongoDB sur Amazon ECS** | Continuité avec notre Docker ; pas de frais pour ECS lui-même ; persistance via volume EBS ; sauvegardes et haute disponibilité à construire |
| **Amazon S3** | Stockage de fichiers (CSV, exports, sauvegardes), pas une base de données |
| **Données de santé** | Région Europe (Paris) et conformité HDS à vérifier avec le client |

## 12. Difficultés rencontrées et solutions

| Problème | Cause | Solution |
|---|---|---|
| Le nettoyage du texte ne s’appliquait à aucune colonne | Avec une version récente de pandas, les colonnes texte ont le type `str` et non `object` | Liste explicite des colonnes texte dans `correction.py` |
| `mongosh` introuvable sous Windows | L’installeur de MongoDB Community Server n’inclut plus le shell | Installation séparée de `mongosh`, ou console intégrée à Compass |
| Conflit de port 27017 | MongoDB local déjà installé | Port 27018 publié côté machine pour le conteneur |
| `Authentication failed` au démarrage de la migration | Volume de base créé lors d’un essai précédent : les identifiants du `.env` ne sont lus qu’à la première initialisation | `docker compose down -v` puis relance |
| Healthcheck en échec, aucun utilisateur créé | Le dossier `mongo-init/` était vide : Docker crée silencieusement un dossier vide quand le fichier à monter est absent | Ajout de `init-users.js`, puis `down -v` et relance |

## Auteur

Joris Chatelin
