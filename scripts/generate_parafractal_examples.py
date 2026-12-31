#!/usr/bin/env python3
"""Generate the 7-level parafractal B2B Production & Logistics / ERP SOTER examples.

Parafractal scaling (3^1 .. 3^7 elements):
  Level 1: 3^1 =     3 elements (  1 SVO triad)  — Single Production Cell
  Level 2: 3^2 =     9 elements (  3 SVO triads) — Production Line (3 cells)
  Level 3: 3^3 =    27 elements (  9 SVO triads) — Factory Department (3 lines)
  Level 4: 3^4 =    81 elements ( 27 SVO triads) — Manufacturing Plant (3 departments)
  Level 5: 3^5 =   243 elements ( 81 SVO triads) — Regional Operations (3 plants)
  Level 6: 3^6 =   729 elements (243 SVO triads) — National Division (3 regions)
  Level 7: 3^7 = 2,187 elements (729 SVO triads) — Global Holding (3 divisions)

Plus `flawed_demo.model` demonstrating deterministic ontological defect detection.
"""
from __future__ import annotations

import itertools
import json
import pathlib
from dataclasses import asdict, dataclass

EXAMPLES_DIR = pathlib.Path(__file__).resolve().parents[1] / "examples"

# 6 branching dimensions (3 branches each -> 3^6 = 729 SVO triads -> 729 * 3 = 2,187 elements)
# Ordered from finest (Level 2) to coarsest (Level 7) so each level cleanly nests the previous one.
TIERS: list[tuple[str, tuple[tuple[str, str], tuple[str, str], tuple[str, str]]]] = [
    (
        "Cell",
        (
            ("Plan", "Planning Cell"),
            ("Make", "Assembly Cell"),
            ("Check", "Quality Cell"),
        ),
    ),
    (
        "Line",
        (
            ("Mach", "Machining Line"),
            ("Assy", "Assembly Line"),
            ("Pack", "Packaging Line"),
        ),
    ),
    (
        "Department",
        (
            ("Proc", "Procurement Department"),
            ("Prod", "Production Department"),
            ("Dist", "Distribution Department"),
        ),
    ),
    (
        "Plant",
        (
            ("North", "North Plant"),
            ("Central", "Central Plant"),
            ("South", "South Plant"),
        ),
    ),
    (
        "Region",
        (
            ("West", "West Region"),
            ("Mid", "Central Region"),
            ("East", "East Region"),
        ),
    ),
    (
        "Division",
        (
            ("Ind", "Industrial Division"),
            ("Log", "Logistics Division"),
            ("Eng", "Energy Division"),
        ),
    ),
]

CELL_TEMPLATES: dict[str, tuple[str, str, str, str, str, str, str]] = {
    "Plan": (
        "Planner",
        "Production Planner",
        "WorkOrder",
        "Production Work Order",
        "memory",
        "ScheduleOrder",
        "Schedules production work order for execution",
    ),
    "Make": (
        "Operator",
        "Line Operator",
        "AssemblyBatch",
        "Manufactured Assembly Batch",
        "matter",
        "AssembleBatch",
        "Executes assembly transformation on production batch",
    ),
    "Check": (
        "Inspector",
        "Quality Inspector",
        "QualityCert",
        "Quality Inspection Certificate",
        "memory",
        "VerifyBatch",
        "Verifies batch compliance and issues quality certificate",
    ),
}

LEVEL_META: list[tuple[int, str, str, str]] = [
    (1, "level1_3.model", "Level 1 — Single Production Cell (3 SVO elements)", "1 SVO triad (3^1 = 3 elements): atomic planning transformation."),
    (2, "level2_9.model", "Level 2 — Production Line (9 elements)", "3 SVO triads (3^2 = 9 elements): Planning, Assembly, and Quality cells."),
    (3, "level3_27.model", "Level 3 — Factory Department (27 elements)", "9 SVO triads (3^3 = 27 elements): 3 production lines × 3 cells."),
    (4, "level4_81.model", "Level 4 — Manufacturing Plant (81 elements)", "27 SVO triads (3^4 = 81 elements): 3 departments × 3 lines × 3 cells."),
    (5, "level5_243.model", "Level 5 — Regional Operations (243 elements)", "81 SVO triads (3^5 = 243 elements): 3 plants across regional operations."),
    (6, "level6_729.model", "Level 6 — National Division (729 elements)", "243 SVO triads (3^6 = 729 elements): 3 regions across a national division."),
    (7, "level7_2187.model", "Level 7 — Global Holding (2,187 elements)", "729 SVO triads (3^7 = 2,187 elements): full 7-level parafractal enterprise."),
]


