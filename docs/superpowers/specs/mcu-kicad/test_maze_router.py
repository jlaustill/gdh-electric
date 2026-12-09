"""Tests for maze_router's grid, search and tightening (KiCad plan Task 10 Step 3). Dedicated to the public domain under
CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest docs/superpowers/specs/mcu-kicad/test_maze_router.py
"""
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import maze_router  # noqa: E402
import stage_boards  # noqa: E402


def painted(grid, shape, grow):
    counts = grid.blank()
    grid.paint(counts, shape, grow)
    return lambda point: int(counts[grid.cell(point)])


def test_disk_covers_its_radius_plus_the_growth():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    at = painted(grid, ("disk", (1.0, 1.0, 0.2)), 0.1)
    assert at((1.0, 1.3)) == 1 and at((1.3, 1.0)) == 1
    assert at((1.0, 1.35)) == 0 and at((1.25, 1.25)) == 0


def test_capsule_covers_the_segment_and_its_round_ends():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    at = painted(grid, ("capsule", (0.5, 1.0, 1.5, 1.0, 0.1)), 0.05)
    assert at((1.0, 1.15)) == 1 and at((1.65, 1.0)) == 1 and at((0.35, 1.0)) == 1
    assert at((1.0, 1.2)) == 0 and at((1.7, 1.0)) == 0 and at((1.6, 1.15)) == 0


def test_box_grows_with_round_corners():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    at = painted(grid, ("box", (0.5, 1.0, 0.5, 1.0)), 0.2)
    assert at((0.75, 0.75)) == 1 and at((1.2, 0.75)) == 1 and at((1.1, 1.1)) == 1
    assert at((1.25, 0.75)) == 0 and at((1.2, 1.2)) == 0


def test_polygon_covers_its_inside_and_a_band_along_its_edges():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    at = painted(grid, ("polygon", [(0.5, 0.5), (1.5, 0.5), (1.0, 1.5)]), 0.1)
    assert at((1.0, 0.8)) == 1 and at((1.0, 0.4)) == 1 and at((1.0, 1.6)) == 1
    assert at((1.0, 0.35)) == 0 and at((0.4, 1.2)) == 0


def test_paint_outside_the_grid_is_ignored():
    grid = maze_router.Grid((0.0, 1.0, 0.0, 1.0), 0.05)
    counts = grid.blank()
    grid.paint(counts, ("disk", (5.0, 5.0, 0.3)), 0.1)
    assert counts.sum() == 0


def wall(grid, layer_free, x, bottom, top):
    counts = grid.blank()
    grid.paint(counts, ("capsule", (x, bottom, x, top, 0.05)), 0.0)
    layer_free &= counts == 0


def test_search_goes_round_a_wall_on_one_layer():
    grid = maze_router.Grid((0.0, 3.0, 0.0, 3.0), 0.05)
    free = [grid.blank() == 0, grid.blank() == 0]
    wall(grid, free[0], 1.5, 0.0, 2.5)
    wall(grid, free[1], 1.5, 0.0, 2.5)
    targets = [grid.blank() != 0, grid.blank() != 0]
    targets[0][grid.cell((2.5, 0.5))] = True
    path = maze_router.search(grid, free, grid.blank() == 0, [(0, *grid.cell((0.5, 0.5)))], targets, via_cost=5.0,
                              goal=(2.5, 0.5))
    assert path is not None
    assert all(layer == 0 for layer, _, _ in path)
    assert max(grid.point(row, column)[1] for _, row, column in path) > 2.5
    assert path[0] == (0, *grid.cell((0.5, 0.5))) and path[-1] == (0, *grid.cell((2.5, 0.5)))


def test_search_changes_layer_where_a_via_may_go():
    grid = maze_router.Grid((0.0, 3.0, 0.0, 3.0), 0.05)
    free = [grid.blank() == 0, grid.blank() == 0]
    wall(grid, free[0], 1.5, -1.0, 4.0)
    targets = [grid.blank() != 0, grid.blank() != 0]
    targets[0][grid.cell((2.5, 1.5))] = True
    path = maze_router.search(grid, free, grid.blank() == 0, [(0, *grid.cell((0.5, 1.5)))], targets, via_cost=1.0,
                              goal=(2.5, 1.5))
    assert path is not None
    changes = sum(1 for first, second in zip(path, path[1:]) if first[0] != second[0])
    assert changes == 2


