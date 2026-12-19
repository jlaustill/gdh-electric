"""Tests for build_kicad_library.py's copied-footprint change. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_build_kicad_library.py
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_kicad_library  # noqa: E402


def test_a_replacement_that_occurs_once_is_applied():
    assert build_kicad_library.copied_footprint_text("a (width 0.12) b", [("(width 0.12)", "(width 0.3)")]) == \
        "a (width 0.3) b"


@pytest.mark.parametrize("text", ["nothing here", "(width 0.12) (width 0.12)"])
def test_a_replacement_that_does_not_occur_exactly_once_stops_the_build(text):
    with pytest.raises(ValueError):
        build_kicad_library.copied_footprint_text(text, [("(width 0.12)", "(width 0.3)")])


def test_the_start_lead_mark_applies_to_kicads_bundled_xal5030_footprint():
    source = build_kicad_library.BUNDLED_FOOTPRINTS / "Inductor_SMD.pretty" / "L_Coilcraft_XAL5030-XXX.kicad_mod"
    text = build_kicad_library.copied_footprint_text(source.read_text(encoding="utf-8"),
                                                     build_kicad_library.XAL5030_START_LEAD_MARK)
    assert "(width 0.3)" in text and text.count("(start -2.85 2.95)") == 0
