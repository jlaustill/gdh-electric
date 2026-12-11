#!/usr/bin/python3
"""Bring the parts on the mcu-stm32h725 v0.0.1 board up to the schematic, for a part change that moves no copper.

A BOM row that takes another part on the same pads changes the schematic's value and fields, and sometimes the name
of the footprint. The stages that lay the board (create_board.py to finish_board.py) do not have to run again for
that. This script writes the new texts into the board's footprints and leaves every other item as it is.

For each netlist component it compares the board's footprint with the netlist: the library identifier, the value,
and the fields that create_board.py copies (every netlist field but Reference, Value and Footprint).
  - A value or a field that differs is set to the netlist's text.
  - A footprint with another library identifier is taken only if KiCad finds no difference between the board's
    footprint and the library's. The comparison is FOOTPRINT.FootprintNeedsUpdate, which KiCad's own library check
    uses. It finds a pad that lies 0.025 mm away and a drawing with another end point (test_update_board_parts.py).
    It does not compare the description, the keywords or the texts. The board's footprint then takes the identifier,
    the description and the keywords of the library's. Its place, its nets and its items stay.
  - A footprint that differs from the library's stops the script before the board is saved. So does a netlist
    component with no footprint, and a netlist field that the footprint does not hold. For those, lay the board again
    from create_board.py.
The script does not compare a footprint's symbol path or its "do not populate" and "exclude from BOM" marks.
check_board.py and KiCad's schematic parity check find a difference there.
The board is saved only if a text changed. KiCad 9.0.9 writes this board back byte for byte after it loads it, so
the saved file differs from the old one in the changed texts only. Dedicated to the public domain under CC0 1.0.

Usage:
    /usr/bin/python3 -I -B update_board_parts.py [--board PATH] [--check]
--check changes nothing. It lists the differences, and its exit status is 1 if there is one.
The netlist comes from the schematic beside the board. Needs KiCad 9.0.9 (pcbnew, kicad-cli).
"""

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_netlist  # noqa: E402
import create_board  # noqa: E402

FOOTPRINT = "footprint"   # the name a difference of the library identifier goes by
VALUE = "Value"


def footprint_identifier(footprint):
    identifier = footprint.GetFPID()
    return f"{identifier.GetLibNickname()}:{identifier.GetLibItemName()}"


def copied_fields(component):
    """The fields a footprint carries for its netlist component, as create_board.py copies them."""
    return {name: text for name, text in component["fields"].items() if name not in create_board.SKIPPED_FIELDS}


def part_differences(footprint, component):
    """[(what, found, wanted), ...]: the library identifier, the value and each copied field of the footprint that
    differs from the netlist component. A field that the footprint does not hold has found = None."""
    found = {FOOTPRINT: footprint_identifier(footprint), VALUE: str(footprint.GetValue())}
    wanted = {FOOTPRINT: component["footprint"], VALUE: component["value"]}
    for name, text in copied_fields(component).items():
        field = footprint.GetFieldByName(name)
        found[name] = None if field is None else str(field.GetText())
        wanted[name] = text
    return [(what, found[what], text) for what, text in wanted.items() if found[what] != text]


def board_differences(board, netlist):
    """{reference: part_differences} for every netlist component that differs from its footprint on the board. A
    component with no footprint has the one difference (FOOTPRINT, None, the netlist's identifier)."""
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()
                  if not footprint.IsBoardOnly()}
    differences = {}
    for reference, component in sorted(netlist["components"].items()):
        footprint = footprints.get(reference)
        found = [(FOOTPRINT, None, component["footprint"])] if footprint is None \
            else part_differences(footprint, component)
        if found:
            differences[reference] = found
    return differences


def refusals(board, differences, load_footprint):
    """Why an update cannot take these differences, as text: one line for each difference that needs the board laid
    again. Also returns the library footprint of each part that takes another identifier."""
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    reasons, library_footprints = [], {}
    for reference, found in differences.items():
        for what, old, new in found:
            if old is None:
                reasons.append(f"{reference}: the board holds no {what} for it (the netlist has {new!r})")
            elif what == FOOTPRINT:
                library_footprint = load_footprint(new)
                if footprints[reference].FootprintNeedsUpdate(library_footprint):
                    reasons.append(f"{reference}: {new} differs from the board's {old} in more than its name")
                else:
                    library_footprints[reference] = library_footprint
    return reasons, library_footprints


def apply(board, netlist, load_footprint=create_board.load_footprint):
    """Set every text of board_differences() on the board (not saved here). Returns [(reference, what, found, wanted),
    ...]. Raises SystemExit, with the board unchanged, if one difference needs the board laid again."""
    differences = board_differences(board, netlist)
    reasons, library_footprints = refusals(board, differences, load_footprint)
    if reasons:
        raise SystemExit("update_board_parts.py cannot take this change; lay the board again from create_board.py:\n  "
                         + "\n  ".join(reasons))
    footprints = {str(footprint.GetReference()): footprint for footprint in board.GetFootprints()}
    changes = []
    for reference, found in differences.items():
        footprint = footprints[reference]
        for what, old, new in found:
            if what == FOOTPRINT:
                library_footprint = library_footprints[reference]
                footprint.SetFPID(library_footprint.GetFPID())
                footprint.SetLibDescription(library_footprint.GetLibDescription())
                footprint.SetKeywords(library_footprint.GetKeywords())
            elif what == VALUE:
                footprint.SetValue(new)
            else:
                footprint.GetFieldByName(what).SetText(new)
            changes.append((reference, what, old, new))
    return changes


def save_board(board_path, board):
    """Save the board. SaveBoard also writes the per-user view state (.kicad_prl), which is not a design file."""
    import pcbnew
    if not pcbnew.SaveBoard(str(board_path), board):
        raise SystemExit(f"could not save {board_path}")
    local_settings = pathlib.Path(board_path).with_suffix(".kicad_prl")
    if local_settings.exists():
        local_settings.unlink()


def update(board_path, netlist, load_footprint=create_board.load_footprint):
    """Load the board, apply the netlist's parts and save the board if a text changed. Returns apply()'s list."""
    import pcbnew
    board = pcbnew.LoadBoard(str(board_path))
    changes = apply(board, netlist, load_footprint)
    if changes:
        save_board(board_path, board)
    return changes


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Bring the parts on the mcu-stm32h725 v0.0.1 board up to the "
                                                 "schematic, for a part change that moves no copper.")
    parser.add_argument("--board", type=pathlib.Path, default=create_board.BOARD_PATH,
                        help="board file; the schematic beside it gives the netlist (default: %(default)s)")
    parser.add_argument("--check", action="store_true", help="list the differences and change nothing")
    options = parser.parse_args(arguments)
    board_path = options.board.resolve()
    netlist = check_netlist.export_netlist(board_path.with_suffix(".kicad_sch"))
    if options.check:
        import pcbnew
        differences = board_differences(pcbnew.LoadBoard(str(board_path)), netlist)
        for reference, found in differences.items():
            for what, old, new in found:
                print(f"{reference} {what}: board {old!r}, schematic {new!r}")
        print(f"{board_path.name}: {len(differences)} part(s) differ from the schematic" if differences
              else f"{board_path.name}: no difference from the schematic in {len(netlist['components'])} parts")
        return 1 if differences else 0
    changes = update(board_path, netlist)
    for reference, what, old, new in changes:
        print(f"{reference} {what}: {old!r} -> {new!r}")
    print(f"{board_path.name}: {len(changes)} text(s) changed" if changes else f"{board_path.name}: nothing to change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
