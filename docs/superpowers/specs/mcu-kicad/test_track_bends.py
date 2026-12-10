"""Tests for track_bends.py: the bend rule on plain segments, the corner cut, and the rule on small pcbnew boards (a
bend inside a pad or a via is not judged). Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B -m pytest -q -p no:cacheprovider test_track_bends.py
"""

import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import track_bends  # noqa: E402
from track_bends import Segment  # noqa: E402

WIDTH = 0.2


def line(points, net="N", layer="top", width=WIDTH):
    return [Segment(net, layer, start, end, width, "group") for start, end in zip(points, points[1:])]


def kinds(segments, covered=None):
    return [(violation.kind, round(violation.degrees, 1)) for violation in track_bends.find_violations(segments, covered)]


def test_a_right_angle_is_a_bend():
    assert kinds(line([(0, 0), (3, 0), (3, 3)])) == [("bend", 90.0)]


def test_a_45_degree_bend_passes_and_a_46_degree_bend_does_not():
    assert kinds(line([(0, 0), (3, 0), (5, 2)])) == []
    assert kinds(line([(0, 0), (3, 0), (5, 2.1)])) == [("bend", 46.4)]


def test_a_fold_back_at_a_sharp_angle_is_a_bend():
    assert kinds(line([(0, 0), (3, 0), (0, 0.5)])) == [("bend", 170.5)]


def test_a_bend_under_a_pad_or_a_via_is_not_judged():
    def covered(net, layer, point):
        return point == (3, 0)

    assert kinds(line([(0, 0), (3, 0), (3, 3)]), covered) == []


def test_a_tee_passes_with_the_branch_on_the_middle_or_on_a_shared_end():
    assert kinds(line([(0, 0), (6, 0)]) + line([(3, 0), (3, 3)])) == []
    assert kinds(line([(0, 0), (3, 0), (6, 0)]) + line([(3, 0), (3, 3)])) == []


def test_a_branch_at_45_degrees_is_a_junction_too_narrow():
    assert kinds(line([(0, 0), (3, 0), (6, 0)]) + line([(3, 0), (5, 2)])) == [("junction", 45.0)]
    assert kinds(line([(0, 0), (6, 0)]) + line([(3, 0), (5, 2)])) == [("junction", 45.0)]


def test_a_fork_with_its_arms_spread_passes():
    assert kinds(line([(0, 0), (3, 0), (5, 2)]) + line([(3, 0), (5, -2)])) == []


def test_a_right_angle_with_a_short_diagonal_across_it_is_a_corner_cut():
    assert kinds(line([(0, 0), (3, 0), (3.05, 0.05), (3.05, 3)])) == [("corner cut", 90.0)]


def test_a_diagonal_as_long_as_the_track_is_wide_passes():
    step = WIDTH / math.sqrt(2) + 0.001
    assert kinds(line([(0, 0), (3, 0), (3 + step, step), (3 + step, 3)])) == []


def test_three_bends_within_one_track_width_count_together():
    assert kinds(line([(0, 0), (3, 0), (3.05, 0.03), (3.08, 0.08), (3.08, 3)])) == [("corner cut", 90.0)]


def test_two_opposite_bends_close_together_pass():
    assert kinds(line([(0, 0), (3, 0), (3.05, 0.05), (6, 0.05)])) == []


def test_segments_lying_along_each_other_are_not_a_bend():
    assert kinds(line([(0, 0), (3, 0)]) + line([(1, 0), (5, 0)], width=0.4)) == []
    assert kinds(line([(0, 0), (3, 0)]) + line([(3, 0), (1, 0)])) == []


def test_a_branch_from_the_end_of_a_track_that_lies_along_a_longer_one_is_a_tee():
    longer = line([(0, 0), (0, 2)], width=0.3)
    along_it_with_a_branch = line([(0, 0), (0, 1), (1, 1)])
    assert kinds(longer + along_it_with_a_branch) == []


def test_a_branch_at_45_degrees_from_the_end_of_a_track_that_lies_along_a_longer_one_is_a_junction_too_narrow():
    longer = line([(0, 0), (0, 2)], width=0.3)
    assert kinds(longer + line([(0, 0), (0, 1), (1, 2)])) == [("junction", 45.0)]


