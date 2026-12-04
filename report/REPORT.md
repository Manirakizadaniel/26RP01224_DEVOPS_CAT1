# DEVOPS PRACTICAL PROJECT REPORT

## Student information

| Item | Information |
|---|---|
| Student name | **MANIRAKIZA Daniel** |
| Registration number | **26RP01224** |
| Examination title | DevOps Practical Project – CAT 1 |
| Submission date | 4 December 2026 |
| Git repository URL | **https://github.com/Manirakizadaniel/26RP01224_DEVOPS_CAT1** |

> **Implementation status:** The application, local functional tests, Linux/network checks, Git branch/merge workflow, Docker image, PostgreSQL-backed Compose deployment, and Kubernetes deployment are verified. I used Docker Desktop's Windows CLI because the Linux Docker wrapper reports that WSL integration is disabled. The supplied GitHub repository URL is included, and its original README commit has been merged locally while preserving both README contents. Publishing the project is still pending because GitHub authentication is unavailable in this WSL session; the remote remains at its README-only initial commit.

## Executive summary

I designed and implemented a demonstration sales and inventory service for a small neighborhood retailer. The service provides a browser-based product catalogue, product updates, stock-aware sales, low-stock indicators, and sales totals. I built the application with Flask and SQLAlchemy, used SQLite for isolated local verification, and deployed PostgreSQL-backed Docker Compose and Kubernetes configurations for a multi-replica web tier.

I verified seven automated functional tests and exercised the live HTTP API against a private SQLite database, a PostgreSQL-backed Compose stack, and the Kubernetes deployment. The live checks confirmed a healthy service, successful product creation and sale, stock reduction, sales reporting, and rejection of an overselling request. I built a 242 MB image, verified its non-root account, and observed healthy app/database containers with no restart after fixing a schema-initialization race. In Kubernetes, all three web replicas became Ready, and sales and stock data remained available after the PostgreSQL pod was recreated with its persistent volume. I also verified the Linux hostname/account, interface addressing, loopback connectivity, listening port, executable verification script, and a systemd-managed Gunicorn service lifecycle. I created a local Git repository with a feature branch and a non-fast-forward merge.

Docker Desktop's Windows CLI can access the engine even though the Linux Docker wrapper reports disabled WSL integration. I used the Windows Kubernetes client and Minikube to deploy and validate the cluster resources. The GitHub repository's existing initial commit was retained and merged with the local application history. A push was attempted but could not authenticate: this WSL session has no configured Git credential helper or available SSH authentication agent.

## Scenario description

I created a simulated small neighborhood grocery business that tracks products and daily sales. The shop currently relies on notebooks or spreadsheets, which makes it harder to keep stock counts aligned with sales and to notice products that have reached their reorder threshold.

The proposed service provides one browser-based stock desk for staff to add and update products, record a sale, review available quantities, and see a simple sales summary. It rejects sales larger than recorded stock and flags products at or below their configured minimum. The scenario is intentionally limited to a single store and does not include payment processing, accounting, supplier ordering, or customer data.

## Project planning and design

### Requirements and objectives

I defined these objectives:

1. Maintain product names, unit prices, stock quantities, and minimum stock levels.
2. Record a sale and reduce stock in the same database transaction.
3. Reject invalid quantities and overselling requests.
4. Show low-stock status and basic sale count, units sold, and revenue.
5. Demonstrate Linux administration, networking checks, Git workflow, containerization, orchestration, and validation.

The application is a teaching/demo system, not a production point-of-sale service. It has no user authentication or authorization, and it should not be exposed to the public Internet without adding identity controls, TLS, backups, audit logging, and operational monitoring.

### Architecture diagram

```text
                  +---------------------------+
                  | Shop operator's browser   |
                  +-------------+-------------+
                                | HTTP
                                v
                  +---------------------------+
                  | Flask + Gunicorn web tier |
                  | products / sales / report |
                  +-------------+-------------+
                                | SQL
                                v
                  +---------------------------+
                  | PostgreSQL (deployment)   |
                  | persistent volume         |
                  +---------------------------+

     Local functional tests use an isolated SQLite database.
```

