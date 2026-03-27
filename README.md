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

## Test accounts (seeded on first API boot)

| Role | Email | Password |
|------|--------|----------|
| Customer | `sarah.mitchell@example.com` | `K7mQ!v2nLp` |
| Customer | `marcus.jensen@example.com` | `Tr4!k9wZxQ` |
| Admin | `ops.dlee@internal.local` | `Rw9#bNx4tM` |
| Customer | `eli.park@example.com` | `Eli#7Park$` |
| Customer | `nora.ghadi@example.com` | `Nora!Green9` |
| Customer | `omar.rahman@example.com` | `Omar@R4hman1` |
| Customer | `maya.santos@example.com` | `Maya$9Santos` |
| Customer | `june.cho@example.com` | `June@Cho6` |

When the database is empty for a first boot, the lab also seeds **demo orders** for multiple users (so you can practice order-history IDOR scenarios). If you already have data, restart from scratch (delete the `pgdata` volume) to re-seed.

You can also register new users from the sign-in page.

## Project layout

| Path | Purpose |
|------|---------|
| `docker-compose.yml` | Services: `db`, `api`, `web` |
| `db/init.sql` | PostgreSQL schema (DDL only; seed runs in the API) |
| `backend/` | Flask app (`app.py`), Dockerfile, dependencies |
| `web/html/` | Static HTML/CSS/JS |
| `web/nginx.conf` | Static files + `/api/` → `api:5000` |

## API overview (high level)

- **Auth:** `POST /api/register`, `POST /api/login`, `POST /api/logout`
- **Users:** `GET/PATCH /api/users/me`, `GET /api/users/<id>`
- **Catalog:** `GET /api/products`, `GET /api/products/search`, `GET /api/products/<id>`, reviews under `.../reviews`
- **Cart & checkout:** `GET /api/cart`, `POST /api/cart/items`, `PATCH/DELETE .../items/<id>`, `POST /api/checkout`, `POST /api/checkout/preview`
- **Orders:** `GET /api/orders`, `GET /api/orders/<id>`
- **Admin:** `GET/POST /api/admin/products`, `PATCH/DELETE /api/admin/products/<id>`, `GET /api/admin/orders`, `GET /api/admin/users`
- **Legacy:** `POST /api/legacy/email-preferences` (form body, cookie session)
- **Health:** `GET /api/health`

Predictable integer identifiers are used on purpose; the learning goal is **authorization and business logic**, not “secret URLs.”

## Intentional vulnerability themes (no step-by-step exploits)

Difficulty is approximate; several issues can be **chained** (e.g., browser-context issues combined with weak session handling).

### Easy

- **Broken access control / IDOR:** Some resources identified by numeric IDs are returned without verifying that the authenticated subject is allowed to see them. Compare responses and error handling across similar endpoints.
- **Sensitive data exposure:** Profile-style JSON responses may include fields meant for internal workflows. Think about what a “minimal” client actually needs versus what the server returns.
- **Client-trusted commerce data:** The checkout flow accepts structured line data from the client. Consider what must be recomputed server-side in a real payment flow.

### Medium

- **Business logic:** Cart quantity updates, coupon handling, and “override” fields on checkout interact in ways that may not match policy. Negative or extreme quantities and duplicate application of discounts are worth exploring.
- **Cross-site request forgery (CSRF):** A legacy compatibility endpoint accepts state-changing `POST` data in a shape that browsers send without custom headers. Think about cookie behavior and cross-site form posts.
- **Authentication hardening:** Login has no throttling; session material is duplicated into a cookie in a way that affects the browser’s security boundary. Combine with content-injection issues below.
- **SQL injection (context-dependent):** One code path builds part of a query differently than the main search. Another path mixes validated and unvalidated fragments when assembling an `ORDER BY` clause. Understanding PostgreSQL query structure matters.

### Hard (chaining / depth)

- **Stored (and reflected) HTML context:** Review bodies are filtered in a partial way; some UI layers merge server data into the DOM using patterns that execute markup under certain conditions. Reflected input appears in catalog views when parameters are echoed into the page.
- **Privilege model:** Profile updates accept more than “display” fields. Administrative routes consult the database role, not the self-reported UI. Reason about how a principal’s **stored** role and **token** claims can diverge and what an attacker can do after changing one without the other.
- **JWT signing key:** The symmetric signing key is supplied via environment variable for this lab (as in many dev deployments). In a real assessment, key material might leak from config repos or adjacent services—here it is intentionally static and simple to model that class of mistake.

## Logging

Gunicorn access logs go to stdout. The app logs registration, failed logins, and order placement at INFO.

## Legal / ethics

Use only in environments you own or are explicitly authorized to test. Do not use against third parties.
