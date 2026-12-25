# AdaptiDNS

**Adaptive bandwidth control from DNS logs and web content classification**  
Experiment 3 · v2.0.0-rc.3 · Python 3.11 · Research release candidate

[Petunjuk Bahasa Indonesia](README.id.md) · [Model](MODEL.md) · [Validation](VALIDATION.md) · [Linux deployment](DEPLOYMENT.md)

AdaptiDNS reads dnsmasq queries, associates registered client IPv4 addresses with users, and applies per-user bandwidth policies. It combines domain rules with a calibrated text classifier. An independent Flask dashboard streams changes and records policy revisions.

Developed by Budi Sunaryo as part of doctoral research at Universitas Andalas, Padang, Indonesia. This implementation reconstructs Chapter 6 and Appendix G of dissertation v11.2.

> **Start with simulation.** The default configuration uses SQLite and makes no router changes. The trained models are included. No training, live DNS feed or router is needed for the local demo.

## Choose a starting point

| Goal | Entry point |
|---|---|
| Try the dashboard | [Local demo](#local-demo) |
| Check a prediction | [Classifier and model files](#classifier-and-model-files) |
| Reconcile the six field CSVs | [Experiment 3 replay](#experiment-3-replay) |
| Retrain in Google Colab | [Experiment 1 notebook](AdaptiDNS_Colab.ipynb) |
| Reproduce the policy comparison in Colab | [Experiment 3 notebook](AdaptiDNS_Experiment3.ipynb) |
| Configure MySQL, dnsmasq, RouterOS and HTTPS | [Deployment guide](DEPLOYMENT.md) |

## Local demo

Use a clean checkout of this release branch or extract its ZIP. Open PowerShell in the directory containing this README. Use Python 3.11 x64. Clear any existing AdaptiDNS deployment variables before testing.

~~~powershell
py -3.11 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$env:APPLY = "NO"
Remove-Item Env:MYSQL_HOST -ErrorAction SilentlyContinue
& $py -m pip install -r requirements-server.txt
& $py -m unittest -v
& $py -m scripts.migrate
& $py -m src.auth admin admin
& $py -m src.auth operator operator
& $py -m src.auth user demo --ip 192.0.2.1
$env:SESSION_KEY = (& $py -c "import secrets; print(secrets.token_hex(32))")
$env:DNS_LOG = "examples/dnsmasq.log"
& $py -m scripts.preflight
& $py -m scripts.demo
& $py -m flask --app wsgi run --host 127.0.0.1 --port 5000
~~~

Create the three accounts once. Each command prompts for a unique password of at least 12 characters. Open [the local dashboard](http://127.0.0.1:5000) and sign in as admin. On a fresh database, the four sample queries produce three penalty events in one episode. The last event sets a simulated limit of 9M/9M. The demo runs once. Only the continuous Linux worker runs the reset scanner.

Administrators can change sensitivity and see the policy audit trail. Operators have read-only access across users. Users see their own records. The interface is in Indonesian. Live updates use server-sent events at `/api/stream`. Use `/healthz` for liveness and `/readyz` for database readiness.

## How decisions work

~~~mermaid
flowchart TD
  A[dnsmasq A and AAAA records] --> B[Registered IPv4 client]
  B --> C[Domain rules]
  C -->|Allowlist or decisive rule| D[User policy]
  C -->|Unknown or confirmation required| E[Page text]
  E --> F[TF-IDF and calibrated LinearSVC]
  F --> D
  D --> G[Penalty episode and queue action]
  G --> H[RouterOS or simulator]
  D --> I[Audit database]
  H --> I
  I --> J[Flask dashboard]
~~~

| Profile | Minimum SVM confidence | Negative rule |
|---|---:|---|
| Strict | 0.60 | Accept |
| Moderate, default | 0.70 | Accept |
| Lenient | 0.80 | Require SVM confirmation |
| Monitor | Logging only | No new enforcement |

The lab baseline is 10M/10M. Gambling, adult content and phishing set symmetric limits of 7M, 5M and 9M respectively. The latest qualifying event replaces the current limit and restarts the 600-second timer. The worker checks for expired episodes every 60 seconds. Switching to Monitor prevents new penalties while earlier episodes retain their recovery schedule.

## Classifier and model files

The [model directory](model/) contains the fitted TF-IDF vectorizer, raw LinearSVC for audit and calibrated classifier for inference. Verify [SHA256SUMS.txt](model/SHA256SUMS.txt) against a trusted copy before loading pickle files. Use the pinned scikit-learn 1.2.2 environment. For a sample prediction in the same PowerShell session, run:

~~~powershell
& $py predict.py pages/sample.invalid.txt
~~~

The classifier expects preprocessed page text. The sample rules in [rules.json](rules.json) use reserved test domains. Configure reviewed domain lists, page snapshots or explicitly permitted HTTPS retrieval before field use. Missing content and empty feature vectors cause abstention. Unregistered clients are ignored. The live background list is a configurable approximation. Replay uses the original traffic labels.

The reconstructed model achieved **90.54% raw out-of-fold accuracy** on 2,821 documents with 36,482 final features. This figure describes Experiment 1. See [training assumptions](MODEL.md) and [metrics](model/metrics.json).

## Experiment 3 replay

Place the original six CSVs in a private local directory named `data`. Preserve input row order. The required filenames are `user_access.csv`, `penalty_logs.csv`, `bandwidth_logs.csv`, `gambling.csv`, `phishing.csv` and `porn.csv`.

~~~powershell
& $py -m scripts.validate_field data output/run01
~~~

Choose a fresh output directory for each run. Compare the input hashes and results with [validation/](validation/). The command reads logged classifications and sampled out-of-fold scores offline. It never contacts the router. Raw field data and individual decision exports are excluded from this release.

**Field observations** on 15 August 2026, 09:00–17:00 WIB, covered five users and 22,458 queries. All 743 recorded penalties and 31 resets matched queue log entries. The 36 observed episodes included five still active at the end. Log matching provides application-level evidence only.

**Controlled replay** evaluates 89,832 decisions across four profiles per timing scenario.

| Profile | Penalties | Episodes at exact timeout | Episodes with minute scanner |
|---|---:|---:|---:|
| Strict | 737 | 36 | 36 |
| Moderate | 732 | 36 | 36 |
| Lenient | 674 | 38 | 37 |
| Monitor | 0 | 0 | 0 |

The log lacks an explicit classification path. Replay infers the path from field confidence and assigns calibrated scores by predicted class using NumPy default_rng(42). These reconstruction choices were compared against dissertation aggregates. [Validation notes](VALIDATION.md) explain the one-episode discrepancy and why field events differ from replay decisions.

## Deployment and verification

**Upgrading an existing RC3 database:** Back up MySQL and run `python -m scripts.migrate` with migration privileges before starting the services. Migration 003 aligns account names with the policy table using `utf8mb4_unicode_ci`. SQLite skips this MySQL-specific change.

The Linux worker and dashboard run as separate services. Review the [systemd units](deploy/systemd/), [Nginx TLS template](deploy/nginx/), [schema](database/schema.sql) and [migrations](database/migrations/). Use separate databases for simulation and device operation. Keep credentials, log exports and private keys out of Git. Check the queue baseline, TLS certificate and recovery procedure before enabling device writes.

Twelve local tests passed using simulation. MySQL, physical RouterOS enforcement, live dnsmasq traffic and the HTTPS deployment require site verification. [CI](.github/workflows/ci.yml) defines additional MySQL checks.

## Data and attribution

- Budi Sunaryo. [Experiment 1 dataset](https://doi.org/10.5281/zenodo.21137056).
- Budi Sunaryo. [Experiment 3 field data](https://doi.org/10.5281/zenodo.23463512).
- [AdaptiDNS repository](https://github.com/inibudi/AdaptiDNS). Cite the exact commit used in any replication.

Software is distributed under the [MIT License](LICENSE). Consult the original data records for dataset licensing and attribution.
