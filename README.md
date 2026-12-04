# 26RP01224_DEVOPS_CAT1

DevOps CAT 1 examination project: Design, implementation, containerization, deployment, and testing of a Smart Sales and Inventory Management System.

## Market Stock Desk

A demo storefront and inventory service for a neighborhood retailer. Customers can
register, browse/search/filter products, maintain a cart, submit orders without payment,
track order status, and receive notifications. Administrators manage products,
categories, customers, stock, orders, and sales reports.

## Design

The local development default is SQLite. The container deployment uses PostgreSQL so
multiple application replicas can share one database safely.

```mermaid
flowchart LR
    Staff[Shop operator browser] -->|HTTP :8080 / Service :30080| Web[Flask application]
    Web -->|SQL| DB[(PostgreSQL)]
    Web -. local tests .-> Local[(SQLite)]
```

In Kubernetes, the application Service exposes the web tier while PostgreSQL remains
cluster-internal. The database uses a persistent volume claim. Credentials are supplied
through a Kubernetes Secret created at deployment time, not committed to this repository.

## Run locally

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///market_stock_demo.db
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
flask --app app init-db
flask --app app create-admin --name "Store Admin" --email admin@example.test
python app.py
```

The admin command prompts for a password without echoing it. Open
`http://127.0.0.1:8080`, register a customer account, and sign in with the admin account
to manage the catalogue. The SQLite database is stored under the Flask instance
directory; the example uses a dedicated database name instead of the legacy
`instance/inventory.db`. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL to use PostgreSQL:

```text
postgresql+psycopg://market_user:password@localhost:5432/market_stock
```

`init-db` creates new tables and applies the small additive migration needed by
databases created by the original inventory-only version. The Compose service runs
schema initialization once after PostgreSQL passes its health check. Kubernetes runs
the same command in a one-shot Job before the web Deployment, avoiding concurrent
schema changes by Gunicorn workers or replicas.

Orders are demonstrations only: no payment information is collected. Pending orders do
not reserve stock; an administrator confirms an order to reserve stock, can reject it,
or cancel it. Completing a confirmed order records each sale exactly once. Cancelling a
confirmed order restores its stock exactly once. The Flask development server is for a
local demonstration only. Use TLS, backups, migrations, and managed secrets before
real business use.

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The test suite covers authentication/authorization, customer isolation, product and
category management, cart totals, checkout, order state transitions, competing stock
reservations, cancellation, notifications, and sales reporting.

## Build the report PDF

After adding the required student information, assessor-accessible repository URL,
and evidence images to `report/REPORT.md`, install the report-only dependency and
build the PDF:

```bash
.venv/bin/python -m pip install -r report/requirements.txt
REGISTRATION_NUMBER=YOUR_REGISTRATION_NUMBER .venv/bin/python report/build_pdf.py
```

The script writes `report/YOUR_REGISTRATION_NUMBER_CAT1.pdf`. It refuses to generate
the PDF if any screenshot referenced by the report is missing.

## Screenshot evidence

Genuine application screenshots are organized under
[`documentation/screenshots/`](documentation/screenshots/):

- `application/customer/` — storefront, account dashboard, cart, and order tracking.
- `application/admin/` — administrator dashboard and stock-reservation result.
- `git/` — the user-provided GitHub repository page, showing its state before
  the local project changes were pushed.
- `legacy/` — the earlier inventory-only dashboard, retained and labeled as legacy.
- `ubuntu/` — 11 genuine Ubuntu xterm screenshots showing system and package
  inventories, network and test checks, Compose health, Kubernetes-manifest
  validation, report evidence, and Git merge/push status.

The shared desktop does not permit full-screen capture; the PNGs are real
terminal-window captures. The project dependencies are in `.venv`; the
additional xterm capture utilities were extracted temporarily and not installed
system-wide. See `ubuntu/CAPTURE-LIMITATION.txt` for details and the push status.

## Docker Compose

