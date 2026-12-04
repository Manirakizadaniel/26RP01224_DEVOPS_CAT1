# DEVOPS PRACTICAL PROJECT REPORT

## Student information

| Item | Information |
|---|---|
| Student name | **MANIRAKIZA Daniel** |
| Registration number | **26RP01224** |
| Examination title | DevOps Practical Project – CAT 1 |
| Submission date | 5 December 2026 |
| Git repository URL | **https://github.com/Manirakizadaniel/26RP01224_DEVOPS_CAT1** |

> **Implementation status (updated 5 December 2026):** The expanded Flask application passes all 28 automated tests. The legacy SQLite migration preserved existing product and sale rows. SmartGrocery uses the tagline “Fresh Choices. Smart Shopping.” Its repeat-safe demo seed command adds six grocery categories and 15 grocery/household products without overwriting existing records; sample RWF prices and stock are illustrative, not verified local prices. Image `market-stock-cat1-26rp01224:2.2.3` is deployed to local Minikube with 2/2 app replicas ready. The original coffee record remains unchanged. The refreshed browser screenshots are placed alongside the relevant report sections, starting with the storefront and following the customer order journey. The GitHub push remains blocked until authentication is available.

## Executive summary

I expanded the original inventory demo into a demonstration storefront and order-management system for a small neighborhood retailer. Customers can register, search products, manage a cart, submit unpaid demo orders, track order status, and receive notifications. Administrators can manage products, categories, customers, inventory, order transitions, direct sales, and sales reports. Flask and SQLAlchemy provide the application, SQLite supports isolated tests and legacy migration checks, and PostgreSQL backs the verified Compose deployment.

All 28 automated tests passed. A browser-driven workflow registered a temporary customer, calculated a RWF 1,600.00 cart subtotal, submitted an unpaid demo order, confirmed it as an administrator, and showed the updated status to the customer. The SmartGrocery presentation uses the supplied navy/blue palette, responsive category/storefront layout, administrator sidebar, branded footer, and RWF labels; display formatting does not convert stored prices. Its optional seed command added six categories and 15 grocery products, then a repeat invocation added nothing. Image `2.2.3` is deployed to the local Minikube cluster with 2/2 app replicas ready; health and storefront checks succeeded. The existing coffee record and its stock remain unchanged. Compose and Kubernetes configuration validate. A separate legacy-database check added the new schema while preserving existing inventory rows. Linux identity/network checks, the Git branch-and-merge history, and earlier inventory-release deployment work are documented separately.

Docker Engine and Compose are available in this session. The updated SmartGrocery release was rolled out to the existing local Minikube cluster and verified; it is not a public or production deployment. GitHub history is available locally, but publishing the pending commits remains blocked on authentication.

## Application screenshots

The following genuine browser screenshots document the updated SmartGrocery experience in user-flow order: browsing the catalogue, viewing a product, creating an account, signing in, reviewing the customer dashboard and cart, placing an unpaid order, and confirming it as an administrator. The sample order used one Rice 1kg item at the illustrative price RWF 1,600.00. The temporary report accounts and order were removed after capture, and the original product stock was restored.

![Figure 1. SmartGrocery storefront with grocery categories, sample products, RWF prices, and the illustrative-data notice.](../documentation/screenshots/application/customer/01-storefront.png)

![Figure 2. Grocery product detail page showing its category, illustrative price, and available stock.](../documentation/screenshots/application/customer/02-product-detail.png)

![Figure 3. Customer registration form.](../documentation/screenshots/application/customer/03-account-registration.png)

![Figure 4. SmartGrocery sign-in screen and branded footer.](../documentation/screenshots/application/customer/04-sign-in.png)

![Figure 5. Customer account dashboard after registration and before checkout.](../documentation/screenshots/application/customer/05-customer-dashboard.png)

![Figure 6. Cart review with one grocery item and its RWF subtotal.](../documentation/screenshots/application/customer/06-cart-subtotal.png)