def test_search_returns_none_when_walled_in():
    grid = maze_router.Grid((0.0, 3.0, 0.0, 3.0), 0.05)
    free = [grid.blank() == 0, grid.blank() == 0]
    wall(grid, free[0], 1.5, -1.0, 4.0)
    wall(grid, free[1], 1.5, -1.0, 4.0)
    targets = [grid.blank() != 0, grid.blank() != 0]
    targets[0][grid.cell((2.5, 1.5))] = True
    assert maze_router.search(grid, free, grid.blank() != 0, [(0, *grid.cell((0.5, 1.5)))], targets, via_cost=1.0,
                              goal=(2.5, 1.5)) is None


def test_pull_tight_straightens_a_free_staircase_and_keeps_its_ends():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    free = grid.blank() == 0
    cells = [(0, 4 + index // 2, 4 + index - index // 2) for index in range(20)]  # a 1-up, 1-right staircase
    points = maze_router.pull_tight(grid, free, cells)
    assert points[0] == grid.point(*cells[0][1:]) and points[-1] == grid.point(*cells[-1][1:])
    assert len(points) == 2


def test_pull_tight_keeps_a_corner_round_an_obstacle():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    free = grid.blank() == 0
    counts = grid.blank()
    grid.paint(counts, ("disk", (1.0, 1.0, 0.2)), 0.0)
    free &= counts == 0
    corner = [(0, row, grid.cell((0.5, 0.0))[1]) for row in range(grid.cell((0.0, 0.5))[0], grid.cell((0.0, 1.5))[0] + 1)]
    corner += [(0, grid.cell((0.0, 1.5))[0], column)
               for column in range(grid.cell((0.5, 0.0))[1] + 1, grid.cell((1.5, 0.0))[1] + 1)]
    corner += [(0, row, grid.cell((1.5, 0.0))[1])
               for row in range(grid.cell((0.0, 1.5))[0] - 1, grid.cell((0.0, 0.5))[0] - 1, -1)]
    points = maze_router.pull_tight(grid, free, corner)
    assert len(points) >= 3
    for start, end in zip(points, points[1:]):
        for step in range(21):
            x = start[0] + (end[0] - start[0]) * step / 20
            y = start[1] + (end[1] - start[1]) * step / 20
            assert math.dist((x, y), (1.0, 1.0)) > 0.2 - 0.05 / math.sqrt(2)  # within half a cell diagonal of a free cell (check_margin)


def test_pull_tight_straightens_a_diagonal_one_cell_channel():
    grid = maze_router.Grid((0.0, 2.0, 0.0, 2.0), 0.05)
    free = grid.blank() != 0
    cells = [(0, 4 + index, 4 + index) for index in range(21)]
    for _, row, column in cells:
        free[row, column] = True
    points = maze_router.pull_tight(grid, free, cells)
    assert points == [grid.point(*cells[0][1:]), grid.point(*cells[-1][1:])]


def test_board_router_margin_must_cover_half_a_cell_diagonal():
    import pytest
    with pytest.raises(ValueError):
        maze_router.check_margin(step=0.1, margin=0.05)
    maze_router.check_margin(step=0.05, margin=0.04)


def test_outer_pieces_give_each_item_its_copper_on_the_outer_layers_only():
    """A top pad on L1 alone (its box), a module hole on both outer layers (a disk), a via on both (a disk of its
    diameter), a track on its own outer layer (a capsule) and an L3 track nowhere."""
    import pcbnew
    import route_critical
    board = stage_boards.critical_board()
    router = route_critical.Router(board, "test")
    pad = maze_router.outer_pieces(pcbnew, router.pad("U1", "1"))
    assert [(layer, kind) for layer, (kind, _) in pad] == [(0, "box")]
    hole = maze_router.outer_pieces(pcbnew, router.pad("J2", "R-inner-24"))
    assert [(layer, kind) for layer, (kind, _) in hole] == [(0, "disk"), (1, "disk")]
    assert hole[0][1][1] == pytest.approx((24.13, 24.13, 0.85), abs=1e-6)
    via = next(item for item in board.GetTracks() if item.GetClass() == "PCB_VIA")
    assert [(layer, shape[0], shape[1][2]) for layer, shape in maze_router.outer_pieces(pcbnew, via)] == [
        (0, "disk", via.GetWidth(pcbnew.F_Cu) / 2e6), (1, "disk", via.GetWidth(pcbnew.F_Cu) / 2e6)]
    top = next(item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK" and item.GetLayer() == pcbnew.F_Cu)
    assert [(layer, shape[0]) for layer, shape in maze_router.outer_pieces(pcbnew, top)] == [(0, "capsule")]
    inner = next(item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK" and item.GetLayer() == pcbnew.In2_Cu)
    assert maze_router.outer_pieces(pcbnew, inner) == []