@dataclass(frozen=True)
class ExampleDescriptor:
    id: str
    level: int
    filename: str
    title: str
    description: str
    expected_elements: int
    expected_triads: int
    expected_valid: bool


def render_level(level: int) -> str:
    """Render a deterministic parafractal .model with exactly 3^level elements."""
    assert 1 <= level <= 7
    _, filename, title, desc = LEVEL_META[level - 1]
    expected_elements = 3**level
    expected_triads = 3 ** (level - 1)

    lines: list[str] = [
        "soter v1",
        f"# {title}",
        f"# {desc}",
        f"# Parafractal scale: 3^{level} = {expected_elements} elements ({expected_triads} SVO triads)",
        "",
    ]

    if level == 1:
        combos: list[tuple[tuple[str, str], ...]] = [(("Plan", "Planning Cell"),)]
    else:
        # Take the first (level - 1) tiers in coarse-to-fine order for natural reading
        active_tiers = list(reversed(TIERS[: level - 1]))
        combos = list(itertools.product(*(branches for _, branches in active_tiers)))

    for combo in combos:
        cell_code = combo[-1][0]
        subj_base, subj_label, obj_base, obj_label, obj_category, act_base, act_label = CELL_TEMPLATES[cell_code]
        prefix = "".join(code for code, _ in combo) if level > 1 else "Cell1"
        scope_label = " / ".join(label for _, label in combo)

        subj_id = f"{prefix}{subj_base}"
        obj_id = f"{prefix}{obj_base}"
        act_id = f"{prefix}{act_base}"

        lines.extend(
            [
                "element",
                '    class: "Subject"',
                '    type: "Subject"',
                f"    name: {subj_id}",
                f'    title: "{subj_label} ({scope_label})"',
                "",
                "element",
                '    class: "Object"',
                '    type: "Object"',
                f'    category: "{obj_category}"',
                f"    name: {obj_id}",
                f'    title: "{obj_label} ({scope_label})"',
                "",
                "element",
                '    class: "Action"',
                '    type: "Action"',
                f"    name: {act_id}",
                f'    title: "{act_label} ({scope_label})"',
                f"    performer: {subj_id}",
                f"    in: {obj_id}",
                f"    out: {obj_id}",
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def render_flawed_demo() -> str:
    return (
        "soter v1\n"
        "# Flawed ERP Process Demo — Deliberate Ontological Violations\n"
        "# Demonstrates SOTER Logos catching:\n"
        "#   1. Invalid performer type (Object acting as Subject)\n"
        "#   2. Circular no-op transformation (in: same / out: same)\n"
        "#   3. Orphan action with missing performer\n"
        "\n"
        "element UnverifiedInvoice\n"
        '    class: "Object"\n'
        '    type: "Object"\n'
        "    name: UnverifiedInvoice\n"
        '    title: "Supplier invoice awaiting approval"\n'
        "\n"
        "element SelfApprovingInvoice\n"
        '    class: "Action"\n'
        '    type: "Action"\n'
        "    name: SelfApprovingInvoice\n"
        '    title: "Defective step: Object performs an Action on itself"\n'
        "    performer: UnverifiedInvoice\n"
        "    in: same\n"
        "    out: same\n"
        "\n"
        "element GhostShipment\n"
        '    class: "Action"\n'
        '    type: "Action"\n'
        "    name: GhostShipment\n"
        '    title: "Defective step: Action with no accountable Subject performer"\n'
        "    in: UnverifiedInvoice\n"
        "    out: UnverifiedInvoice\n"
    )


def main() -> int:
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[ExampleDescriptor] = []

    for level, filename, title, desc in LEVEL_META:
        content = render_level(level)
        (EXAMPLES_DIR / filename).write_text(content, encoding="utf-8")
        manifest.append(
            ExampleDescriptor(
                id=f"level{level}",
                level=level,
                filename=filename,
                title=title,
                description=desc,
                expected_elements=3**level,
                expected_triads=3 ** (level - 1),
                expected_valid=True,
            )
        )

    flawed_name = "flawed_demo.model"
    (EXAMPLES_DIR / flawed_name).write_text(render_flawed_demo(), encoding="utf-8")
    manifest.append(
        ExampleDescriptor(
            id="flawed",
            level=0,
            filename=flawed_name,
            title="Flawed Process Demo (Ontological Defects)",
            description="Deliberately broken ERP process (Object as performer, circular same->same, missing performer).",
            expected_elements=3,
            expected_triads=1,
            expected_valid=False,
        )
    )

    (EXAMPLES_DIR / "manifest.json").write_text(
        json.dumps([asdict(m) for m in manifest], indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {len(manifest)} examples in {EXAMPLES_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
