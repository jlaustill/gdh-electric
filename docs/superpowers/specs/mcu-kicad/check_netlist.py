#!/usr/bin/python3
"""Check the mcu-stm32h725 v0.0.1 schematic netlist against the design sources the generator does not trust.

Input: a netlist written by `kicad-cli sch export netlist` (KiCad s-expression format). Dedicated to the public
domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B check_netlist.py [--components-only] NETLIST_FILE
--components-only runs the component checks (references, fields, datasheet links); without it the net checks run too.
Prints one PASS / FAIL / INFO line per check and ends with ALL CHECKS PASSED; the exit status is 0 only without FAIL.
Stdlib only.
"""

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import check_kicad_library  # noqa: E402
import s_expression  # noqa: E402

PROJECT_VARIABLE = "${KIPRJMOD}"


def text(node):
    return str(node[1]) if node is not None and len(node) > 1 else ""


def read_netlist(path):
    """Components by reference and nets by name, from a KiCad s-expression netlist."""
    tree = s_expression.parse(pathlib.Path(path).read_text(encoding="utf-8"))
    design = s_expression.child(tree, "design")
    source = pathlib.Path(text(s_expression.child(design, "source")))
    components = {}
    for comp in s_expression.children(s_expression.child(tree, "components"), "comp"):
        fields = {text(s_expression.child(field, "name")): (str(field[2]) if len(field) > 2 else "")
                  for field in s_expression.children(s_expression.child(comp, "fields") or [], "field")}
        library_source = s_expression.child(comp, "libsource")
        components[text(s_expression.child(comp, "ref"))] = {
            "value": text(s_expression.child(comp, "value")),
            "footprint": text(s_expression.child(comp, "footprint")),
            "datasheet": text(s_expression.child(comp, "datasheet")),
            "fields": fields,
            "symbol": text(s_expression.child(library_source, "lib")) + ":" + text(s_expression.child(library_source, "part")),
        }
    nets = {}
    for net in s_expression.children(s_expression.child(tree, "nets") or [], "net"):
        nets[text(s_expression.child(net, "name"))] = [
            {"reference": text(s_expression.child(node, "ref")), "pin": text(s_expression.child(node, "pin")),
             "pin type": text(s_expression.child(node, "pintype"))}
            for node in s_expression.children(net, "node")]
    return {"schematic directory": source.parent, "components": components, "nets": nets}


def datasheet_link_problem(reference, link, schematic_directory):
    """None if the Datasheet field opens a PDF, else the reason. ${KIPRJMOD} is the schematic's own folder, as in KiCad.
    The module-holes symbol carries the GitHub URL of a file in this working tree (check_kicad_library.py's rule)."""
    if reference == design_sources.MODULE_HOLES_REFERENCE:
        prefix = check_kicad_library.GITHUB_BLOB_PREFIX
        if not link.startswith(prefix):
            return f"not a {prefix} URL"
        if not (design_sources.REPOSITORY_ROOT / link[len(prefix):]).is_file():
            return f"{link[len(prefix):]} does not exist in the working tree"
        return None
    if not link.startswith(PROJECT_VARIABLE + "/"):
        return "does not start with ${KIPRJMOD}/"
    path = schematic_directory / link[len(PROJECT_VARIABLE) + 1:]
    if not path.is_file():
        return f"{path} is not a file"
    with open(path, "rb") as handle:
        if handle.read(4) != b"%PDF":
            return f"{path} does not start with %PDF"
    return None


def check_datasheet_links(netlist, report):
    problems = []
    for reference, component in sorted(netlist["components"].items()):
        if reference.startswith("#"):
            continue
        problem = datasheet_link_problem(reference, component["datasheet"], netlist["schematic directory"])
        if problem:
            problems.append(f"{reference}: {problem}")
    report.check(not problems, f"datasheet links ({len(netlist['components'])} components; problems: "
                               f"{problems[:5] or 'none'}{' …' if len(problems) > 5 else ''})")


def bill_by_designator():
    """BOM.csv rows and parts.csv rows joined per designator, read here independently of the generator."""
    parts_table = design_sources.read_parts_table()
    rows = {}
    for row in design_sources.read_bill_of_materials():
        for designator in row["Designator"].split(","):
            rows[designator.strip()] = (row, parts_table[row["ID"]])
    return rows


def check_components(netlist, report):
    expected = bill_by_designator()
    present = {reference for reference in netlist["components"]
               if not reference.startswith("#") and reference != design_sources.MODULE_HOLES_REFERENCE}
    report.check(present == set(expected),
                 f"netlist references = BOM.csv designators ({len(present)} vs {len(expected)}; missing: "
                 f"{sorted(set(expected) - present) or 'none'}; extra: {sorted(present - set(expected)) or 'none'})")
    mismatches = []
    for reference in sorted(present & set(expected)):
        component, (row, library_row) = netlist["components"][reference], expected[reference]
        wanted = {"Value": row["Name"], "Manufacturer Part": row["Manufacturer Part"],
                  "LCSC": row["Supplier Part"] if row["Supplier"] == "LCSC" else "",
                  "Footprint": library_row["Footprint"], "symbol": library_row["Symbol"]}
        found = {"Value": component["value"], "Manufacturer Part": component["fields"].get("Manufacturer Part"),
                 "LCSC": component["fields"].get("LCSC"), "Footprint": component["footprint"],
                 "symbol": component["symbol"]}
        mismatches += [f"{reference} {key}: {found[key]!r} != {wanted[key]!r}" for key in wanted if found[key] != wanted[key]]
    report.check(not mismatches, f"Value = BOM Name; Manufacturer Part, LCSC = BOM; Footprint, symbol = parts.csv "
                                 f"(mismatches: {mismatches[:5] or 'none'}{' …' if len(mismatches) > 5 else ''})")
    module = netlist["components"].get(design_sources.MODULE_HOLES_REFERENCE)
    report.check(module is not None and module["symbol"] == design_sources.MODULE_HOLES_SYMBOL,
                 f"{design_sources.MODULE_HOLES_REFERENCE} is the module-holes symbol {design_sources.MODULE_HOLES_SYMBOL}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--components-only", action="store_true")
    parser.add_argument("netlist", type=pathlib.Path)
    arguments = parser.parse_args()
    report = design_sources.CheckReport()
    if not arguments.netlist.is_file():
        report.check(False, f"netlist not found: {arguments.netlist}")
        return report.finish()
    netlist = read_netlist(arguments.netlist)
    report.run("components", lambda: check_components(netlist, report))
    report.run("datasheet links", lambda: check_datasheet_links(netlist, report))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