### Network diagram

```text
Local verification:
Browser / curl -> WSL host 127.0.0.1:18080 -> Gunicorn -> isolated SQLite

Planned Kubernetes deployment:
Browser -> NodePort 30080 -> app Service:8080 -> Flask Pods:8080
                                             -> database Service:5432
                                                -> PostgreSQL StatefulSet + PVC
```

The WSL interface address is dynamically assigned by the local environment, so I recorded it as observed rather than configuring a static address. I deployed the Kubernetes resources and verified the app through a local `kubectl port-forward`.

### Technology selection

| Technology | Reason for selection |
|---|---|
| Ubuntu on WSL 2 | Provides the Linux shell, networking utilities, systemd user manager, and Python runtime used in this environment. |
| Python, Flask, SQLAlchemy | Provides a small web application and database abstraction with a short development cycle. |
| SQLite | Provides an isolated, dependency-light database for local functional testing. |
| PostgreSQL | Provides shared transactional storage for the multi-replica deployment. |
| Git | Preserves source history and demonstrates branch and merge operations. |
| Docker and Compose | Packages the app and PostgreSQL and describes a reproducible local multi-service environment. |
| Kubernetes and Minikube | Runs the two-replica web Deployment, PostgreSQL StatefulSet, internal database Service, and app NodePort Service in a local cluster; I also verified scaling the web tier to three replicas. |

## Linux administration implementation

### Objective

I prepared a Linux-based application environment, checked the active account and group memberships, managed the application service lifecycle, set executable permissions on an administrative script, and included a non-root service account definition for the container image.

### Activities performed

- Inspected the Linux identity, hostname, distribution kernel, and group membership.
- Checked the existing `docker` group membership; I did not create or alter host accounts because this WSL session does not provide non-interactive administrative elevation.
- Created the project files and made `scripts/verify-host.sh` executable (`0755`).
- Started Gunicorn through a transient systemd user service, checked its active state and health endpoint, then stopped it and checked that it was inactive.
- Defined the `marketstock` system group and UID/GID `10001` non-root account in the Dockerfile and verified the resulting image identity.
- Kept deployment credentials out of tracked files and ignored `.env`, the virtual environment, and SQLite instance data.

### Evidence

Host identity and account output:

```text
$ whoami
daniel
$ hostname
DANNY
$ id
uid=1000(daniel) gid=1000(daniel) groups=1000(daniel),4(adm),24(cdrom),27(sudo),30(dip),46(plugdev),100(users),1001(docker)
$ uname -a
Linux DANNY 6.18.58.1-microsoft-standard-WSL2 #1 SMP PREEMPT_DYNAMIC Tue Oct 27 00:24:11 UTC 2026 x86_64 GNU/Linux
$ getent group docker
docker:x:1001
```

Project script permissions:

```text
$ stat -c '%A %U:%G %n' scripts/verify-host.sh
-rwxr-xr-x daniel:daniel scripts/verify-host.sh
```

The actual systemd service status reported `market-stock-demo.service` as `active (running)` with Gunicorn listening on `0.0.0.0:18080`. After testing, systemd reported:

```text
ActiveState=inactive
SubState=dead
```

The Dockerfile contains the service-account configuration:

```dockerfile
RUN ... \
    && groupadd --system --gid 10001 marketstock \
    && useradd --system --uid 10001 --gid marketstock --home-dir /app \
       --no-create-home --shell /usr/sbin/nologin marketstock
USER 10001:10001
```

The actual image identity check returned:

```text
$ docker.exe run --rm --entrypoint id market-stock-cat1-26rp01224:1.0.0
uid=10001(marketstock) gid=10001(marketstock) groups=10001(marketstock)
```

![Figure 1. Browser view of the stock desk, isolated demo product, sale totals, and low-stock indicator.](evidence/figure-1-dashboard.png)

### Results obtained

The observed Linux account was `daniel` (UID 1000), with `docker` as a supplementary group (GID 1001). The host name was `DANNY`. The project verification script had executable mode `0755`. I successfully managed the isolated Gunicorn process through systemd start/status/stop operations.