The Compose stack runs the web app and PostgreSQL on a private bridge network. Only
the app's HTTP port is published. Provide a locally generated password without adding
it to source control:

```bash
export POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker compose up --build -d
curl --fail http://127.0.0.1:8080/healthz
docker compose ps
docker compose exec app flask --app app create-admin --name "Store Admin" --email admin@example.test
docker compose down
```

Open the published app URL and register a customer account. The admin CLI prompts
for the initial password. Keep both generated environment values available for any
later `docker compose` commands that recreate containers. The named database volume
is retained by `docker compose down`; remove it only when you intentionally want to
delete the local demonstration data.

## Kubernetes

The manifests in `k8s/` create an isolated namespace, a PostgreSQL StatefulSet with
persistent storage, an internal database Service, a two-replica web Deployment, and
a NodePort Service. Before applying the manifests, build the image into the Minikube
image store and create a namespace-scoped Secret containing the database password and
Flask session signing key:

```bash
minikube image build -t market-stock-cat1-26rp01224:2.0.0 .
kubectl apply -f k8s/namespace.yaml
POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
kubectl -n market-stock create secret generic market-stock-db \
  --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  --from-literal=SECRET_KEY="$SECRET_KEY"
unset POSTGRES_PASSWORD
unset SECRET_KEY
kubectl apply -f k8s/configmap.yaml -f k8s/database.yaml
kubectl -n market-stock wait --for=condition=ready pod -l app=market-stock-db --timeout=180s
kubectl apply -f k8s/init-db.yaml
kubectl -n market-stock wait --for=condition=complete job/market-stock-db-init --timeout=180s
kubectl apply -f k8s/app.yaml
kubectl -n market-stock get pods,services
kubectl -n market-stock exec -it deployment/market-stock-app -- \
  flask --app app create-admin --name "Store Admin" --email admin@example.test
kubectl -n market-stock scale deployment/market-stock-app --replicas=3
kubectl -n market-stock rollout status deployment/market-stock-app
kubectl -n market-stock port-forward service/market-stock-app 8080:8080
```

Use unique demonstration credentials. Kubernetes Secrets are base64-encoded by
default, not encrypted by that encoding; enable cluster encryption-at-rest and use a
managed secret store before production. Scaling the web tier is safe because it uses
PostgreSQL; the single PostgreSQL StatefulSet is not itself horizontally scaled.

## HTTP interface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Browser-based stock desk |
| `GET` | `/healthz` | Application and database readiness check |
| `GET` | `/api/products` | List products and low-stock status |
| `GET` | `/register`, `/login` | Customer registration and shared role-aware login |
| `POST` | `/logout` | Sign out |
| `GET` | `/cart`, `/orders` | View the signed-in customer's cart and own order history |
| `POST` | `/checkout` | Submit a pending demo order without charging the customer |
| `GET` | `/admin` | Admin overview, product/category/customer/order management |
| `POST` | `/api/products` | Admin: add a product (`name`, `price`, optional `quantity`, `min_stock`, `category_id`) |
| `PUT` | `/api/products/<id>` | Admin: update supplied product fields |
| `POST` | `/api/sales` | Admin: record an in-person sale and decrement stock atomically |
| `GET` | `/api/reports/sales` | Admin: return sale count, units sold, and revenue |
| `POST` | `/admin/orders/<id>/transition` | Admin: confirm, reject, cancel, or complete an order |
| `POST` | `/orders/<id>/cancel` | Customer: cancel own pending/confirmed order |

All browser/API state changes require a CSRF token. Product prices are non-negative
with up to two decimal places. Quantities cannot be negative, sales must be positive,
duplicate product names are rejected, and overselling is rejected without changing
stock. Admin accounts are created through the interactive CLI and cannot be self-
registered. Customer order pages and notifications are scoped to the signed-in user.

## Repository layout

```text
.
├── app.py
├── Dockerfile
├── docker-compose.yml
├── k8s/
├── report/
├── requirements.txt
├── scripts/
├── static/
├── templates/
└── tests/
```
