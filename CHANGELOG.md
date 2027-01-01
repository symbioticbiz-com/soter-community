# Changelog

All notable changes to `soter-community` are documented in this file.

## [1.0.11] - 2027-01-01

### Changed

* Synchronized the `.model` example in `docs/Quickstart.md` with canonical `Strict lint` syntax (bare `element` headers and explicit Object `category: "memory"`).

## [1.0.10] - 2026-12-31

### Changed

* Updated parafractal example generator (`scripts/generate_parafractal_examples.py`) and regenerated `examples/level1_3.model` .. `examples/level7_2187.model` with explicit Object `category` (`memory`/`matter`) and canonical bare `element` headers so all 7 levels pass both normal and `Strict lint` modes with 0 errors and 0 warnings.
* Extended `tests/test_community_examples.py` to verify both `strict=False` and `strict=True` modes and assert that diagnostic messages never expose raw `lint_*` i18n keys.

## [1.0.9] - 2026-12-31

### Changed

* Updated Web Playground topbar and footer (`web/index.html`, `web/style.css`): renamed `Docs` to `Documentation` in topbar, removed redundant `SymbioticBiz.com` footer link, and linked the copyright notice (`© <year> SOTER · Symbiotic Business Solutions`) to `https://symbioticbiz.com` with hover-only underline.

## [1.0.8] - 2026-12-31

### Fixed

* Added `[tool.setuptools.package-data]` (`i18n/*.json`) to `logos/pyproject.toml` so wheel installs include `logos/i18n/en.json` and `logos/i18n/pl.json`.

## [1.0.7] - 2026-12-31

### Added

* Added `Docs` link (`/docs/public/SpecPublicIndex.md`) to the Web Playground topbar and footer.

## [1.0.6] - 2026-12-31

### Changed

* Replaced gradient PNG SBS logos in `web/` with exact vector flat-Navy (`#003153`) and white mono SVGs (`sbs-logo-navy.svg`, `sbs-logo-white.svg`).

## [1.0.5] - 2026-12-29

### Changed

* Replaced `"Symbiotic BS"` with `"SymbioticBiz.com"`, added dynamic copyright year, renamed navbar link to `Community` and footer link to `GitHub`, and added SBS color logo in navbar (`sbs-logo-blue.png`) and mono logo in footer (`sbs-logo-bw.png`).

## [1.0.4] - 2026-12-29

### Changed

* Aligned Web Playground (`web/index.html`, `web/style.css`) with the canonical SOTER Navy (`#0b1f3b`, Carbon g100) visual identity and official `soter_sygnet_dark.svg` logo.

## [1.0.3] - 2026-12-28

### Changed

* Switched `web/index.html` asset references to relative paths (`./style.css`, `./app.js`) so the Web Playground works identically both at `/` and mounted under `/playground/`.

## [1.0.2] - 2026-12-28

### Changed

* Updated canonical repository links in `README.md` and `web/index.html` to `https://github.com/symbioticbiz-com/soter-community`.

## [1.0.1] - 2026-12-28

### Fixed

* Removed missing `README.md` and `LICENSE` from `logos/Dockerfile` `COPY` instruction so `docker compose up --build` succeeds cleanly out of the box.

## [1.0.0] - 2026-12-28

### Added

* Initial public **SOTER v1.0 Community** release under the **Apache-2.0** license.
* Bundled Logos ontological DSL compiler, strict syntax linter, `BusinessLinter`, and FastAPI WebAPI (`logos/`).
* Bundled zero-dependency `soter-cli` thin client (`cli/`).
* Hardened air-gapped Docker Compose stack (`docker-compose.yml`, `gateway/nginx.conf`).
* Zero-install interactive Web Playground (`web/`) wired to `/api/logos/v1/validate`.
* 7-level parafractal B2B Production & Logistics / ERP examples (`examples/level1_3.model` through `examples/level7_2187.model`, $3^1 = 3 \dots 3^7 = 2\,187$ SVO elements) plus `examples/flawed_demo.model` and deterministic generator `scripts/generate_parafractal_examples.py`.
* Documentation ([docs/Quickstart.md](docs/Quickstart.md), [docs/Parafractal_Examples.md](docs/Parafractal_Examples.md)) and automated verification suite (`tests/test_community_examples.py`).
