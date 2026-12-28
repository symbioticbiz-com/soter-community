# SOTER Community (`soter-community`)

**SOTER (Symbiotic Ontology Transfigurations Enterprise Runtime)** — Community Edition (Apache-2.0).

SOTER is a text-first, deterministic ontological modeling platform for enterprise architectures and business processes. Instead of drawing disconnected diagrams by hand, you describe your organization in **Logos** (`.model` files built from **Subject–Verb–Object** triads) and let SOTER deterministically validate business logic, accountability, and structural integrity.

* **Live Zero-Install Web Playground:** <https://soter.symbioticbiz.com>
* **License:** [Apache License 2.0](LICENSE)
* **Current Release:** `v1.0.0` (see [CHANGELOG.md](CHANGELOG.md))

## 1. Project Classification

* **Group:** `community`
* **Repository:** `symbioticbiz-com/soter-community`
* **Maturity class:** Open-source Community Edition (`Apache-2.0`)
* **Release channel:** single production SemVer tag (`vX.Y.Z`)

## 2. What Is Included in SOTER v1.0 Community

* **`logos/`** — deterministic Logos DSL parser (Lark), strict syntax linter, ontological `BusinessLinter`, and FastAPI WebAPI (`/v1/health`, `/v1/parse`, `/v1/lint`, `/v1/validate`).
* **`cli/`** — thin zero-dependency `soter-cli` client producing offline JSON and self-contained HTML audit reports.
* **`gateway/` & `docker-compose.yml`** — hardened, air-gapped Docker stack (`read_only: true`, `cap_drop: ALL`, internal network with zero outbound internet access).
* **`web/`** — zero-install interactive Web Playground (live `.model` editor, instant `/api/logos/v1/validate`, 7-level parafractal loader, defect inspector).
* **`examples/`** — 7-level parafractal B2B Production & Logistics / ERP benchmark suite ($3^1 = 3 \dots 3^7 = 2\,187$ SVO elements) plus `flawed_demo.model`.

## 3. Quick Start

### 3.1. Option A — Zero-Install Web Playground

Open <https://soter.symbioticbiz.com> in your browser, pick any of the 7 parafractal levels (`3` to `2,187` elements) or the flawed process demo, edit the `.model`, and click **Validate**.

### 3.2. Option B — Self-Hosted Air-Gapped Docker Stack

```bash
git clone https://github.com/symbioticbiz-com/soter-community.git
cd soter-community
docker compose up --build -d
```

Then open `http://127.0.0.1:8080/` for the Web Playground or verify the API directly:

```bash
curl -s http://127.0.0.1:8080/api/logos/v1/health
```

### 3.3. Option C — Local `soter-cli` Audit

```bash
pip install -e ./cli
soter-cli audit examples/level7_2187.model --endpoint http://127.0.0.1:8080/api/logos
soter-cli audit examples/flawed_demo.model --endpoint http://127.0.0.1:8080/api/logos --html report.html
```

See [docs/Quickstart.md](docs/Quickstart.md) for a full walkthrough.

## 4. 7-Level Parafractal Examples ($3^1 \dots 3^7$ SVO)

Every level scales cleanly by a factor of 3 from a single operational cell to a global multi-division holding, demonstrating deterministic linear-time validation:

| Level | File | Scale | Elements | SVO Triads | Organizational Scope |
| :---: | :--- | :---: | :---: | :---: | :--- |
| 1 | `examples/level1_3.model` | $3^1$ | 3 | 1 | Single Production Cell |
| 2 | `examples/level2_9.model` | $3^2$ | 9 | 3 | Production Line (3 cells) |
| 3 | `examples/level3_27.model` | $3^3$ | 27 | 9 | Factory Department (3 lines) |
| 4 | `examples/level4_81.model` | $3^4$ | 81 | 27 | Manufacturing Plant (3 departments) |
| 5 | `examples/level5_243.model` | $3^5$ | 243 | 81 | Regional Operations (3 plants) |
| 6 | `examples/level6_729.model` | $3^6$ | 729 | 243 | National Division (3 regions) |
| 7 | `examples/level7_2187.model` | $3^7$ | 2,187 | 729 | Global Holding (3 divisions) |
| Demo | `examples/flawed_demo.model` | — | 3 | 1 | Deliberate ontological defects (3 violations) |

See [docs/Parafractal_Examples.md](docs/Parafractal_Examples.md) for details and regeneration instructions.

## 5. Roadmap & Open Core Boundary

| Release | Scope | Availability |
| :--- | :--- | :--- |
| **SOTER v1.0** | `.model` (Logos engine + Docker umbrella + `soter-cli` + Web Playground + $3^1 \dots 3^7$ examples) | Open Source (`Apache-2.0`) |
| **SOTER v1.5** | `.fact` files — confronting `.model` architecture with operational event files without an external ledger | Open Source (`Apache-2.0`) |
| **SOTER v2.0** | `Mnesis` — persistent cryptographic fact memory (AOHCL port) | Open Core / Enterprise |
| **Enterprise Converters** | Automated ingestion converters (`.bpmn`, `.puml`, `.xmi` → `.model` and `SQL` → `.fact`) | Commercial (SaaS + On-Premise) |

For commercial licensing, enterprise converters, or on-premise deployment support, visit <https://symbioticbiz.com>.