def test_an_end_inside_a_wider_tracks_end_at_a_right_angle_is_a_bend():
    assert kinds(line([(0, 0), (3, 0)], width=0.8) + line([(2.9, 0.2), (2.9, 3)])) == [("bend", 90.0)]


def test_other_nets_and_other_layers_do_not_meet():
    assert kinds(line([(0, 0), (3, 0)]) + line([(3, 0), (3, 3)], net="M")) == []
    assert kinds(line([(0, 0), (3, 0)]) + line([(3, 0), (3, 3)], layer="bottom")) == []


def test_the_violation_names_its_place_and_groups():
    violation, = track_bends.find_violations(line([(0, 0), (3, 0), (3, 3)]))
    assert (violation.net, violation.layer, violation.point, violation.groups) == ("N", "top", (3, 0), ("group",))
    assert track_bends.describe(violation) == "bend of 90.0 degrees on N at (3.000, 0.000) on top"


# ---------------------------------------------------------------- the corner cut

def test_a_right_angle_is_cut_by_one_diagonal_and_keeps_its_ends():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH)
    assert points == [(0, 0), (2.5, 0), (3, 0.5), (3, 3)] and removed == [(3, 0)]
    assert kinds(line(points)) == []


def test_a_wide_track_gets_a_longer_cut():
    points, _ = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], 0.6)
    assert points[1] == (2.1, 0) and points[2] == (3, 0.9)


def test_a_short_leg_limits_the_cut():
    points, _ = track_bends.cut_corners([(0, 0), (3, 0), (3, 0.3)], WIDTH)
    assert points == [(0, 0), (2.7, 0), (3, 0.3)]


def test_two_corners_on_one_short_leg_share_it():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 0.6), (6, 0.6)], WIDTH)
    assert len(removed) == 2 and kinds(line(points)) == []
    assert points[2][1] < 0.3 < points[3][1]


def test_a_corner_with_a_leg_too_short_to_cut_is_an_error():
    with pytest.raises(ValueError, match=r"corner at \(3.000, 0.000\)"):
        track_bends.cut_corners([(0, 0), (3, 0), (3, 0.1)], WIDTH)


def test_the_cut_shrinks_until_it_fits():
    tried = []

    def fits(piece):
        tried.append(piece)
        return piece[0][0] >= 2.75

    points, _ = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH, fits=fits)
    assert points == [(0, 0), (2.75, 0), (3, 0.25), (3, 3)] and len(tried) == 4


def test_with_largest_only_a_corner_that_does_not_take_its_largest_cut_is_left():
    def fits(piece):
        return piece[0][0] >= 2.75  # the largest cut starts at 2.5

    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH, fits=fits, largest_only=True)
    assert points == [(0, 0), (3, 0), (3, 3)] and removed == []
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH, fits=lambda piece: True,
                                              largest_only=True)
    assert points == [(0, 0), (2.5, 0), (3, 0.5), (3, 3)] and removed == [(3, 0)]


def test_with_largest_only_a_corner_with_a_leg_too_short_to_cut_is_left():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 0.1)], WIDTH, largest_only=True)
    assert points == [(0, 0), (3, 0), (3, 0.1)] and removed == []


def test_a_cut_that_never_fits_is_an_error():
    with pytest.raises(ValueError, match="clears the copper"):
        track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH, fits=lambda piece: False)


def test_a_fixed_corner_stays_square():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (3, 3)], WIDTH, fixed=[(3, 0)])
    assert points == [(0, 0), (3, 0), (3, 3)] and removed == []


def test_a_135_degree_corner_gets_two_diagonals():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (1, 2)], WIDTH)
    assert len(points) == 5 and removed == [(3, 0)] and kinds(line(points)) == []


def test_a_gentle_bend_is_left_alone():
    points, removed = track_bends.cut_corners([(0, 0), (3, 0), (5, 2)], WIDTH)
    assert points == [(0, 0), (3, 0), (5, 2)] and removed == []


# ---------------------------------------------------------------- a line with a width for each leg

