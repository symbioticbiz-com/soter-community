# SOTER Community Quickstart

This guide walks you through running your first deterministic ontological validation with **SOTER v1.0 Community**.

## 1. Anatomy of a `.model` File

Every SOTER model starts with `soter v1` and declares **SVO (Subject–Verb–Object)** triads:

```text
soter v1

element Cell1Planner
    class: "Subject"
    type: "Subject"
    name: Cell1Planner
    title: "Production Planner (Planning Cell)"

element Cell1WorkOrder
    class: "Object"
    type: "Object"
    name: Cell1WorkOrder
    title: "Production Work Order (Planning Cell)"

element Cell1ScheduleOrder
    class: "Action"
    type: "Action"
    name: Cell1ScheduleOrder
    title: "Schedules production work order for execution"
    performer: Cell1Planner
    in: Cell1WorkOrder
    out: Cell1WorkOrder
```

An `Action` must have a valid `Subject` as its `performer` and must perform a real transformation (`in` / `out`). Violations such as assigning an `Object` as a performer, omitting the performer, or creating circular `in: same / out: same` loops are rejected deterministically.

## 2. Running Locally with Docker Compose

1. Start the air-gapped stack:

   ```bash
   docker compose up --build -d
   ```

2. Open the interactive Web Playground at `http://127.0.0.1:8080/`.
3. Check the API health endpoint:

   ```bash
   curl -s http://127.0.0.1:8080/api/logos/v1/health
   ```

## 3. Running Validation via `curl`

```bash
curl -s -X POST http://127.0.0.1:8080/api/logos/v1/validate \
  -H "Content-Type: application/json" \
  -d "$(python3 -c 'import json, pathlib; print(json.dumps({"filename": "level1_3.model", "source": pathlib.Path("examples/level1_3.model").read_text()}))')"
```

## 4. Running Validation via `soter-cli`

```bash
pip install -e ./cli
soter-cli audit examples/level3_27.model --endpoint http://127.0.0.1:8080/api/logos
soter-cli audit examples/flawed_demo.model --endpoint http://127.0.0.1:8080/api/logos --html report.html
```

## 5. Running the Automated Test Suite

```bash
pytest -q tests/test_community_examples.py
```
