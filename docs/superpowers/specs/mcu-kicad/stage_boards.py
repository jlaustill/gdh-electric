"""Test support: the committed board as one stage leaves it. The committed board carries every stage, so a test of one
stage deletes the later stages' groups first (their copper would otherwise stand where the test lays its own)."""
import check_board
import route_critical
import route_escape
import route_remaining

LATER_STAGES = (route_escape.ESCAPE_GROUP, route_remaining.REMAINING_GROUP, check_board.FINISHED_GROUP)


def critical_board():
    """The committed board as the critical stage leaves it: the escape, remaining and finished groups deleted."""
    import pcbnew
    board = pcbnew.LoadBoard(str(route_critical.BOARD_PATH))
    for name in LATER_STAGES:
        route_critical.delete_group(board, name)
    return board


def escaped_board():
    """The committed board as the escape stage leaves it: the critical stage's board with the escape table laid again."""
    board = critical_board()
    route_escape.lay_escape(board, route_escape.read_escape_routes())
    return board