def test_a_chain_of_two_widths_gets_a_cut_sized_for_the_wider_and_a_diagonal_of_the_narrower():
    points, widths, removed = track_bends.cut_chain([(0, 0), (4, 0), (4, 3)], [0.4, 0.2])
    assert points == [(0, 0), (3.4, 0), (4, 0.6), (4, 3)] and widths == [0.4, 0.2, 0.2] and removed == [(4, 0)]


def test_a_chains_fit_test_is_given_the_diagonals_width():
    asked = []

    def fits(piece, width):
        asked.append((piece, width))
        return True

    track_bends.cut_chain([(0, 0), (4, 0), (4, 3)], [0.4, 0.2], fits=fits)
    assert asked == [([(3.4, 0), (4, 0.6)], 0.2)]


def test_a_chain_keeps_each_legs_width_where_a_cut_takes_a_whole_leg():
    points, widths, _ = track_bends.cut_chain([(0, 0.3), (0, 0), (3, 0), (3, 0.3)], [0.2, 0.3, 0.2])
    assert kinds([Segment("N", "top", start, end, width, "group")
                  for start, end, width in zip(points, points[1:], widths)]) == []
    assert points[0] == (0, 0.3) and points[-1] == (3, 0.3) and widths == [0.2, 0.3, 0.2]


def test_two_cuts_on_one_leg_stay_that_legs_width_apart():
    points, widths, _ = track_bends.cut_chain([(0, 0), (3, 0), (3, 1.0), (6, 1.0)], [0.2, 0.6, 0.2])
    assert widths == [0.2, 0.2, 0.6, 0.2, 0.2]
    assert math.dist(points[2], points[3]) >= 0.6 * track_bends.CUT_SPAN


# ---------------------------------------------------------------- chains

def test_a_chain_runs_through_a_bend_and_ends_at_a_junction():
    segments = line([(0, 0), (2, 0), (2, 2), (4, 2)]) + line([(2, 2), (2, 4)])  # a tee at (2, 2)
    assert track_bends.find_chains(segments) == [[(0, 0), (1, 0)], [(2, 0)], [(3, 0)]]


def test_a_chain_ends_at_a_point_a_pad_or_a_via_covers():
    segments = line([(0, 0), (2, 0), (2, 2)])
    assert track_bends.find_chains(segments, lambda net, layer, point: point == (2, 0)) == [[(0, 0)], [(1, 0)]]


def test_a_chain_enters_a_segment_laid_the_other_way_by_its_end():
    segments = line([(0, 0), (2, 0)]) + line([(2, 2), (2, 0)])
    assert track_bends.find_chains(segments) == [[(0, 0), (1, 1)]]
    assert track_bends.chain_line(segments, [(0, 0), (1, 1)]) == ([(0, 0), (2, 0), (2, 2)], [WIDTH, WIDTH])


def test_a_closed_loop_is_one_chain():
    segments = line([(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)])
    assert track_bends.find_chains(segments) == [[(0, 0), (1, 0), (2, 0), (3, 0)]]


def test_chains_keep_to_one_net_and_one_layer():
    segments = line([(0, 0), (2, 0)]) + line([(2, 0), (2, 2)], net="M") + line([(2, 0), (4, 0)], layer="bottom")
    assert track_bends.find_chains(segments) == [[(0, 0)], [(1, 0)], [(2, 0)]]


# ---------------------------------------------------------------- jogs

JOG = [(0, 0), (1, -1), (1, -1.1), (3, -1.1)]  # a diagonal, 0.1 mm straight down, then east at a right angle
JOG_WIDTHS = [0.3, 0.2, 0.3]


def test_a_jog_that_breaks_the_rule_goes_and_its_two_legs_run_on_to_where_their_lines_meet():
    points, widths, taken = track_bends.straighten_jogs(JOG, JOG_WIDTHS)
    assert points == [(0, 0), pytest.approx((1.1, -1.1)), (3, -1.1)] and widths == [0.3, 0.3] and taken == 1


def test_a_jog_of_several_short_legs_goes_as_one():
    """The autorouter's way into a pin: 45 degrees, 0.15 mm straight down, 0.012 mm at 45 degrees, then east."""
    points, widths, taken = track_bends.straighten_jogs(
        [(0, 0), (1, -1), (1, -1.15), (1.012, -1.162), (3, -1.162)], [0.3, 0.23, 0.23, 0.3])
    assert points == [(0, 0), pytest.approx((1.162, -1.162)), (3, -1.162)] and widths == [0.3, 0.3] and taken == 1


