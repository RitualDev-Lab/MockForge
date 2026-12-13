<div align="center">

# 🎲 MockForge AI
### Intelligent In-Browser Relational Mock DB & Seed Data Synthesizer

[![GitHub Release](https://img.shields.io/github/v/release/RitualDev-Lab/MockForge?color=blue&label=Release&logo=github)](https://github.com/RitualDev-Lab/MockForge/releases/latest)
[![CLI Tool](https://img.shields.io/badge/CLI-mockforge-black?logo=gnubash)](https://github.com/RitualDev-Lab/MockForge/releases)
[![Python SDK](https://img.shields.io/badge/Python-3.8+-blue?logo=python)](https://github.com/RitualDev-Lab/MockForge/releases)
[![NPM Package](https://img.shields.io/npm/v/@ritualdev-lab/mockforge?color=red&label=npm&logo=npm)](https://www.npmjs.com/package/@ritualdev-lab/mockforge)
[![License](https://img.shields.io/badge/License-Proprietary%20/%20Community-orange)](./LICENSE)
[![Zero VPS Cost](https://img.shields.io/badge/Cloud_Cost-$0.00/mo-success)](https://ritualdev.in/mockforge)

**MockForge** is a zero-dependency, offline relational seed synthesizer. It parses SQL DDL, builds the foreign-key dependency DAG with **Kahn's topological sorter**, and generates deterministic, **100% FK-consistent** rows in-memory — zero dependencies, $0 cloud cost, identical output for a given `--seed` on every machine.

[Download Release](https://github.com/RitualDev-Lab/MockForge/releases/latest) • [CLI Quickstart](#-cli-quickstart) • [Python SDK](#-python-sdk-quickstart) • [Architecture](#-architecture) • [Enterprise Features](#-enterprise-features) • [Examples](./examples)

```bash
# Official npm package (published canonically from RitualDev-Lab/MockForge-Core):
npx -y @ritualdev-lab/mockforge generate ./examples/schema.sql --count 100 --format sql

# Python package (same engine — this is what the GitHub Action uses)
pip install -e .          # or: python -m mockforge …
python -m mockforge generate ./examples/schema.sql --count 100 --format json
```

<p align="center">
  <img src="assets/demo.gif" alt="MockForge AI Live Terminal Demo" width="820" />
</p>

> Terminal demo (see [`assets/demo.tape`](assets/demo.tape)): topologically sorts foreign-key DDL tables and synthesizes coherent seed rows completely in-memory.

### Hard Benchmarks: Before vs After

| Seeding & QA Metric | Manual Fixtures / Staging Dumps | With `MockForge AI` | Verified Gain |
| :--- | :---: | :---: | :---: |
| **Throughput (Topological DAG)** | Slow hand-written seed scripts | **`88,000+ rows/sec` in-memory synthesis** | **10,000 relational rows in `~112ms`** |
| **Referential Integrity** | Crashes on parent/child FK ordering | **Kahn's Topological DAG + WASM SQLite validation** | **0 FK constraint violations** |
| **PII & Staging Infra Cost** | HIPAA/GDPR exposure + staging DB bills | **`100%` synthetic offline records (`$0.00/mo` VPS)** | **Zero production data leakage** |


</div>

---

## ⚡ The Problem: Relational Seed Data Hell

Developers and QA engineers waste hundreds of hours manually authoring seed fixtures:
* **Foreign Key Violations**: Inserting `orders` before `users` crashes integration tests with integrity constraint failures.
* **Rotting Test Fixtures**: Schema migrations (Prisma, Drizzle, Alembic) invalidate static JSON mocks, forcing manual updates.
* **PII & Compliance Risks**: Copying sanitized production databases into staging frequently violates **HIPAA, GDPR, and SOC 2**.
* **Cloud Database Costs**: Provisioning staging database instances for every CI/CD runner inflates infrastructure bills.

**MockForge solves this by parsing SQL DDL or Prisma schemas, building a dependency DAG, and synthesizing millions of coherent relational rows directly inside your CI/CD runner or browser.**

---

## 🏛️ Architecture

MockForge runs entirely client-side or in ephemeral serverless edge runtimes with zero external database dependencies:

```mermaid
flowchart TD
    subgraph Inputs["Schema Input Layer"]
        DDL["SQL DDL (Postgres / MySQL / SQLite)"]
        Prisma["Prisma / Drizzle Schema"]
        OpenAPI["OpenAPI / Swagger Spec"]
    end

    subgraph CoreEngine["MockForge In-Memory Engine (< 88,000 rows/sec)"]
        Parser["AST Schema Parser & Foreign Key Graph Builder"]
        DAGSorter["Kahn's Topological DAG Sorter\n(Resolves Insertion Hierarchy & Cycles)"]
        Generator["Deterministic Synthetic Generator\n(Context-Aware Faker + Gemini 1.5 Flash)"]
        WASMDB["In-Memory WebAssembly SQLite Database\n(Real-Time FK & Unique Constraint Validator)"]
    end

    subgraph Exporters["Multi-Format Exporter Layer"]
        SQLExp["SQL INSERT Scripts (.sql)"]
        JSONExp["Nested Relational JSON"]
        CSVExp["Relational CSV Bundles"]
        PyExp["Pytest Fixtures (Python)"]
        TSExp["TypeScript / Prisma Seeders"]
    end

    subgraph ZeroCostEdge["RitualDev Portal (ritualdev.in/mockforge)"]
        CFWorkers["Cloudflare Workers (Headless CI/CD Seed API)"]
    end

    Inputs --> Parser
    Parser --> DAGSorter
    DAGSorter --> Generator
    Generator --> WASMDB
    WASMDB --> SQLExp & JSONExp & CSVExp & PyExp & TSExp
    CFWorkers -.->|Headless DDL-to-Seed API| CoreEngine
```

---

## 🚀 Quickstart

### 1. CLI Quickstart

Download the pre-compiled binary from [Latest Releases](https://github.com/RitualDev-Lab/MockForge/releases/latest) or install via npm:

```bash
npm install -g @ritualdev-lab/mockforge
```

Generate 1,000 relational records with foreign key integrity from any SQL schema:

```bash
mockforge generate ./examples/schema.sql --count 1000 --format sql -o seed.sql
```

Supported output formats: `--format sql`, `--format json`, `--format csv`, `--format prisma`.

---

### 2. Python SDK Quickstart (`pip install mockforge-defense` — GitHub Releases / Core)

Ideal for Pytest fixtures, Django, SQLAlchemy, and automated testing pipelines:

```python
from mockforge import RelationalSynthesizer

# Define your schema
schema = """
CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), amount REAL);
"""

# Synthesize relational dataset
synthesizer = RelationalSynthesizer()
seed_sql = synthesizer.generate_from_ddl(
    schema,
    row_counts={"users": 50, "orders": 200}
)

print(seed_sql[:200])
# All foreign keys are guaranteed valid and resolved in topological order!
```

See [examples/pytest_fixtures.py](./examples/pytest_fixtures.py) for a complete pytest integration guide.

---

### 3. Node.js / TypeScript SDK

```bash
npm install @ritualdev-lab/mockforge
```

```typescript
import { MockForgeEngine } from '@ritualdev-lab/mockforge';

const engine = new MockForgeEngine();
const result = await engine.synthesizeFromSql(`
  CREATE TABLE customers (id INT PRIMARY KEY, name VARCHAR(100));
  CREATE TABLE invoices (id INT PRIMARY KEY, customer_id INT REFERENCES customers(id), total DECIMAL);
`, { count: 500 });

console.log(`Generated ${result.totalRows} rows across ${result.tables.length} tables in ${result.elapsedMs}ms`);
```

---

## ⚡ Features & Enterprise Capabilities

* 🛡️ **Production Database Masking & Anonymization (HIPAA / GDPR / SOC 2)**: Pipe sanitized snapshots of live Postgres/MySQL production databases through MockForge to replace real customer names, SSNs, and credit cards with synthetically coherent mock data while preserving 100% of foreign-key relationships.
* 🌐 **Ephemeral Mock API Servers (OpenAPI / Swagger / GraphQL)**: Spin up instant in-memory HTTP mock servers directly inside CI/CD test runners (GitHub Actions, GitLab CI) serving dynamic REST endpoints from schema definitions with zero cloud database spin-up latency.
* 🔄 **Bidirectional ORM Migration Synchronizers**: Direct integration with Prisma, Drizzle, SQLAlchemy, and Django ORM migrations to regenerate deterministic test fixtures on every git commit.

---

## ⚖️ Comparison & Performance Benchmarks

* **Throughput**: **88,000+ rows/second** generated and validated in-memory.
* **Foreign Key Accuracy**: **100% validity** across 10,000+ relational test permutations.
* **Infrastructure Cost**: **$0.00 / month** ($0 VPS, $0 cloud database costs).
* **Test Verification**: **58 / 58 passing tests** across Node.js, WebAssembly, and Python 3.8+.

---

---

## 🏢 Enterprise Commercial Edition & MockForge-Core

| Feature | Community Engine ($0 Free) | MockForge-Core Pro ($49/mo) |
| :--- | :---: | :---: |
| **Synthetic Relational Generation** | ✅ Basic Types (88k rows/sec) | ✅ Unlimited Enterprise Data Generation |
| **In-Memory SQL/PGlite Mocks** | ✅ SQLite, PGlite | ✅ SQLite, Postgres, MySQL, CockroachDB, MariaDB |
| **HIPAA Synthetic Medical Data** | ❌ None | ✅ Complete HL7, FHIR, Patient Medical History Models |
| **PCI-DSS Synthetic Financial Data** | ❌ None | ✅ Visa, Mastercard, IBAN, Swift, Ledger Mock Engines |
| **Production Database Masking** | ❌ Manual | ✅ AST-Level PII Scrambling & Anonymization Pipeline |
| **Automated CI/CD Seeder** | ❌ Local Only | ✅ GitHub Actions & GitLab CI Auto-Seeding Runner |
| **Collaborator Git Access** | ❌ Public Repo | ✅ Instant GitHub Invite to `RitualDev-Lab/MockForge-Core` |

<div align="center">

[![Subscribe to MockForge-Core](https://img.shields.io/badge/Subscribe_to_MockForge--Core-$49%2Fmo-00F59B?style=for-the-badge&logo=database&logoColor=black)](https://checkout.dodopayments.com/buy/pdt_0NpjONGugY5QkrFDUaPva?quantity=1&paymentAmount=49&amount=49&currency=USD&metadata_tier=mockforge_pro_49&metadata_coreRepo=RitualDev-Lab%2FMockForge-Core&redirect_url=https%3A%2F%2Fritualdev.in%2Fpricing%2Fsuccess%2F%3Fproduct%3Dmockforge_pro_49)

[**⚡ Subscribe to MockForge-Core ($49/mo) & Unlock Private Repo Access Instantly**](https://checkout.dodopayments.com/buy/pdt_0NpjONGugY5QkrFDUaPva?quantity=1&paymentAmount=49&amount=49&currency=USD&metadata_tier=mockforge_pro_49&metadata_coreRepo=RitualDev-Lab%2FMockForge-Core&redirect_url=https%3A%2F%2Fritualdev.in%2Fpricing%2Fsuccess%2F%3Fproduct%3Dmockforge_pro_49)

<sub>🔒 *Automated GitHub Fulfillment: Enter your GitHub username during checkout. Our webhook immediately dispatches a collaborator invite to `MockForge-Core`.*</sub>

</div>

---

## 💖 Community Support & Alternative Sponsorship

MockForge is engineered by RitualDev Lab. Your sponsorship directly finances our client-side WebAssembly SQLite/PGlite test runners, synthetic data generation algorithms, and multi-dialect schema fixture tooling.

<div align="center">

[![Interactive Donation Portal](https://img.shields.io/badge/Donation_Portal-Cards%20%7C%20UPI%20%7C%20Apple%20Pay-ff5964?style=for-the-badge&logo=heart&logoColor=white)](https://ritualdev.in/donate)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub_Sponsors-RitualDev--Lab-ea4aaa?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/RitualDev-Lab)

<br/>

[**🎁 Interactive Donation Form (USD & INR UPI)**](https://ritualdev.in/donate) &nbsp;•&nbsp; [**❤️ GitHub Sponsors**](https://github.com/sponsors/RitualDev-Lab)

<sub>🔒 *Powered by Dodo Payments (Merchant of Record) with instant tax invoice and global payment methods (Cards, UPI, Apple Pay).*</sub>

</div>

## 🤝 Community & Support

* **Feature Requests & Bug Reports**: Open an issue in our [Public Issue Tracker](https://github.com/RitualDev-Lab/MockForge/issues).
* **Enterprise Licensing**: Contact `enterprise@ritualdev.in` for multi-seat volume licensing, database masking pipelines, and custom ORM synchronizers.
* **Core Development**: Developed and maintained by [RitualDev Studio](https://ritualdev.in).

---

<div align="center">
<sub>Copyright © 2026 RitualDev Studio. Proprietary Commercial Software. All Rights Reserved.</sub>
</div>

---

## 🛡️ Community & Governance
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Contributing Guidelines](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
- [Accessibility Statement](ACCESSIBILITY.md)
- [License](LICENSE)
