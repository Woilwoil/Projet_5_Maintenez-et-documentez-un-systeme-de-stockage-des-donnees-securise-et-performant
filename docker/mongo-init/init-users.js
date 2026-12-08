// Exécuté automatiquement par l'image mongo, UNIQUEMENT à la première
// initialisation d'un volume vide (dossier /docker-entrypoint-initdb.d).
const dbName = "healthcare";
const h = db.getSiblingDB(dbName);

// Compte de migration : lecture + écriture sur la base métier uniquement
h.createUser({
  user: "migration_user",
  pwd: process.env.MIGRATION_PASSWORD,
  roles: [{ role: "readWrite", db: dbName }]
});

// Compte d'analyse : lecture seule
h.createUser({
  user: "analyst_user",
  pwd: process.env.ANALYST_PASSWORD,
  roles: [{ role: "read", db: dbName }]
});