def test_a_jog_between_two_parallel_legs_stays():
    points = [(0, 0), (1, 0), (1.05, -0.05), (3, -0.05)]
    assert track_bends.straighten_jogs(points, [0.3, 0.3, 0.3]) == (points, [0.3, 0.3, 0.3], 0)


def test_a_short_leg_that_keeps_the_rule_stays():
    points = [(0, 0), (1, 0), (1 + 0.1 * math.cos(math.radians(22.5)), 0.1 * math.sin(math.radians(22.5))), (2.5, 1.4)]
    assert track_bends.straighten_jogs(points, [0.3, 0.3, 0.3])[2] == 0


def test_a_short_leg_at_the_end_of_the_line_stays():
    points = [(0, 0), (1, 0), (1, 0.1)]
    assert track_bends.straighten_jogs(points, [0.3, 0.3]) == (points, [0.3, 0.3], 0)


def test_a_leg_that_does_not_fit_longer_at_its_own_width_runs_on_at_the_jogs_width():
    asked = []

    def fits(piece, width):
        asked.append((piece, width))
        return width < 0.3

    points, widths, taken = track_bends.straighten_jogs(JOG, JOG_WIDTHS, fits=fits)
    assert points == [(0, 0), (1, -1), pytest.approx((1.1, -1.1)), (3, -1.1)] and widths == [0.3, 0.2, 0.3] and taken == 1
    assert [width for _, width in asked] == [0.3, 0.2]
    assert asked[0][0] == [(1, -1), pytest.approx((1.1, -1.1))]  # only the new copper is asked about


def test_a_jog_whose_longer_leg_fits_at_no_width_stays():
    assert track_bends.straighten_jogs(JOG, JOG_WIDTHS, fits=lambda piece, width: False) == (JOG, JOG_WIDTHS, 0)


def test_a_jog_whose_legs_meet_far_from_it_stays():
    points = [(0, 0), (10, 0), (10, 0.1), (20, 0.1 + 10 * math.tan(math.radians(2)))]  # the lines meet 2.9 mm back
    assert track_bends.straighten_jogs(points, [0.3, 0.3, 0.3])[2] == 0


def test_a_jog_stays_where_taking_it_out_would_leave_a_leg_shorter_than_the_track_is_wide():
    points = [(0, 0), (0.35, 0), (0.35, 0.1), (2.35, 2.1)]  # the lines meet at (0.25, 0): 0.25 mm of the first leg left
    assert track_bends.straighten_jogs(points, [0.3, 0.3, 0.3])[2] == 0


def test_a_jog_already_taken_out_is_not_taken_out_again():
    """A right angle with a 0.14 mm diagonal across it, where the legs fit longer only at the diagonal's width: the
    first call squares the corner with two narrow pieces, and a second call finds nothing left to do (the corner
    itself is cut_chain's, or stays for a person to look at)."""
    points, widths = [(0, 0), (2, 0), (2.1, 0.1), (2.1, 2)], [0.3, 0.2, 0.3]

    def fits(piece, width):
        return width < 0.3

    once = track_bends.straighten_jogs(points, widths, fits=fits)
    assert once == ([(0, 0), (2, 0), pytest.approx((2.1, 0)), (2.1, 0.1), (2.1, 2)], [0.3, 0.2, 0.2, 0.3], 1)
    assert track_bends.straighten_jogs(once[0], once[1], fits=fits) == (once[0], once[1], 0)


def test_a_straightened_line_keeps_the_rule():
    points, widths, _ = track_bends.straighten_jogs(JOG, JOG_WIDTHS)
    assert kinds([Segment("N", "top", start, end, width, "group")
                  for start, end, width in zip(points, points[1:], widths)]) == []


SIDESTEP = [(0, 0), (1, 0), (1, 0.072), (3, 0.072)]  # east, 0.072 mm straight up, then east again
SIDESTEP_WIDTHS = [0.15, 0.2, 0.15]


