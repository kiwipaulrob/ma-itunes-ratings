"""Writing the plan's report files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .plan import Plan


def write_report(out_dir: str, plan: Plan) -> dict[str, str]:
    """Write report.json and conflicts.csv under ``out_dir``; return their paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "mode": plan.mode.value,
        "stats": plan.stats,
        "conflicts": [
            {
                "uri": conflict.uri,
                "name": conflict.name,
                "ma_stars": conflict.ma_stars,
                "itunes_stars": conflict.itunes_stars,
            }
            for conflict in plan.conflicts
        ],
        "changes": len(plan.changes),
    }
    json_path = out / "report.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    csv_path = out / "conflicts.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["uri", "name", "ma_stars", "itunes_stars"])
        for conflict in plan.conflicts:
            writer.writerow(
                [conflict.uri, conflict.name, conflict.ma_stars, conflict.itunes_stars]
            )
    return {"report": str(json_path), "conflicts": str(csv_path)}