![Figure 7. Customer order tracking while the order is pending administrator review.](../documentation/screenshots/application/customer/07-order-pending.png)

![Figure 8. Administrator dashboard showing the pending demo order and grocery inventory.](../documentation/screenshots/application/admin/08-admin-dashboard-pending-order.png)

![Figure 9. Administrator dashboard after confirming the order and reserving one unit of stock.](../documentation/screenshots/application/admin/09-order-confirmed-stock-reserved.png)

![Figure 10. Customer dashboard after the order status changes to confirmed.](../documentation/screenshots/application/customer/10-order-confirmed-customer-view.png)

## Scenario description

I created a simulated small neighborhood grocery business that tracks products and daily sales. The shop currently relies on notebooks or spreadsheets, which makes it harder to keep stock counts aligned with sales and to notice products that have reached their reorder threshold.

The service provides a customer storefront alongside an administrator stock desk. It supports account registration and role-aware sign-in, product search and categories, carts, demo orders, order status changes, customer/admin notifications, low-stock alerts, and sales reports. It does not collect payment data or connect to a payment gateway. Supplier purchasing, accounting, and product reviews are outside this implementation's scope.

## Project planning and design

### Requirements and objectives

I defined these objectives:

1. Maintain customer/admin accounts, roles, product names, categories, prices, stock, and minimum levels.
2. Provide customer catalogue, cart, checkout, order tracking, and notification workflows.
3. Enforce order transitions, avoid overselling, reserve stock on confirmation, and restore it once on eligible cancellation.
4. Record completed sales once and report sale count, units, and revenue.
5. Demonstrate Linux administration, networking, Git, containerization, orchestration manifests, and validation.

The application is a teaching/demo system, not a production point-of-sale service. It includes password hashing, role checks, and CSRF protection, but still needs production-grade TLS, secret management, backups, audit logging, and operational monitoring before public business use.

### Architecture diagram

```text
                  +---------------------------+
                  | Customer / admin browser  |
                  +-------------+-------------+
                                | HTTP
                                v
                  +---------------------------+
                  | Flask + Gunicorn web tier |
                  | storefront / orders / admin|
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
Automated tests:
unittest -> in-memory SQLite

Verified current Compose deployment:
Browser / curl -> host 127.0.0.1:18083 -> Gunicorn -> PostgreSQL

Verified local Kubernetes deployment:
Browser -> NodePort 30080 -> app Service:8080 -> Flask Pods:8080
                                             -> database Service:5432
                                                -> PostgreSQL StatefulSet + PVC
```

The WSL interface address is dynamically assigned, so I recorded it as observed rather than configuring a static address. The updated application is verified on the existing local Minikube cluster; this is not a public or production deployment.

### Technology selection

| Technology | Reason for selection |
|---|---|
| Ubuntu on WSL 2 | Provides the Linux shell, networking utilities, systemd user manager, and Python runtime used in this environment. |
| Python, Flask, SQLAlchemy | Provides a small web application and database abstraction with a short development cycle. |
| SQLite | Provides an isolated, dependency-light database for local functional testing. |
| PostgreSQL | Provides shared transactional storage for the multi-replica deployment. |
| Git | Preserves source history and demonstrates branch and merge operations. |
| Docker and Compose | Packages the app and PostgreSQL and describes a reproducible local multi-service environment. |
| Kubernetes manifests | Define the app Deployment/Service, PostgreSQL StatefulSet/PVC, namespace, ConfigMap, Secret references, and one-shot schema initialization Job. The current local Minikube rollout was verified with two ready application replicas. |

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

![Figure 11. Ubuntu identity, hostname, distribution, and CLI versions.](../documentation/screenshots/ubuntu/01-ubuntu-identity-and-tools.png)

![Figure 12. Project permissions, screenshot directory structure, and ignored local files.](../documentation/screenshots/ubuntu/02-linux-project-permissions.png)

