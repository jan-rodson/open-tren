// Servicios de Open Tren en Railway (ADR-021). Railway no lee compose.yaml: lo que cambie allí en
// estos servicios hay que cambiarlo también aquí. Cómo aplicarlo: docs/railway.md.
import { defineRailway, github, image, preserve, project, service, volume } from "railway/iac";

// Solo se despliega lo que cambia en `main`, y cuando pasa la CI.
const repo = (rootDirectory?: string) =>
  github("jan-rodson/open-tren", { branch: "main", checkSuites: true, rootDirectory });
const alCambiar = (...watchPatterns: string[]) => ({ watchPatterns });
const python = ["/Dockerfile", "/pyproject.toml", "/uv.lock", "/src/**"];
const replicas = { ams: 1 };

export default defineRailway(() => {
  // El tamaño máximo depende del plan: 500 MB en la prueba y 5 GB en Hobby.
  const datos = volume("db-volume", { region: "ams", sizeMB: 500 });

  const db = service("db", {
    source: repo("deploy/supabase"),
    build: alCambiar("/deploy/supabase/**"),
    replicas,
    volumeMounts: { "/var/lib/postgresql/data": datos },
    env: { POSTGRES_PASSWORD: preserve(), PGPASSWORD: "${{POSTGRES_PASSWORD}}" },
  });

  const rest = service("rest", {
    source: image("postgrest/postgrest:v16.8"),
    replicas,
    env: {
      PGRST_DB_URI: "postgres://authenticator:${{db.POSTGRES_PASSWORD}}@db.railway.internal:5432/postgres",
      PGRST_DB_SCHEMAS: "public",
      PGRST_DB_MAX_ROWS: "1000",
      PGRST_DB_ANON_ROLE: "anon",
      PGRST_JWT_SECRET: preserve(),
      PGRST_ADMIN_SERVER_PORT: "3001",
      PGRST_ADMIN_SERVER_HOST: "localhost",
    },
  });

  // Lo único público. Su dominio va al puerto 80, nunca al 8000: ese es la API completa.
  const front = service("front", {
    source: repo("frontend"),
    build: alCambiar("/frontend/**"),
    replicas,
    env: {
      REST_HOST: "rest.railway.internal",
      MCP_HOST: "mcp.railway.internal",
      VITE_SUPABASE_PUBLISHABLE_KEY: preserve(),
    },
  });

  const ingest = service("ingest", {
    source: repo(),
    build: alCambiar(...python, "/scripts/**", "/supabase/**"),
    preDeploy: "python -m src.storage.migrations",
    replicas,
    env: {
      SUPABASE_URL: "http://front.railway.internal:8000",
      SUPABASE_KEY: preserve(),
      DATABASE_URL: "postgresql://postgres:${{db.POSTGRES_PASSWORD}}@db.railway.internal:5432/postgres",
      EJECUTAR_AL_ARRANCAR: "true",
      CAPTURAS_REPO: "jan-rodson/open-tren",
    },
  });

  const mcp = service("mcp", {
    source: repo(),
    build: alCambiar(...python),
    start: "python -m src.servidor_mcp.servidor",
    replicas,
    env: { API_URL: "http://front.railway.internal/rest/v1" },
  });

  return project("open-tren", { resources: [db, rest, front, ingest, mcp, datos] });
});