The dedicated container account was built and verified as UID/GID `10001`. No host user or group was created or modified.

### Verification performed

- Ran `id`, `hostname`, `uname -a`, and `getent group docker`.
- Checked the script mode using `stat`.
- Queried systemd status while the service was running and confirmed `ActiveState=inactive` after stopping it.
- Called the service health endpoint while it was active.
- Confirmed `.env`, `instance/`, and `.venv/` are excluded from Git.

## Networking implementation

### Objective

I recorded the WSL network configuration, verified local connectivity, and confirmed that the application listened on its intended isolated test port.

### Activities performed

- Inspected interface addresses with `ip -brief address`.
- Recorded the active hostname without changing it; WSL manages the host identity in this environment.
- Tested loopback connectivity with `ping`.
- Inspected TCP listeners with `ss`.
- Checked the HTTP readiness endpoint and recorded one response-time sample.
- Isolated live application testing on port `18080` and a private SQLite database after I encountered unexpected data in the workspace's default instance database. I stopped that server and did not alter the unexpected record.

### Evidence

Observed interface and port output:

```text
$ ip -brief address
lo               UNKNOWN        127.0.0.1/8 10.255.255.254/32 ::1/128
eth0             UP             172.21.122.62/20 fe80::215:5dff:fe87:5896/64

$ ss -ltn '( sport = :18080 )'
State  Recv-Q Send-Q Local Address:Port Peer Address:Port
LISTEN 0      128          0.0.0.0:18080      0.0.0.0:*

$ ping -c 1 127.0.0.1
1 packets transmitted, 1 received, 0% packet loss
rtt min/avg/max/mdev = 0.384/0.384/0.384/0.000 ms

$ curl -sS -o /dev/null -w 'health status=%{http_code} total=%{time_total}s\n' \
    http://127.0.0.1:18080/healthz
health status=200 total=0.004609s
```

### Results obtained

The active WSL interface had the observed address `172.21.122.62/20`; loopback ping succeeded with no packet loss. Gunicorn listened on port `18080` for the isolated local demonstration. The sample health request returned HTTP 200 in approximately 4.6 ms; this is one observation, not a performance benchmark.

The cluster reported the app NodePort as `30080`, the app Service port as `8080`, and the PostgreSQL Service port as `5432`. The app was reached through a local `kubectl port-forward` to its Service.

### Verification performed

I ran `scripts/verify-host.sh`, which checks identity, interfaces, listeners, loopback, and `/healthz`. The health endpoint returned `{"status":"ok"}`. I verified the active port using `ss` and exercised HTTP requests with `curl`.

## Version control implementation

### Objective

I created a local Git repository and demonstrated a main branch, a feature branch, commits, and a merge.

### Activities performed

- Initialized the repository with `main` as the initial branch.
- Configured the repository to use the Git identity already set for this user environment.
- Committed the application and tests.
- Created `feature/deployment-platform`, committed the Docker/Kubernetes deployment configuration, and merged it into `main` using a no-fast-forward merge.
- Added the supplied GitHub repository as `origin`, fetched its README-only initial commit, and merged the unrelated histories without force-pushing.
- Resolved the README add/add conflict by retaining the repository title and description alongside the full application documentation.
- Ignored local virtual environment, secrets, and database state.

### Evidence

```text
$ git --no-pager log --oneline --graph --all
*   1a01a6a Merge GitHub repository initial commit
|\
| * 0144cf6 Initial commit
* e15d945 Add student-specific report draft
* 52065e1 Complete Kubernetes validation and report evidence
*   3b92d75 Merge deployment platform configuration
|\
| * 9ecc3aa Add container and Kubernetes deployment configuration
|/
* 7c393ab Build inventory service and functional tests

$ git remote -v
origin  https://github.com/Manirakizadaniel/26RP01224_DEVOPS_CAT1.git (fetch)
origin  https://github.com/Manirakizadaniel/26RP01224_DEVOPS_CAT1.git (push)

$ git status --short --branch
## main
```