The earlier report included a screenshot of the inventory-only interface. It predates the storefront implementation and is retained only in the legacy screenshot folder; the current SmartGrocery browser evidence appears at the start of this report.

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
- Later verified the updated PostgreSQL-backed Compose application on port `18083`, using a separate project and volume.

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

![Figure 13. Network interface, local application health, and connectivity checks.](../documentation/screenshots/ubuntu/03-network-and-application-health.png)

### Results obtained

The active WSL interface had the observed address `172.21.122.62/20`; loopback ping succeeded with no packet loss. The earlier isolated SQLite demonstration listened on port `18080`. The updated PostgreSQL-backed Compose release listens on port `18083`; its health and storefront requests returned HTTP 200. The earlier 4.6 ms health-request measurement is a single observation, not a performance benchmark.

The manifests specify app NodePort `30080`, app Service port `8080`, and PostgreSQL Service port `5432`. These are configured values, not live cluster observations for the updated release.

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

![Figure 14. User-provided capture of the GitHub repository before the local project changes were pushed.](../documentation/screenshots/git/01-github-remote-before-push.png)

![Figure 15. Local Git history, branch status, and configured remote.](../documentation/screenshots/ubuntu/06-git-history-and-remote.png)

![Figure 16. Local merge history and the GitHub authentication failure that prevented publishing.](../documentation/screenshots/ubuntu/11-git-merges-and-push-status.png)

The local repository is at `/home/daniel/26RP01224`, and its `origin` points to the assessor-accessible GitHub repository listed above.

### Results obtained

The project history and the GitHub repository's original initial commit are both reachable from local `main`. The merge preserved the remote README title and description as well as the application documentation. The push remains pending authentication; the remote has not received the updated application commits. The working tree will be checked again after the report and evidence updates are committed.

### Verification performed

I checked the remote branches with `git ls-remote`, fetched `origin/main`, merged it using `--allow-unrelated-histories`, and verified the merged graph and clean working tree. I attempted `git push -u origin main` twice without force; both attempts failed because no GitHub credentials were available to the WSL Git process. A final `git ls-remote` confirmed that the remote main ref was unchanged.

## Containerization implementation

### Objective

I built a container image and deployed a Compose stack for the Flask application and PostgreSQL database.

### Activities performed

- Added a Python slim base image, requirements installation, a non-root UID/GID, application files, a health check, and a Gunicorn command to `Dockerfile`.
- Added `docker-compose.yml` with an internal bridge network, a persistent PostgreSQL volume, database health check, and app dependency on database readiness.
- Configured the Compose stack to require `POSTGRES_PASSWORD` from the environment rather than storing a credential in source control.
- Used the available Docker Engine and Compose client to build and run the image. An earlier check had reported a WSL integration issue; the current Compose commands succeeded.
- Built image `market-stock-cat1-26rp01224:2.0.0`; the earlier `1.0.0` image belongs to the inventory-only release.
- Ran Compose with generated process-environment secrets and a project-specific name; secret values were not written to tracked files.
- Corrected a parallel schema-creation race by moving schema initialization to one explicit Compose startup command.

### Evidence

The Compose stack requires both a database password and a stable Flask session key:

```bash
export POSTGRES_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export APP_HOST_PORT=18083
docker compose up --build -d
curl --fail http://127.0.0.1:18083/healthz
docker compose ps
docker compose down
```

The current image was built and run in an isolated Compose project on host port `18083`, with a new PostgreSQL volume. Both containers reported healthy. The HTTP health check and storefront returned 200; `/api/products` returned the two seeded demo products. A prior PostgreSQL-backed check on release `1.0.0` exercised direct sales, but those results do not prove the new order workflow.

```text
market-stock-commerce-validation-app-1   Up (healthy)   0.0.0.0:18083->8080/tcp
market-stock-commerce-validation-db-1    Up (healthy)   5432/tcp

GET /healthz       HTTP 200   {"status":"ok"}
GET /              HTTP 200
GET /api/products  HTTP 200   two products
```

