// Starts the real FastAPI server on a fresh database for the browser tests (run by playwright.config.ts).
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { ADMIN_DB_URL, DATA, ENV, PORT, PYTHON, ROOT } from "./env.mjs";

rmSync(DATA, { recursive: true, force: true });
mkdirSync(DATA, { recursive: true });
// A fresh, empty database for this run; the server creates the tables on start.
execFileSync(PYTHON, ["-c", [
  "import sys, psycopg",
  "with psycopg.connect(sys.argv[1], autocommit=True) as c:",
  "    c.execute('DROP DATABASE IF EXISTS stash_e2e WITH (FORCE)')",
  "    c.execute('CREATE DATABASE stash_e2e')",
].join("\n"), ADMIN_DB_URL], { stdio: "inherit" });
const server = spawn(PYTHON, ["-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", String(PORT)], {
  cwd: ROOT,
  env: { ...process.env, ...ENV },
  stdio: "inherit",
});
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => server.kill(sig));
server.on("exit", (code) => process.exit(code ?? 0));
