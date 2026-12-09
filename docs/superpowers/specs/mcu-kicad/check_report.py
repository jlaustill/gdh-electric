#!/usr/bin/python3
"""Check a KiCad ERC or DRC JSON report against kicad/check-waivers.csv.

Passes when every violation in the report matches a waiver row (same Check, Rule = the violation type, and Item a
substring of one of the violation's item descriptions) and every waiver row of that check matches at least one
violation, so a waiver cannot outlive what it excuses. Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B check_report.py --kind erc|drc REPORT.json
Reports come from `kicad-cli sch erc --severity-all --format json` and `kicad-cli pcb drc --severity-all --format json`.
Stdlib only.
"""

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402


def report_violations(report, kind):
    """Every violation in a kicad-cli JSON report: ERC per sheet; DRC violations, unconnected items and parity."""
    if kind == "erc":
        return [violation for sheet in report.get("sheets", []) for violation in sheet.get("violations", [])]
    return [violation for key in ("violations", "unconnected_items", "schematic_parity") for violation in report.get(key, [])]


def describe(violation):
    items = "; ".join(item.get("description", "") for item in violation.get("items", []))
    return f"{violation.get('type')} ({violation.get('severity')}): {violation.get('description')} [{items}]"


def waiver_matches(waiver, violation):
    return (waiver["Rule"] == violation.get("type")
            and any(waiver["Item"] in item.get("description", "") for item in violation.get("items", [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--kind", choices=design_sources.WAIVER_CHECKS, required=True)
    parser.add_argument("report", type=pathlib.Path)
    arguments = parser.parse_args()
    check = design_sources.CheckReport()
    if not arguments.report.is_file():
        check.check(False, f"report not found: {arguments.report}")
        return check.finish()
    violations = report_violations(json.loads(arguments.report.read_text(encoding="utf-8")), arguments.kind)
    waivers = design_sources.read_waivers(arguments.kind)
    unwaived = [describe(violation) for violation in violations if not any(waiver_matches(w, violation) for w in waivers)]
    check.check(not unwaived, f"{arguments.kind}: every violation has a waiver ({len(violations)} violations, "
                              f"{len(unwaived)} without a waiver{': ' + ' | '.join(unwaived[:5]) if unwaived else ''})")
    idle = [f"{waiver['Rule']} / {waiver['Item']}" for waiver in waivers
            if not any(waiver_matches(waiver, violation) for violation in violations)]
    check.check(not idle, f"{arguments.kind}: every waiver matches a violation ({len(waivers)} waivers; matching nothing: "
                          f"{idle or 'none'})")
    return check.finish()


if __name__ == "__main__":
    sys.exit(main())
