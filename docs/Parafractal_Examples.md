# 7-Level Parafractal Examples ($3^1 \dots 3^7$ SVO)

SOTER models organizations as **parafractal** structures: the same atomic **Subject–Action–Object** triad repeats across every organizational tier, from a single production cell to a global multi-division holding.

## 1. Hierarchy of the 7 Levels

Each level multiplies the previous level by **3** along a new organizational dimension in the **B2B Production & Logistics / ERP** domain:

| Level | File | Formula | Elements | SVO Triads | Nesting Dimensions |
| :---: | :--- | :---: | :---: | :---: | :--- |
| 1 | `examples/level1_3.model` | $3^1$ | 3 | 1 | 1 Cell (`Plan`) |
| 2 | `examples/level2_9.model` | $3^2$ | 9 | 3 | 3 Cells (`Plan`, `Make`, `Check`) |
| 3 | `examples/level3_27.model` | $3^3$ | 27 | 9 | 3 Lines × 3 Cells |
| 4 | `examples/level4_81.model` | $3^4$ | 81 | 27 | 3 Departments × 3 Lines × 3 Cells |
| 5 | `examples/level5_243.model` | $3^5$ | 243 | 81 | 3 Plants × 3 Departments × 3 Lines × 3 Cells |
| 6 | `examples/level6_729.model` | $3^6$ | 729 | 243 | 3 Regions × 3 Plants × 3 Departments × 3 Lines × 3 Cells |
| 7 | `examples/level7_2187.model` | $3^7$ | 2,187 | 729 | 3 Divisions × 3 Regions × 3 Plants × 3 Departments × 3 Lines × 3 Cells |

## 2. Flawed Process Demo

`examples/flawed_demo.model` deliberately introduces 3 ontological violations:

1. An `Object` (`UnverifiedInvoice`) assigned as the `performer` of an `Action`.
2. A circular no-op transformation (`in: same` and `out: same`).
3. An orphan `Action` (`GhostShipment`) without an accountable `Subject` performer.

Running `/v1/validate` or `soter-cli audit` on this file returns `valid: false` with all 3 violations enumerated deterministically.

## 3. Deterministic Regeneration

All 8 files and `examples/manifest.json` are generated deterministically by:

```bash
python3 scripts/generate_parafractal_examples.py
```