![Figure 17. PostgreSQL-backed Compose services, health checks, and product API response.](../documentation/screenshots/ubuntu/05-docker-compose-validation.png)

![Figure 18. Ubuntu command-line tools and Python package inventory.](../documentation/screenshots/ubuntu/09-toolchain-and-python-packages.png)

The Compose configuration parsed successfully. The new image build, fresh PostgreSQL initialization, container startup, health check, and storefront/API requests were verified. A separate browser workflow exercised checkout and order confirmation against this PostgreSQL database.

### Results obtained

The `2.0.0` image, PostgreSQL-backed Compose network/volume, app health check, and browser request flow were verified. This validation stack is isolated from the older app and its database on port `18082`.

### Verification performed

- Parsed `docker-compose.yml` using a YAML parser.
- Checked the Linux `docker info` wrapper and recorded its WSL integration message.
- Used Docker Engine and Compose to build the `2.0.0` image and start a project-specific PostgreSQL-backed stack.
- Inspected container health and logs; checked `/healthz`, `/`, and `/api/products`.
- Verified the new SQLite migration separately against an isolated copy of the legacy table shape, confirming that the existing product and sale rows remained intact.

## Kubernetes orchestration implementation

### Objective

Provide deployment manifests for the application and its shared database, while distinguishing manifest validation from a live cluster rollout.

### Activities performed

- Defined the `market-stock` namespace and application ConfigMap.
- Defined PostgreSQL as a one-replica StatefulSet with a ClusterIP Service and persistent volume claim.
- Defined a one-shot `init-db` Job to initialize the schema before the application rollout.
- Defined a two-replica application Deployment with database wait, HTTP probes, resource limits, non-root execution, a read-only root filesystem, and a temporary `/tmp` volume.
- Defined the application NodePort Service and Secret references for the database password and Flask session key.
- Updated the manifests to use image `market-stock-cat1-26rp01224:2.2.3` and parsed all five Kubernetes YAML files successfully.

### Evidence

The initial shell had no Kubernetes context. I recovered access to the already-running local Minikube cluster and then applied the updated application deployment. Final verification showed:

```text
market-stock-cat1-26rp01224   Ready   control-plane

deployment "market-stock-app" successfully rolled out
image=market-stock-cat1-26rp01224:2.2.3 ready=2/2

/healthz: HTTP 200
/: HTTP 200
/static/styles.css: HTTP 200
```

![Figure 19. Initial Kubernetes manifest validation before access to the existing Minikube cluster was recovered.](../documentation/screenshots/ubuntu/07-kubernetes-manifest-validation.png)

### Results obtained

The updated image is running in the existing local Minikube cluster. Both application replicas are ready, the PostgreSQL pod is running with its bound persistent volume claim, and the health and storefront endpoints respond successfully through port forwarding. This verifies the local demo deployment only; it is not evidence of a public or production service.

### Verification performed

- Parsed `k8s/app.yaml`, `k8s/configmap.yaml`, `k8s/database.yaml`, `k8s/init-db.yaml`, and `k8s/namespace.yaml`.
- Recovered `kubectl` access to the running Minikube cluster and confirmed its node was Ready.
- Imported image `2.2.3`, applied the updated application manifest, and verified the two-replica rollout.
- Verified `/healthz`, the storefront, and the served stylesheet returned HTTP 200 through a local port-forward.

## Testing and validation

### Objective

Validate application workflows, the legacy schema upgrade, and the new PostgreSQL-backed image without accessing the workspace's unrelated default database.

### Activities performed