The local repository is at `/home/daniel/26RP01224`, and its `origin` points to the assessor-accessible GitHub repository listed above.

### Results obtained

The project history and the GitHub repository's original initial commit are both reachable from local `main`. The merge preserved the remote README title and description as well as the complete application documentation. The push remains pending authentication, so remote `main` still contains only its initial README commit; the local working tree is clean.

### Verification performed

I checked the remote branches with `git ls-remote`, fetched `origin/main`, merged it using `--allow-unrelated-histories`, and verified the merged graph and clean working tree. I attempted `git push -u origin main` twice without force; both attempts failed because no GitHub credentials were available to the WSL Git process. A final `git ls-remote` confirmed that the remote main ref was unchanged.

## Containerization implementation

### Objective

I built a container image and deployed a Compose stack for the Flask application and PostgreSQL database.

### Activities performed

- Added a Python slim base image, requirements installation, a non-root UID/GID, application files, a health check, and a Gunicorn command to `Dockerfile`.
- Added `docker-compose.yml` with an internal bridge network, a persistent PostgreSQL volume, database health check, and app dependency on database readiness.
- Configured the Compose stack to require `POSTGRES_PASSWORD` from the environment rather than storing a credential in source control.
- Used Docker Desktop's Windows CLI because the WSL Linux wrapper reported that integration was disabled.
- Built image `market-stock-cat1-26rp01224:1.0.0` and verified the non-root runtime identity.
- Ran Compose with a private session env file and a project-specific name.
- Corrected a parallel schema-creation race by moving schema initialization to one explicit Compose startup command.

### Evidence

The declared build/run commands are:

```bash
export POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
docker compose up --build -d
curl --fail http://127.0.0.1:8080/healthz
docker compose ps
docker compose down
```

The native Linux `docker info` check returned:

```text
The command 'docker' could not be found in this WSL 2 distro.
We recommend to activate the WSL integration in Docker Desktop settings.
```

The Docker Desktop Windows CLI successfully built the image and started the Compose stack. The final clean Compose project reported the app and PostgreSQL as healthy; the app restart count was zero. One PostgreSQL-backed API test recorded a sale and rejected an oversell:

```text
NAME                                      STATUS                   PORTS
market-stock-cat1-26rp01224-final-app-1   Up 3 minutes (healthy)   0.0.0.0:18082->8080/tcp
market-stock-cat1-26rp01224-final-db-1    Up 3 minutes (healthy)   5432/tcp

status=running health=healthy restart_count=0 user=10001:10001

GET /healthz
{"status":"ok"}
POST /api/sales (quantity 2)
{"product_id":1,"quantity":2,"remaining_stock":10,"sale_id":1,"unit_price":3.25}
oversell HTTP 409
{"error":"requested quantity exceeds available stock"}
GET /api/reports/sales
{"revenue":6.5,"sale_count":1,"units_sold":2}
```

The Compose file parsed as one YAML document. I performed a successful image build, container run, Compose deployment, health check, and database-backed functional test.

### Results obtained

The image, non-root service account, Compose network, PostgreSQL volume, app health check, and database-backed request flow were verified. The Linux Docker wrapper still requires WSL integration; using the Windows Docker CLI was an effective workaround for image and Compose checks.

### Verification performed

- Parsed `docker-compose.yml` using a YAML parser.
- Checked the Linux `docker info` wrapper and recorded its WSL integration message.
- Used `docker.exe info`, `docker.exe build`, `docker.exe run`, and `docker.exe compose` to verify the Docker engine, image, account, app, and PostgreSQL.
- Inspected container health and restart count after correcting the startup race.

## Kubernetes orchestration implementation

### Objective

I deployed Kubernetes resources for a two-replica web Deployment and a persistent PostgreSQL database, then verified the web tier at three replicas.

### Activities performed

