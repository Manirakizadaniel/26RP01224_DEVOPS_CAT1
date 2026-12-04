# 26RP01224_DEVOPS_CAT1

DevOps CAT 1 examination project: Design, implementation, containerization, deployment, and testing of a Smart Sales and Inventory Management System.

## Market Stock Desk

A practical sales and inventory service for a small neighborhood retailer. Staff can
maintain a product catalogue, record sales, review stock warnings, and see sales totals.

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
python app.py
```

Open `http://127.0.0.1:8080`. The default SQLite database is stored under the Flask
instance directory. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL to use PostgreSQL:

```text
postgresql+psycopg://market_user:password@localhost:5432/market_stock
```

The local Python entry point creates the schema for a development database. The
Compose service runs the explicit `flask --app app init-db` command after PostgreSQL
passes its health check. Kubernetes runs the same schema creation once as a Job
before the web Deployment, avoiding concurrent schema creation by multiple Gunicorn
workers or replicas.

The Flask development server is for a local demonstration only. Use a production WSGI
server, authentication, TLS, backups, and managed secrets before real business use.

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Build the report PDF

After adding the required student information, assessor-accessible repository URL,
and evidence images to `report/REPORT.md`, install the report-only dependency and
build the PDF:

```bash
.venv/bin/python -m pip install -r report/requirements.txt
REGISTRATION_NUMBER=YOUR_REGISTRATION_NUMBER .venv/bin/python report/build_pdf.py
```

The script writes `report/YOUR_REGISTRATION_NUMBER_CAT1.pdf`. It refuses to generate
the PDF if the dashboard evidence image is missing.

## Docker Compose

The Compose stack runs the web app and PostgreSQL on a private bridge network. Only
the app's HTTP port is published. Provide a locally generated password without adding
it to source control:

```bash
export POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
docker compose up --build -d
curl --fail http://127.0.0.1:8080/healthz
docker compose ps
docker compose down
```

The named database volume is retained by `docker compose down`; remove it only when
you intentionally want to delete the local demonstration data.

## Kubernetes

The manifests in `k8s/` create an isolated namespace, a PostgreSQL StatefulSet with
persistent storage, an internal database Service, a two-replica web Deployment, and
a NodePort Service. Before applying the manifests, build the image into the Minikube
image store and create the namespace-scoped password Secret:

```bash
minikube image build -t market-stock-cat1-26rp01224:1.0.0 .
kubectl apply -f k8s/namespace.yaml
POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
kubectl -n market-stock create secret generic market-stock-db \
  --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD"
unset POSTGRES_PASSWORD
kubectl apply -f k8s/configmap.yaml -f k8s/database.yaml
kubectl -n market-stock wait --for=condition=ready pod -l app=market-stock-db --timeout=180s
kubectl apply -f k8s/init-db.yaml
kubectl -n market-stock wait --for=condition=complete job/market-stock-db-init --timeout=180s
kubectl apply -f k8s/app.yaml
kubectl -n market-stock get pods,services
kubectl -n market-stock scale deployment/market-stock-app --replicas=3
kubectl -n market-stock rollout status deployment/market-stock-app
kubectl -n market-stock port-forward service/market-stock-app 8080:8080
```

Use a unique demonstration password. Kubernetes Secrets are base64-encoded by
default, not encrypted by that encoding; enable cluster encryption-at-rest and use a
managed secret store before production. Scaling the web tier is safe because it uses
PostgreSQL; the single PostgreSQL StatefulSet is not itself horizontally scaled.

## HTTP interface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Browser-based stock desk |
| `GET` | `/healthz` | Application and database readiness check |
| `GET` | `/api/products` | List products and low-stock status |
| `POST` | `/api/products` | Add a product (`name`, `price`, optional `quantity`, `min_stock`) |
| `PUT` | `/api/products/<id>` | Update supplied product fields |
| `POST` | `/api/sales` | Record sale (`product_id`, `quantity`) and decrement stock atomically |
| `GET` | `/api/reports/sales` | Return sale count, units sold, and revenue |

Product prices are non-negative with up to two decimal places. Quantities cannot be
negative, sales must be positive, duplicate product names are rejected, and an
overselling request is rejected without changing stock.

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
