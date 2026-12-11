"""Tests for check_kicad_library.py: the module symbol's pin names against the section 8 pin map. Dedicated to the
public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_check_kicad_library.py

The case behind them: the pin map changed on 2026-12-08 (the M1 left-row hole map) and the committed library was not
generated again, so its module symbol named 19 left-row holes after their old signals until 2026-12-11. The nets were
right, because the schematic generator takes them from the pin map. Only the names on the symbol were old.
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_kicad_library as library  # noqa: E402

PIN_MAP = [
    {"side": "L", "row": "outer", "position": 15, "signal": "PF9"},
    {"side": "L", "row": "inner", "position": 9, "signal": "VREF+"},
]
RAIL_PINS = {"in-line-VIN-1": "VIN", "half-pitch-VIN-3": "VIN", "in-line-rail-GND-2": "RAIL_GND",
             "half-pitch-rail-GND-1": "RAIL_GND"}


def test_a_symbol_named_as_the_pin_map_has_no_problem():
    pins = {"L-outer-15": "PF9", "L-inner-9": "VREF+", **RAIL_PINS}

    assert library.module_pin_name_problems(pins, PIN_MAP) == []


def test_a_hole_that_keeps_its_old_signal_name_is_reported_with_both_names():
    pins = {"L-outer-15": "VREF+", "L-inner-9": "VREF+", **RAIL_PINS}

    assert library.module_pin_name_problems(pins, PIN_MAP) == ["L-outer-15: symbol 'VREF+', section 8 'PF9'"]


def test_a_hole_of_the_pin_map_with_no_symbol_pin_is_reported():
    pins = {"L-outer-15": "PF9", **RAIL_PINS}

    assert library.module_pin_name_problems(pins, PIN_MAP) == ["L-inner-9: symbol None, section 8 'VREF+'"]


def test_a_rail_hole_with_another_name_is_reported():
    pins = {"L-outer-15": "PF9", "L-inner-9": "VREF+", **RAIL_PINS, "in-line-rail-GND-2": "GND"}

    assert library.module_pin_name_problems(pins, PIN_MAP) == ["in-line-rail-GND-2: symbol 'GND', rail net 'RAIL_GND'"]


def test_a_symbol_pin_that_is_neither_a_pin_map_hole_nor_a_rail_hole_is_reported():
    pins = {"L-outer-15": "PF9", "L-inner-9": "VREF+", **RAIL_PINS, "L-outer-99": "PA0"}

    assert library.module_pin_name_problems(pins, PIN_MAP) == ["L-outer-99: symbol 'PA0', no such hole"]


def test_the_committed_library_names_every_hole_as_the_pin_map_does():
    """The repository's own files: the check that failed for 19 holes before the library was generated again."""
    symbols = library.symbol_table(library.MODULE_VERSION / "kicad" / (library.LIBRARY_NAME + ".kicad_sym"))
    pin_map = library.load_pin_map_checker().parse_pin_map(library.FOOTPRINT_DOCUMENT.read_text(encoding="utf-8"))
    pins = dict(library.pins_of(symbols[library.MODULE_SYMBOL]))

    assert len(pin_map) == 112
    assert len(pins) == 124
    assert library.module_pin_name_problems(pins, pin_map) == []