- Added a Namespace and ConfigMap.
- Added a PostgreSQL ClusterIP Service and one-replica StatefulSet with a persistent volume claim and readiness/liveness probes.
- Added a schema initialization Job so tables are created once before the multi-replica web Deployment starts.
- Added a two-replica app Deployment with a database wait init container, HTTP probes, resource requests/limits, a read-only root filesystem, a non-root identity, and a temporary volume for `/tmp`.
- Added an app NodePort Service on port `30080`.
- Referenced a namespace-scoped password Secret that is created at deployment time, rather than committing a password.
- Parsed the Kubernetes YAML documents.
- Loaded the existing application image into the project-specific Minikube cluster, generated a deployment-only password Secret, and applied the resources in dependency order.
- Scaled the web Deployment from two replicas to three and recreated the PostgreSQL Pod to verify volume-backed data persistence.

### Evidence

The YAML parser read six files and eight Kubernetes/Compose documents. The Kubernetes documents parsed were:

```text
k8s/app.yaml: Deployment market-stock-app
k8s/app.yaml: Service market-stock-app
k8s/configmap.yaml: ConfigMap market-stock-config
k8s/database.yaml: Service market-stock-db
k8s/database.yaml: StatefulSet market-stock-db
k8s/init-db.yaml: Job market-stock-db-init
k8s/namespace.yaml: Namespace market-stock
```

The Windows Kubernetes client reported version `v1.36.1`; Minikube `v1.39.0` was installed with an SHA-256 checksum check. The project-specific cluster runs Kubernetes `v1.37.0` with containerd `2.3.4`. PostgreSQL became Ready with a bound 1 GiB PVC. The schema initialization Job completed, and the app Deployment rolled out successfully.

```text
deployment/market-stock-app: 3/3 READY, 3/3 AVAILABLE
service/market-stock-app: NodePort 30080 -> 8080
statefulset/market-stock-db: 1/1 READY
pvc/postgres-data-market-stock-db-0: Bound, 1 GiB

Kubernetes API check:
health=ok; product_create=201; sale=201 (4 units, $18.00);
oversell=409; stock=6

After deleting and recreating market-stock-db-0:
product stock=6; sale_count=1; units_sold=4; revenue=18.00;
app health=ok; PVC remained Bound
```

### Results obtained

The cluster ran the app with three Ready web replicas and one Ready PostgreSQL Pod. The API health check, product creation, sale, revenue report, and oversell rejection all passed. After the database Pod was recreated, its 1 GiB PVC remained Bound and the product's stock and sales report were unchanged.

### Verification performed

- Parsed all six YAML files and eight documents.
- Verified the Kubernetes client and Minikube versions and checksum.
- Waited for the PostgreSQL Pod, schema initialization Job, and app Deployment readiness conditions.
- Checked the Deployment replica count, Service ports/endpoints, StatefulSet, and bound PVC.
- Used `kubectl port-forward` to exercise health, product creation, sale, reporting, and oversell behavior.
- Recreated the PostgreSQL Pod and verified that the API still returned the pre-restart inventory and sales data.
- Scaled the app Deployment from two to three replicas and confirmed all three were Ready and present as Service endpoints.

## Testing and validation

### Objective

I validated core application behavior, service availability, and local deployment behavior without using shared inventory data.

### Activities performed

- Ran the automated test suite against in-memory SQLite.
- Ran the application against a separate, private SQLite database in the session directory on port `18080`.
- Tested product creation, a valid sale, stock decrement, low-stock behavior, sales reporting, and rejection of overselling.
- Checked `/healthz`, service status, and one response-time sample.
- Exercised the Kubernetes app Service through `kubectl port-forward` and repeated product, sale, report, and oversell checks against PostgreSQL.
- Restarted the Kubernetes PostgreSQL Pod and checked that stored API data survived.

### Evidence

Automated test output:

```text
Ran 7 tests in 0.110s
OK
```

Live API results from the isolated database:

```text
GET /healthz
{"status":"ok"}

POST /api/products
{"id":1,"low_stock":false,"min_stock":5,"name":"Organic Tea","price":4.25,"quantity":7}

POST /api/sales (quantity 2)
{"product_id":1,"quantity":2,"remaining_stock":5,"sale_id":1,"unit_price":4.25}

POST /api/sales (quantity 99)
HTTP 409
{"error":"requested quantity exceeds available stock"}

GET /api/products
[{"id":1,"low_stock":true,"min_stock":5,"name":"Organic Tea","price":4.25,"quantity":5}]

GET /api/reports/sales
{"revenue":8.5,"sale_count":1,"units_sold":2}
```