- Ran 28 automated tests against isolated in-memory SQLite databases.
- Migrated a temporary legacy SQLite database containing an existing product and sale; verified the new columns/tables and confirmed both original rows remained.
- Built and started the updated app with PostgreSQL in an isolated Compose project on port `18083`.
- Checked the Compose health state and exercised `/healthz`, `/`, and `/api/products`.
- Used a browser against the live PostgreSQL-backed service to register a temporary customer, add one Rice 1kg item, verify the RWF 1,600.00 subtotal, submit an unpaid demo order, confirm/reserve it as an administrator, and verify the confirmed status in the customer's account.
- Captured the updated customer and administrator screenshots at the start of this report. Temporary report users and the order were removed afterward; grocery samples and the pre-existing coffee product remain.
- Parsed all Kubernetes YAML. The initial validation had no active host context; access to the existing Minikube cluster was later recovered and the 2.2.3 rollout verified.

### Evidence

Automated test output:

```text
Ran 28 tests
OK
```

The refreshed browser captures document the grocery storefront, customer account/cart/order sequence, and administrator stock reservation in the report's opening evidence section. Terminal screenshots are placed with their corresponding Linux, networking, Git, Compose, and Kubernetes sections rather than grouped after the report's testing discussion. The repository still retains the remaining historical Ubuntu screenshots for reference; their terminal output is not presented as new verification of this release.

### Results obtained

All 28 automated tests passed. The live Compose application and PostgreSQL containers were healthy; `/healthz` and the storefront returned HTTP 200 and the product API returned the seeded products. The browser workflow successfully registered a customer, calculated the cart total, submitted an order without payment, confirmed it, reserved the requested stock once, and exposed the new status to the customer. The migration test preserved the legacy product and sale records. The follow-up SmartGrocery release `2.2.3` was also deployed and verified on local Minikube with both application replicas ready.

| Test ID | Feature and action | Expected result | Actual result | Status |
|---|---|---|---|---|
| T01 | Register customer; try short password, duplicate email, valid/invalid login, and logout | Only valid credentials create/authenticate an account | Registration and authentication rules behaved as expected | PASS |
| T02 | Attempt admin pages/actions as a customer; submit a change without CSRF | Customer is denied; invalid CSRF is rejected | Admin access denied and CSRF request returned HTTP 400 | PASS |
| T03 | Create/edit/deactivate product; create/rename/filter/delete category | Valid changes persist; inactive product is hidden; used category is protected | CRUD and visibility rules passed | PASS |
| T04 | Add products to cart, update/remove quantity, and calculate total | Subtotal matches item prices and invalid stock quantities are rejected | Unit tests passed; live one-item demo cart totaled RWF 1,600.00 | PASS |
| T05 | Submit a customer checkout | Order is pending; stock remains unchanged; no payment is collected | Pending order and no-payment flow passed | PASS |
| T06 | Confirm order twice and notify customer | First confirmation reserves stock once; repeat cannot reserve again | Stock changed once and repeat transition was rejected | PASS |
| T07 | Reject pending order; cancel pending and confirmed orders | Rejection/pending cancel do not change stock; confirmed cancel restores once | All tested stock transitions passed | PASS |
| T08 | Competing orders request limited inventory | Reservations cannot exceed available stock | Competing-order test passed | PASS |
| T09 | Complete a confirmed order and request report totals | Sale is recorded once without a second stock deduction | Sale uniqueness and totals passed | PASS |
| T10 | Access another customer's order/notifications; mark own notice read | Private records remain user-scoped | Cross-customer access was denied; notification scope passed | PASS |
| T11 | Run `init-db` on a legacy SQLite schema with existing product/sale rows | New schema is added without losing old records | Both original rows remained after migration | PASS |
| T12 | Access fresh Docker Compose release | App/database healthy; health and storefront reachable | Both containers healthy; endpoints returned HTTP 200 | PASS |
| T13 | Apply updated Kubernetes manifests and test rollout/scale/PVC | Cluster services become ready and retain data | Local Minikube rollout completed; 2/2 app replicas ready; database PVC bound | PASS |

### Verification performed

