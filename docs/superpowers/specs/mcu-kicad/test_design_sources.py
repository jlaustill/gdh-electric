"""Tests for design_sources.py helpers the KiCad pipeline scripts share (KiCad plan Task 10). Dedicated to the public
domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_design_sources.py (needs KiCad 9's pcbnew)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402


def new_uuids(count=3):
    import pcbnew
    return [pcbnew.KIID().AsString() for _ in range(count)]


def test_seeding_the_uuids_for_a_stage_makes_its_new_items_the_same_uuids_every_run():
    """KiCad saves a board's items in UUID order and exports the Specctra design in that order, and Freerouting's
    result follows the order: with random UUIDs two builds of the same sources route differently (Task 10). Seeded per
    stage, a rerun mints the same UUIDs; another stage mints others, so no two stages' items share one."""
    design_sources.seed_uuids("route_critical")
    first = new_uuids()
    design_sources.seed_uuids("route_critical")
    assert new_uuids() == first
    design_sources.seed_uuids("route_remaining")
    assert not set(new_uuids()) & set(first)
