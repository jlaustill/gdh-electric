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
import itertools
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402  (also puts ../mcu-footprint on sys.path)
import check_kicad_library  # noqa: E402
import s_expression  # noqa: E402

PROJECT_VARIABLE = "${KIPRJMOD}"


def text(node):
    return str(node[1]) if node is not None and len(node) > 1 else ""


def export_netlist(schematic_path):
    """Export the schematic's netlist with kicad-cli into a temporary directory, and read it with read_netlist()."""
    with tempfile.TemporaryDirectory(prefix="gdh-netlist-") as scratch:
        path = pathlib.Path(scratch) / "export.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(path), str(schematic_path)],
                       check=True, capture_output=True)
        return read_netlist(path)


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
        sheet_path = s_expression.child(s_expression.child(comp, "sheetpath"), "tstamps")
        components[text(s_expression.child(comp, "ref"))] = {
            "value": text(s_expression.child(comp, "value")),
            "footprint": text(s_expression.child(comp, "footprint")),
            "datasheet": text(s_expression.child(comp, "datasheet")),
            "fields": fields,
            "symbol": text(s_expression.child(library_source, "lib")) + ":" + text(s_expression.child(library_source, "part")),
            # the sheet path ("/" for the root sheet) and the UUID of every unit, in the netlist's order
            "sheet path": text(sheet_path),
            "unit uuids": [str(item) for item in (s_expression.child(comp, "tstamps") or [])[1:]],
            # flags written as a property with no value: exclude_from_bom, dnp, exclude_from_board
            "flags": sorted(text(s_expression.child(item, "name")) for item in s_expression.children(comp, "property")
                            if s_expression.child(item, "value") is None),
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


# Hole nets that also reach parts on the module, so they hold more than their hole and their MCU pin:
HOLE_NETS_WITH_MODULE_PARTS = frozenset({
    "PA11", "PA12", "NRST", "BOOT0",  # footprint doc §3, "Broken out even though used on the module"
    "VREF+", "VBAT",  # footprint doc §8 notes: 47 Ω from VDDA fitted (B8); diode + resistor from VDD (B9)
    "GND", "3V3", "3V3_POWER_GOOD", "USB_LOW_CURRENT_MODE", "USB_POWER_GOOD", "USB_FAULT",
    "USB_CURRENT_MONITOR",  # footprint doc §8 rows with no LQFP144 pin
    "VIN", "RAIL_GND",  # the rail holes: power-path doc §2.2 "Series stacks", §2.5
})
UNCONNECTED_PREFIX = "unconnected-("


def pin_nets(netlist):
    """{(reference, pin number): net name} over every node in the netlist."""
    return {(node["reference"], node["pin"]): name for name, nodes in netlist["nets"].items() for node in nodes}


def is_unconnected(net):
    return net is None or net.startswith(UNCONNECTED_PREFIX)


def resolve_end(end, nets_by_pin, fixed_names):
    """The net a pin-tie end names: a fixed net name, a pin reference's net, or None for a node name."""
    if end.startswith(design_sources.NODE_PREFIX):
        return None
    if end in fixed_names:
        return end
    return nets_by_pin.get(design_sources.split_pin_reference(end))


def maximum_matching(candidates):
    """Kuhn's augmenting-path matching. candidates: {row: set of designators}. Returns {row: designator}."""
    owner = {}

    def augment(row, seen):
        for designator in sorted(candidates[row]):
            if designator in seen:
                continue
            seen.add(designator)
            if designator not in owner or augment(owner[designator], seen):
                owner[designator] = row
                return True
        return False

    for row in sorted(candidates):
        augment(row, set())
    return {row: designator for designator, row in owner.items()}


def part_between_problems(rows, nets_by_pin):
    """Find one assignment of designators to part_between rows (and of nets to node names) under which every row holds.
    Returns the problems of the best assignment found: [] when every row holds."""
    fixed_names = design_sources.pin_tie_net_names()
    parts = design_sources.read_designator_parts()
    designators_of = {}
    for designator, part in parts.items():
        designators_of.setdefault(part["Manufacturer Part"], []).append(designator)
    ends_of = {designator: frozenset(nets_by_pin.get((designator, number), f"{UNCONNECTED_PREFIX}{designator}.{number})")
                                     for number in ("1", "2"))
               for designator in parts}
    resolved = {row["Identifier"]: [resolve_end(end, nets_by_pin, fixed_names) for end in design_sources.part_between_ends(row)]
                for row in rows}
    nodes = sorted({end for row in rows for end in design_sources.part_between_ends(row) if end.startswith(design_sources.NODE_PREFIX)})
    node_candidates = {}
    for node in nodes:
        options = None
        for row in rows:
            ends = design_sources.part_between_ends(row)
            if node not in ends:
                continue
            other = resolved[row["Identifier"]][1 - ends.index(node)]
            found = set()
            for designator in designators_of.get(row["First"], []):
                pair = ends_of[designator]
                if other is None:
                    found |= set(pair)
                elif other in pair:
                    found |= set(pair - {other}) or {other}
            options = found if options is None else options & found
        node_candidates[node] = sorted(options or [])
    best = None
    for assignment in itertools.product(*[node_candidates[node] for node in nodes]) if nodes else [()]:
        binding = dict(zip(nodes, assignment))
        problems = []
        for manufacturer_part in sorted({row["First"] for row in rows}):
            part_rows = [row for row in rows if row["First"] == manufacturer_part]
            designators = designators_of.get(manufacturer_part, [])
            if len(part_rows) != len(designators):
                problems.append(f"{manufacturer_part}: {len(part_rows)} rows for {len(designators)} designators")
            candidates = {}
            for row in part_rows:
                ends = [binding.get(end) if net is None else net
                        for end, net in zip(design_sources.part_between_ends(row), resolved[row["Identifier"]])]
                candidates[row["Identifier"]] = {designator for designator in designators
                                                 if None not in ends and frozenset(ends) == ends_of[designator]}
            matched = maximum_matching(candidates)
            problems += [f"{identifier} ({manufacturer_part} between {' and '.join(str(name) for name in [binding.get(end, end) if end.startswith(design_sources.NODE_PREFIX) else end for end in design_sources.part_between_ends(next(row for row in part_rows if row['Identifier'] == identifier))])}): "
                         f"{'no designator fits' if not candidates[identifier] else 'its designators fit other rows'}"
                         for identifier in sorted(set(candidates) - set(matched))]
        if not problems:
            return []
        if best is None or len(problems) < len(best):
            best = problems
    return best if best is not None else [f"node {node}: no net fits every row that names it"
                                          for node in nodes if not node_candidates[node]]


def check_pin_ties(netlist, report):
    nets_by_pin = pin_nets(netlist)
    fixed_names = design_sources.pin_tie_net_names()
    rows = design_sources.read_pin_ties()
    problems = []
    for row in rows:
        kind, first, second = row["Kind"], row["First"], row["Second"]
        if kind == "part_between":
            continue
        first_net = nets_by_pin.get(design_sources.split_pin_reference(first))
        if kind == "no_connect":
            if not is_unconnected(first_net):
                problems.append(f"{row['Identifier']}: {first} is on {first_net}, expected no connection")
            continue
        if kind == "net_named":
            if first_net != second:
                problems.append(f"{row['Identifier']}: {first} is on {first_net}, expected {second}")
            continue
        second_net = resolve_end(second, nets_by_pin, fixed_names)
        if kind == "same_net" and (is_unconnected(first_net) or first_net != second_net):
            problems.append(f"{row['Identifier']}: {first} on {first_net} and {second} on {second_net}, expected one net")
        if kind == "different_net" and not is_unconnected(first_net) and first_net == second_net:
            problems.append(f"{row['Identifier']}: {first} and {second} are both on {first_net}")
    problems += part_between_problems([row for row in rows if row["Kind"] == "part_between"], nets_by_pin)
    report.check(not problems, f"pin ties ({len(rows)} rows; problems: {len(problems)}"
                               f"{': ' + '; '.join(problems[:6]) if problems else ''}{' …' if len(problems) > 6 else ''})")


def check_holes_and_pins(netlist, report):
    nets_by_pin = pin_nets(netlist)
    derived = design_sources.derived_pin_nets()
    microcontroller = design_sources.microcontroller_designator()
    holes = [(f"{reference}.{number}", nets_by_pin.get((reference, number)), net) for reference, number, net in derived
             if reference == design_sources.MODULE_HOLES_REFERENCE]
    wrong = [f"{pad} on {found}, expected {net}" for pad, found, net in holes if found != net]
    report.check(not wrong, f"hole nets: every module-holes pad on its section 8 net ({len(holes)} pads; wrong: {wrong[:5] or 'none'})")
    pins = [(number, nets_by_pin.get((reference, number)), net) for reference, number, net in derived if reference == microcontroller]
    wrong = [f"{microcontroller}.{number} on {found}, expected {net}" for number, found, net in pins if found != net]
    report.check(not wrong, f"MCU pins to holes: every section 8 MCU pin on its hole's net ({len(pins)} pins; wrong: {wrong[:5] or 'none'})")
    hole_nets = {net for reference, _, net in derived if reference == design_sources.MODULE_HOLES_REFERENCE}
    expected_nodes = {}
    for reference, number, net in derived:
        expected_nodes.setdefault(net, set()).add((reference, number))
    crowded = []
    for net in sorted(hole_nets - HOLE_NETS_WITH_MODULE_PARTS):
        found = {(node["reference"], node["pin"]) for node in netlist["nets"].get(net, [])}
        if found != expected_nodes[net]:
            crowded.append(f"{net}: extra {sorted(found - expected_nodes[net])} missing {sorted(expected_nodes[net] - found)}")
    report.check(not crowded, f"plain signal nets: each hole net outside HOLE_NETS_WITH_MODULE_PARTS holds only its hole and MCU pin "
                              f"({len(hole_nets - HOLE_NETS_WITH_MODULE_PARTS)} nets; problems: {crowded[:4] or 'none'})")
    parts = design_sources.read_designator_parts()
    unused = sorted((number for number in design_sources.symbol_pins(parts[microcontroller]["Symbol"])
                     if is_unconnected(nets_by_pin.get((microcontroller, number)))), key=int)
    report.check(not unused, f"no unused MCU pin (unconnected: {unused or 'none'})")


def check_connections(netlist, report, connections_path=None):
    nets_by_pin = pin_nets(netlist)
    rows = [row for row in design_sources.read_connections(connections_path)
            if not row["Designator"].startswith(design_sources.POWER_FLAG_PREFIX)]
    no_connect_ties = {design_sources.split_pin_reference(row["First"]) for row in design_sources.read_pin_ties()
                       if row["Kind"] == "no_connect"}
    unconnected = {pin for pin, net in nets_by_pin.items() if is_unconnected(net)}
    report.check(unconnected == no_connect_ties,
                 f"no-connects: unconnected pins = pin-ties no_connect rows ({len(unconnected)} vs {len(no_connect_ties)}; "
                 f"unexpected: {sorted(unconnected - no_connect_ties)[:5] or 'none'}; "
                 f"connected but tied no_connect: {sorted(no_connect_ties - unconnected)[:5] or 'none'})")
    wrong = []
    for row in rows:
        found = nets_by_pin.get((row["Designator"], row["Pin number"]))
        expected_unconnected = row["Net"] == design_sources.NO_CONNECT
        if (is_unconnected(found) != expected_unconnected) or (not expected_unconnected and found != row["Net"]):
            wrong.append(f"{row['Designator']}.{row['Pin number']} on {found}, table says {row['Net']}")
    placed_by_sources = {(row["Designator"], row["Pin number"]) for row in rows}
    placed_by_sources |= {(reference, number) for reference, number, _ in design_sources.derived_pin_nets()}
    strays = sorted(f"{reference}.{number}" for reference, number in set(nets_by_pin) - placed_by_sources)
    report.check(not wrong and not strays,
                 f"connections: every connections.csv row holds and every netlist pin comes from it or the section 8 table "
                 f"({len(rows)} rows; wrong: {wrong[:5] or 'none'}; pins from neither: {strays[:5] or 'none'})")
    bad = sorted(name for name in netlist["nets"] if name.startswith("/") or name.startswith("Net-(")
                 or (name.startswith(UNCONNECTED_PREFIX)
                     and not all((node["reference"], node["pin"]) in no_connect_ties for node in netlist["nets"][name])))
    report.check(not bad, f"net names: none starts with /, Net-( or unconnected-( except the no_connect pins (bad: {bad[:5] or 'none'})")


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
    if not arguments.components_only:
        report.run("pin ties", lambda: check_pin_ties(netlist, report))
        report.run("holes and MCU pins", lambda: check_holes_and_pins(netlist, report))
        report.run("connections", lambda: check_connections(netlist, report))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