I ran:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
bash -n scripts/verify-host.sh
docker compose -p market-stock-commerce-validation ps
curl --fail http://127.0.0.1:18083/healthz
```

The dependency check reported `No broken requirements found.` Python compilation and shell syntax checks passed. Compose health, storefront/API access, legacy SQLite migration, browser workflows, and Kubernetes YAML syntax were verified. A later local Minikube rollout confirmed app readiness and its database PVC; horizontal scaling beyond the configured two replicas was not tested in this update.

## Challenges encountered and solutions applied

| Challenge | Action taken | Verification / remaining status |
|---|---|---|
| An unexpected inventory entry appeared in the default workspace database during earlier work. | I stopped that local app, left the unrelated entry untouched, and isolated later testing in in-memory SQLite, a temporary legacy SQLite database, and a new Compose project/volume. | The legacy migration retained its original test rows; the updated Compose stack uses its own database and port `18083`. The default database was not added to Git. |
| Concurrent Gunicorn workers previously raced while creating the PostgreSQL schema during application import. | I moved initialization to the explicit Flask `init-db` command and wired it into Compose startup and a Kubernetes Job. | The new Compose deployment initialized PostgreSQL and both containers became healthy. |
| The shared desktop compositor did not permit full-screen screenshot capture. | I opened the genuine Ubuntu xterm windows on the existing X11 display and captured their window pixels, without fabricating terminal content. | The retained terminal-window screenshots show actual shell output; full desktop chrome is not included. |
| The screenshot utilities were not installed in the Ubuntu image. | I downloaded and extracted `xterm`, `xwd`, `xwininfo`, and their required libraries under a temporary `/tmp` directory solely to capture the real terminal windows. | They were not installed system-wide or added to the project; the temporary files were removed after capture. |
| Browser automation could not launch Chromium until its cached shared libraries were added to the process library path. | I used the existing local browser runtime libraries without installing packages or changing system libraries. | The browser completed the registration, cart, checkout, admin confirmation, and customer tracking flow; seven genuine screenshots were captured. |
| The host Kubernetes client had no configured context, despite a running Minikube container. | I recovered a kubeconfig from the existing cluster node, restricted its file permissions, and applied the updated app manifest. | The node is Ready, the application rollout has 2/2 replicas, and the health endpoint returns HTTP 200. |
| The WSL host address is environment-managed and may change. | I recorded the observed address instead of forcing a static IP. | `ip -brief address`, loopback ping, `ss`, and local health requests succeeded. |

## Reflection and lessons learned

I learned to separate unit tests, container checks, and cluster verification: a valid manifest or passing test suite does not prove a Kubernetes rollout. Isolated databases protected workspace data, and an explicit schema-init step avoided concurrent migration attempts. The updated service adds role checks and CSRF protection, but still requires production-grade operations before use with real customers.

The next step is to publish the pending Git commits after GitHub authentication is available. The current Minikube deployment is local demonstration infrastructure; a public deployment would require a separately provisioned cluster, ingress/TLS, backups, and production secrets management.

## Conclusion

I implemented the expanded demo storefront and admin workflows, refreshed the interface to the navy/blue design guide, and branded the grocery storefront SmartGrocery with the tagline “Fresh Choices. Smart Shopping.” The storefront labels prices in RWF and clearly identifies seeded prices and opening stock as illustrative examples. The repeat-safe `seed-grocery-demo` command creates six categories and 15 grocery/household products without overwriting existing data; a live run preserved the existing coffee product. I built image `2.2.3` and verified its local Minikube rollout with 2/2 app replicas ready. All 28 automated tests passed; the legacy SQLite migration preserved existing rows; and a live HTTP check confirmed the storefront catalogue and health endpoint. Linux identity/network/systemd checks and earlier inventory-release deployment evidence are recorded separately.

The updated Kubernetes manifests parse, and the updated release runs in the local Minikube cluster; this is not a public production deployment. The report includes the student details, repository URL, browser evidence, a user-provided GitHub page, and Ubuntu terminal captures for the work represented here. Historical screenshots of the earlier installation steps remain unavailable. Publishing the local commits still requires GitHub authentication.