def test_a_sidestep_between_two_parallel_legs_becomes_a_link_at_45_degrees_to_both():
    """The autorouter's step from one grid line to the next: two right angles 0.072 mm apart. The legs' lines never
    meet, so the legs give half the step each and a 45 degree link joins them."""
    points, widths, taken = track_bends.straighten_jogs(SIDESTEP, SIDESTEP_WIDTHS)
    assert flat(points) == near([(0, 0), (0.964, 0), (1.036, 0.072), (3, 0.072)])
    assert widths == [0.15, 0.15, 0.15] and taken == 1


def test_a_sidestep_of_several_short_legs_becomes_one_link_midway_along_it():
    points, widths, taken = track_bends.straighten_jogs(
        [(0, 0), (1, 0), (1, 0.05), (1.1, 0.05), (1.1, 0.1), (3, 0.1)], [0.2, 0.2, 0.2, 0.2, 0.2])
    assert flat(points) == near([(0, 0), (1, 0), (1.1, 0.1), (3, 0.1)]) and widths == [0.2, 0.2, 0.2] and taken == 1


def test_a_sidesteps_link_keeps_the_rule_and_is_not_taken_out_again():
    points, widths, _ = track_bends.straighten_jogs(SIDESTEP, SIDESTEP_WIDTHS)
    assert kinds([Segment("N", "top", start, end, width, "group")
                  for start, end, width in zip(points, points[1:], widths)]) == []
    assert track_bends.straighten_jogs(points, widths) == (points, widths, 0)


def test_a_sidesteps_link_takes_the_jogs_width_where_the_legs_width_does_not_fit():
    asked = []

    def fits(piece, width):
        asked.append((piece, width))
        return width < 0.3

    points, widths, taken = track_bends.straighten_jogs(SIDESTEP, [0.3, 0.2, 0.3], fits=fits)
    assert flat(points) == near([(0, 0), (0.964, 0), (1.036, 0.072), (3, 0.072)])
    assert widths == [0.3, 0.2, 0.3] and taken == 1
    assert [width for _, width in asked] == [0.3, 0.2]
    assert flat(asked[0][0]) == near([(0.964, 0), (1.036, 0.072)])  # only the link is asked about


LONG_SIDESTEP = [(0, 0), (1, 0), (1, 0.05), (1.15, 0.05), (1.15, 0.1), (3, 0.1)]  # 0.15 mm along, 0.1 mm aside
LONG_SIDESTEP_WIDTHS = [0.2] * 5


def test_a_sidestep_longer_than_it_is_wide_lets_both_legs_run_on_to_the_link():
    asked = []

    def fits(piece, width):
        asked.append(flat(piece))
        return True

    points, widths, taken = track_bends.straighten_jogs(LONG_SIDESTEP, LONG_SIDESTEP_WIDTHS, fits=fits)
    assert flat(points) == near([(0, 0), (1.025, 0), (1.125, 0.1), (3, 0.1)]) and widths == [0.2] * 3 and taken == 1
    assert asked == [near([(1, 0), (1.025, 0)]), near([(1.125, 0.1), (1.15, 0.1)]),
                     near([(1.025, 0), (1.125, 0.1)])]  # the two legs' new copper, then the link


def test_a_sidestep_stays_where_a_leg_does_not_fit_longer():
    def fits(piece, width):
        return flat(piece) != near([(1, 0), (1.025, 0)])

    assert track_bends.straighten_jogs(LONG_SIDESTEP, LONG_SIDESTEP_WIDTHS, fits=fits) \
        == (LONG_SIDESTEP, LONG_SIDESTEP_WIDTHS, 0)


def test_a_sidestep_whose_link_fits_at_no_width_stays():
    assert track_bends.straighten_jogs(SIDESTEP, SIDESTEP_WIDTHS, fits=lambda piece, width: False) \
        == (SIDESTEP, SIDESTEP_WIDTHS, 0)


def test_a_sidestep_stays_where_the_link_would_leave_a_leg_shorter_than_the_track_is_wide():
    points = [(0, 0), (0.18, 0), (0.18, 0.072), (3, 0.072)]  # 0.144 mm of the first leg would be left, at 0.15 wide
    assert track_bends.straighten_jogs(points, SIDESTEP_WIDTHS) == (points, SIDESTEP_WIDTHS, 0)


