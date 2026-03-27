# VulnShop (educational lab)

A small dockerized storefront used to practice **web application security** in a controlled environment. The stack matches a typical split deployment: **Nginx** (static UI + reverse proxy to the API), **Flask** (REST API), and **PostgreSQL** (persistent data).

**Warning:** This software contains intentional weaknesses. Do not expose it to untrusted networks or deploy it in production.

## Quick start

From this directory:

```bash
docker compose up --build
```

Open **http://localhost:8080/** (catalog). The API is available under **http://localhost:8080/api/** via the same origin (the browser talks only to Nginx; Nginx proxies `/api/` to the Flask service).

Stop with `Ctrl+C` or `docker compose down`. Database files persist in the named volume `pgdata`.
