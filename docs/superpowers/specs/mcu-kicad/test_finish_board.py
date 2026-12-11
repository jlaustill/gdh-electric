"""Tests for finish_board.py: a rerun gives the committed board again, byte for byte, and the bottom's middle block is
laid as its helper says. Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_finish_board.py
"""

import pathlib
import shutil
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_sources  # noqa: E402
import finish_board  # noqa: E402
import route_critical  # noqa: E402

pcbnew = pytest.importorskip("pcbnew")


def copied_board(directory):
    """The path of the board in a copy of the committed KiCad project under directory."""
    copy = directory / "kicad"
    shutil.copytree(design_sources.KICAD_DIRECTORY, copy)
    return copy / route_critical.BOARD_PATH.name


def group_names(path):
    return {str(group.GetName()) for group in pcbnew.LoadBoard(str(path)).Groups()}


@pytest.fixture
def unfinished():
    """(board, router, the bottom's free room) of the committed board without group stage:finished."""
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
    route_critical.delete_group(board, finish_board.FINISHED_GROUP)
    router = route_critical.Router(board, "", group_name=finish_board.FINISHED_GROUP)
    return board, router, finish_board.obstacle_spaces(board, finish_board.board_box(board))[1]


def last_box(router):
    return finish_board.box_of(router.items[-1])


# ---------------------------------------------------------------- a rerun

def test_finishing_the_committed_board_again_gives_the_same_file(tmp_path):
    """KiCad mints a UUID for every item it reads. A board that still holds group stage:finished must still come out
    with the UUIDs it went in with."""
    board = copied_board(tmp_path)
    assert finish_board.main(["--board", str(board)]) == 0
    assert board.read_bytes() == route_critical.BOARD_PATH.read_bytes()


def test_the_committed_board_file_holds_the_finished_group():
    assert finish_board.holds_finished_group(route_critical.BOARD_PATH)


def test_a_board_saved_unfinished_holds_every_group_but_the_finished_one(tmp_path):
    board = copied_board(tmp_path)
    finish_board.save_unfinished(board)
    assert not finish_board.holds_finished_group(board)
    assert group_names(board) == group_names(route_critical.BOARD_PATH) - {finish_board.FINISHED_GROUP}


def test_a_board_saved_unfinished_has_no_text_on_the_bottom_silkscreen(tmp_path):
    board = copied_board(tmp_path)
    finish_board.save_unfinished(board)
    assert [item for item in pcbnew.LoadBoard(str(board)).GetDrawings() if item.GetLayer() == pcbnew.B_SilkS] == []


def test_a_finished_group_that_stays_in_the_file_stops_the_run(tmp_path, monkeypatch):
    """main() starts itself again on the board that save_unfinished wrote. A group that is still there must stop the
    run, or each new process would start one more."""
    board = copied_board(tmp_path)
    monkeypatch.setattr(route_critical, "delete_group", lambda board, name: None)
    with pytest.raises(SystemExit, match="stage:finished is still in"):
        finish_board.main(["--board", str(board)])


# ---------------------------------------------------------------- the bottom's middle block

def test_one_line_of_the_block_hangs_by_its_nominal_height(unfinished):
    board, router, bottom = unfinished
    finish_board.place_in_block(board, router, bottom, "GDH Electric", finish_board.TITLE_SIZE, 5.0)
    left, right, low, high = last_box(router)
    centre = ((left + right) / 2, (low + high) / 2)
    assert centre == pytest.approx((0.0, 5.0 - finish_board.TITLE_SIZE[1] / 2), abs=0.01)


def test_several_lines_of_the_block_hang_by_their_drawn_height(unfinished):
    board, router, bottom = unfinished
    finish_board.place_in_block(board, router, bottom, "first line\nsecond line", finish_board.LABEL_SIZE, 5.0)
    left, right, low, high = last_box(router)
    assert ((left + right) / 2, high) == pytest.approx((0.0, 5.0), abs=0.01)


def test_the_next_text_of_the_block_starts_one_gap_under_the_last(unfinished):
    board, router, bottom = unfinished
    following = finish_board.place_in_block(board, router, bottom, "GDH Electric", finish_board.TITLE_SIZE, 5.0)
    assert following == pytest.approx(last_box(router)[2] - finish_board.BLOCK_GAP, abs=0.001)


def test_a_text_of_the_block_moves_down_past_a_text_in_its_way(unfinished):
    board, router, bottom = unfinished
    finish_board.place_in_block(board, router, bottom, "first", finish_board.LABEL_SIZE, 5.0)
    first = last_box(router)
    finish_board.place_in_block(board, router, bottom, "second", finish_board.LABEL_SIZE, 5.0)
    gap = first[2] - last_box(router)[3]
    assert finish_board.SILK_MARGIN - 0.001 <= gap < finish_board.SILK_MARGIN + finish_board.BLOCK_STEP + 0.001


def test_a_text_of_the_block_with_no_room_under_it_stops_the_run(unfinished):
    board, router, bottom = unfinished
    board_bottom = finish_board.board_box(board)[2]
    with pytest.raises(SystemExit, match="'no room' does not fit on the bottom"):
        finish_board.place_in_block(board, router, bottom, "no room", finish_board.LABEL_SIZE, board_bottom)