def test_a_step_between_two_legs_that_run_opposite_ways_stays():
    points = [(0, 0), (1, 0), (1, 0.072), (0, 0.072)]  # a hairpin, not a sidestep
    assert track_bends.straighten_jogs(points, SIDESTEP_WIDTHS) == (points, SIDESTEP_WIDTHS, 0)


# ---------------------------------------------------------------- a branch squared

TRUNK = line([(-5, 0), (5, 0)])


def near(points):
    """The points as one flat list of coordinates to compare within a nanometre (the corner points are rounded)."""
    return pytest.approx([value for point in points for value in point], abs=1e-6)


def flat(points):
    return [value for point in points for value in point]


def test_a_branch_at_45_degrees_leaves_its_track_square_and_turns_on_to_its_line_at_a_knee():
    """The leg square to the track shows as far outside the track's copper as a corner cut is long (0.5 mm), so it is
    0.6 mm long from the 0.2 mm track's centre-line, and the tee lies that far along the track."""
    assert kinds(TRUNK + line([(0, 0), (3, 3)])) == [("junction", 45.0)]
    points = track_bends.square_branch((0, 0), 0.0, (3, 3), WIDTH, WIDTH)
    assert flat(points) == near([(0.6, 0), (0.6, 0.6), (3, 3)])
    assert kinds(TRUNK + line(points)) == []


def test_a_branch_leaning_the_other_way_gets_its_tee_on_that_side_of_the_junction():
    points = track_bends.square_branch((0, 0), 180.0, (-3, -3), WIDTH, WIDTH)
    assert flat(points) == near([(-0.6, 0), (-0.6, -0.6), (-3, -3)])
    assert kinds(TRUNK + line(points)) == []


def test_a_branch_steeper_than_45_degrees_turns_less_at_its_knee():
    far = (2.0, 2.0 * math.tan(math.radians(60)))
    points = track_bends.square_branch((0, 0), 0.0, far, WIDTH, WIDTH)
    assert flat(points) == near([(0.6 / math.tan(math.radians(60)), 0), (0.6 / math.tan(math.radians(60)), 0.6), far])
    assert kinds(TRUNK + line(points)) == []


def test_a_wide_track_gets_a_leg_that_still_shows_outside_its_copper():
    """A 0.4 mm branch on a 1.0 mm track: the leg shows 1.5 branch widths outside the track's edge."""
    points = track_bends.square_branch((0, 0), 0.0, (4, 4), 0.4, 1.0)
    assert flat(points) == near([(1.1, 0), (1.1, 1.1), (4, 4)])


def test_a_short_branch_gets_a_shorter_leg_and_keeps_a_track_width_of_its_own_line():
    """A branch 1.0 mm long: the full leg would take 0.85 of it and the next share 0.68, leaving the line 0.32 mm."""
    far = (1.0 / math.sqrt(2), 1.0 / math.sqrt(2))
    points = track_bends.square_branch((0, 0), 0.0, far, WIDTH, WIDTH)
    assert flat(points) == near([(0.48, 0), (0.48, 0.48), far])
    assert kinds(TRUNK + line(points)) == []


def test_the_leg_shrinks_to_the_room_the_track_has_ahead_of_the_junction():
    points = track_bends.square_branch((0, 0), 0.0, (3, 3), WIDTH, WIDTH, room=0.4)
    assert flat(points) == near([(0.39, 0), (0.39, 0.39), (3, 3)])


def test_the_leg_shrinks_until_it_fits_and_only_the_new_leg_is_asked_about():
    asked = []

    def fits(piece, width):
        asked.append((piece, width))
        return piece[1][1] < 0.45

    points = track_bends.square_branch((0, 0), 0.0, (3, 3), WIDTH, WIDTH, fits=fits)
    assert flat(points) == near([(0.39, 0), (0.39, 0.39), (3, 3)])
    assert [width for _, width in asked] == [WIDTH] * 3 and all(len(piece) == 2 for piece, _ in asked)


