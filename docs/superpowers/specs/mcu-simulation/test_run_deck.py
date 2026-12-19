"""Tests for run_deck.py. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_run_deck.py
These tests need neither BetterSPICE nor its model library.
"""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_deck  # noqa: E402

LIBRARY = """* a library
.SUBCKT OTHER 1 2
R1 1 2 1
.ENDS
.subckt PART 10 20 30
M1 1 2 3 3 Nmod
.MODEL Nmod NMOS (LEVEL=3)
.ends PART
"""


def test_extract_takes_one_block_whatever_the_case_of_the_keywords():
    assert run_deck.extract_subckt("PART", LIBRARY) == ".subckt PART 10 20 30\nM1 1 2 3 3 Nmod\n" \
                                                      ".MODEL Nmod NMOS (LEVEL=3)\n.ends PART"


def test_extract_refuses_a_missing_subcircuit():
    with pytest.raises(ValueError):
        run_deck.extract_subckt("ABSENT", LIBRARY)


def test_expand_replaces_the_directive_and_keeps_the_rest():
    deck = "* title\n*@subckt OTHER /some/library.lib\nX1 a b OTHER\n.op\n.end\n"
    assert run_deck.expand(deck, read=lambda path: LIBRARY) == \
        "* title\n.SUBCKT OTHER 1 2\nR1 1 2 1\n.ENDS\nX1 a b OTHER\n.op\n.end\n"


def test_temperature_goes_before_the_last_end():
    assert run_deck.with_temperature("* t\n.op\n.end\n", -40) == "* t\n.op\n.options temp=-40\n.end\n"


def test_a_deck_that_sets_its_own_temperature_is_refused():
    with pytest.raises(ValueError):
        run_deck.with_temperature("* t\n.options temp=25\n.op\n.end\n", 85)


def test_every_deck_in_the_folder_expands_without_a_copied_model():
    for deck in pathlib.Path(__file__).resolve().parent.glob("*.cir"):
        text = deck.read_text()
        assert ".options temp" not in text.lower(), deck.name
        assert "\n.end" in text, deck.name
        assert ".include dmn3404l" not in text.lower(), deck.name