### Results obtained

All seven automated tests passed. The local live test created one product, recorded one sale for two units, reduced stock from seven to five, flagged the product at its threshold, returned revenue of `$8.50`, and rejected a sale of 99 units with HTTP 409. A separate PostgreSQL-backed Compose test also returned HTTP 200 for health, recorded a sale, and rejected an oversell.

The Kubernetes API check also passed: it created a product, recorded a four-unit sale at `$4.50` per unit, returned `$18.00` revenue, rejected an oversell with HTTP 409, and left stock at six. Those values remained unchanged after the PostgreSQL Pod restart.

### Verification performed

I ran:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
bash -n scripts/verify-host.sh
APP_URL=http://127.0.0.1:18080 ./scripts/verify-host.sh
```

The dependency check reported `No broken requirements found.` Docker and Compose were verified. Kubernetes readiness, API behavior, three-replica scaling, and persistence across a database Pod restart were also verified.

## Challenges encountered and solutions applied

| Challenge | Action taken | Verification / remaining status |
|---|---|---|
| An unexpected inventory entry appeared in the default workspace database while the environment was being used. Before noticing it, I had already inserted one demo product and recorded a demo sale in that database. | I stopped the local app, did not delete or change any other entry, and moved all subsequent live tests to a separate private SQLite database and port `18080`. | The isolated API tests returned the results shown above. The default instance database was not changed further or added to Git. |
| The Linux Docker wrapper reported that WSL integration was disabled. | I used Docker Desktop's Windows CLI, which successfully connected to the engine and built/ran the app stack. | The image, Compose stack, health check, PostgreSQL request flow, and non-root account were verified. The native Linux wrapper remains unavailable. |
| Concurrent Gunicorn workers raced while creating the PostgreSQL schema during import. | I removed import-time schema creation, added an explicit Flask `init-db` command, run it once in Compose, and added a one-shot Kubernetes Job before the web Deployment. | A clean Compose redeployment reported both containers healthy and `restart_count=0`; PostgreSQL-backed API checks passed. |
| Kubernetes client and local cluster tools were initially missing. | I used Docker Desktop's bundled Windows `kubectl`, installed Minikube with an official checksum, started a project-specific cluster, and loaded the already-built app image into it. | PostgreSQL, schema initialization, the app Service, three Ready web replicas, and PVC-backed persistence were verified. |
| The WSL host address is environment-managed and may change. | I recorded the observed address instead of forcing a static IP. | `ip -brief address`, loopback ping, `ss`, and the local health check succeeded. |

## Reflection and lessons learned

I learned to separate local functional verification from deployment verification: passing application tests does not prove that a Docker image or Kubernetes rollout works. I used an isolated database after noticing unexpected data in the workspace, which prevented later tests from affecting that state. I also learned that secrets should be supplied at deployment time, and that scaling the web tier depends on using shared database storage rather than per-container SQLite files.

I completed the Kubernetes rollout and verified Pod readiness, service access, three-replica scaling, and persistence after a database Pod restart. I would add authentication, migrations, backup/restore testing, and production-grade monitoring before using the service for real retail transactions.

## Conclusion

I implemented and locally verified the core sales and inventory application, created a Git history with a branch and merge, built and tested the Docker image, and verified PostgreSQL-backed Compose and Kubernetes deployments. Seven automated tests and live SQLite/PostgreSQL API checks passed. Linux identity, networking, port, systemd lifecycle, non-root container identity, and response availability were verified. Kubernetes API behavior, three Ready web replicas, and data persistence across a PostgreSQL Pod restart were also verified.

The Kubernetes runtime work and local GitHub history integration are complete. The report includes the confirmed student details and repository URL. Publishing the local project to GitHub still requires Git authentication in this WSL environment.