def test_a_branch_with_no_room_for_a_leg_is_an_error():
    with pytest.raises(ValueError, match=r"junction at \(0\.000, 0\.000\).*0\.304 mm"):
        track_bends.square_branch((0, 0), 0.0, (0.3, 0.3), WIDTH, WIDTH)
    with pytest.raises(ValueError, match=r"junction at \(0\.000, 0\.000\)"):
        track_bends.square_branch((0, 0), 0.0, (3, 3), WIDTH, WIDTH, room=0.2)
    with pytest.raises(ValueError, match=r"junction at \(0\.000, 0\.000\)"):
        track_bends.square_branch((0, 0), 0.0, (3, 3), WIDTH, WIDTH, fits=lambda piece, width: False)


def test_a_branch_nearer_than_45_degrees_to_its_track_is_an_error():
    """One knee turns 45 degrees at most; such a branch needs two."""
    far = (3.0, 3.0 * math.tan(math.radians(30)))
    with pytest.raises(ValueError, match=r"30\.0 degrees"):
        track_bends.square_branch((0, 0), 0.0, far, WIDTH, WIDTH)


# ---------------------------------------------------------------- on a board

def small_board(pcbnew, pad_at=None, via_at=None):
    board = pcbnew.BOARD()
    net = pcbnew.NETINFO_ITEM(board, "N")
    board.Add(net)

    def vector(x, y):
        import design_sources
        return pcbnew.VECTOR2I(*(pcbnew.FromMM(value) for value in design_sources.kicad_position(x, y)))

    for start, end in (((0, 0), (3, 0)), ((3, 0), (3, 3))):
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(vector(*start))
        track.SetEnd(vector(*end))
        track.SetWidth(pcbnew.FromMM(WIDTH))
        track.SetLayer(pcbnew.F_Cu)
        track.SetNet(net)
        board.Add(track)
    if via_at:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(vector(*via_at))
        via.SetWidth(pcbnew.FromMM(0.6))
        via.SetDrill(pcbnew.FromMM(0.3))
        via.SetNet(net)
        board.Add(via)
    if pad_at:
        footprint = pcbnew.FOOTPRINT(board)
        footprint.SetPosition(vector(*pad_at))
        pad = pcbnew.PAD(footprint)
        pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pad.SetLayerSet(pcbnew.PAD.SMDMask())
        pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
        pad.SetPosition(vector(*pad_at))
        pad.SetNet(net)
        footprint.Add(pad)
        board.Add(footprint)
    return board


def test_a_right_angle_on_a_board_is_found_with_its_layer_named():
    pcbnew = pytest.importorskip("pcbnew")
    violation, = track_bends.board_violations(small_board(pcbnew))
    assert (violation.kind, violation.layer, violation.point) == ("bend", "F.Cu", (3.0, 0.0))


def test_a_right_angle_under_a_pad_or_a_via_on_a_board_is_not_judged():
    pcbnew = pytest.importorskip("pcbnew")
    assert track_bends.board_violations(small_board(pcbnew, pad_at=(3, 0))) == []
    assert track_bends.board_violations(small_board(pcbnew, via_at=(3, 0))) == []
    assert len(track_bends.board_violations(small_board(pcbnew, pad_at=(0, 3)))) == 1


def test_a_board_track_becomes_a_segment_in_document_millimetres_with_its_groups_name():
    pcbnew = pytest.importorskip("pcbnew")
    board = small_board(pcbnew)
    first, second = sorted((item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK"),
                           key=lambda item: item.GetStart().x)  # the board lists its tracks in an order of its own
    group = pcbnew.PCB_GROUP(board)
    group.SetName("stage:one")
    board.Add(group)
    group.AddItem(second)
    assert track_bends.track_segment(first) == Segment("N", pcbnew.F_Cu, (0.0, 0.0), (3.0, 0.0), WIDTH, "")
    assert track_bends.track_segment(second) == Segment("N", pcbnew.F_Cu, (3.0, 0.0), (3.0, 3.0), WIDTH, "stage:one")


def test_a_board_track_takes_the_group_name_it_is_given_in_place_of_its_own():
    pcbnew = pytest.importorskip("pcbnew")
    board = small_board(pcbnew)
    track = next(item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK")
    assert track_bends.track_segment(track, group="asked").group == "asked"
