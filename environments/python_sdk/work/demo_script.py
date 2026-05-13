import copy
import time

from yumipy import YuMiRobot, YuMiState
from yumipy.yumi_exceptions import YuMiControlException

HOME_STATE = YuMiState([78.82, -104.16, 48.51, -172.9, 89.13, 129.39, -105.23])

# Board-frame constants in mm; converted to metres at the API boundary.
# With CELL_LENGTH=50 the board spans 350 mm in X; row 7 sits at
# ROW_1_X + 300. The right arm's reach maxes around X ~ 500 mm, so
# ROW_1_X must be <= ~200 if every row needs to be visited.
ROW_1_X = 200            # board's first row, in mm along yumi base X
COL_A_Y = 190            # board's "a" file, in mm along yumi base Y
CELL_LENGTH = 50         # mm per square
BOARD_SURFACE_Z = 50     # height of the board surface above yumi base Z (mm) - CALIBRATE for your setup
HOVER_HEIGHT = 80        # how far above the board to keep the TCP (mm)
HOVER_DURATION = 1.0     # seconds the TCP holds at the cell before returning


def _cell_to_xy_mm(row, column):
    if isinstance(column, str):
        col_index = ord(column.lower()) - ord('a')
    else:
        col_index = column
    row_index = int(row) - 1

    if not (0 <= row_index <= 7):
        raise ValueError("row must be 1-8")
    if not (0 <= col_index <= 7):
        raise ValueError("column must be a-h (or 0-7)")

    target_x = ROW_1_X + row_index * CELL_LENGTH
    target_y = COL_A_Y - col_index * CELL_LENGTH
    return target_x, target_y


def go_home():
    yumi.right.goto_state(HOME_STATE)


def safe_hover(row, column, hover_z_mm, hover_duration=None):
    """Visit a cell via a safe-Z transit and return to the start pose.

    Path (every segment linear Cartesian, orientation inherited from start):
        start                                  (start.x,  start.y,  start.z)
      -> lift                                  (start.x,  start.y,  hover_z)
      -> traverse                              (cell.x,   cell.y,   hover_z)
      -> hold for hover_duration seconds
      -> traverse back                         (start.x,  start.y,  hover_z)
      -> descend                               (start.x,  start.y,  start.z)

    Useful when the start pose is at table height (e.g. directly after
    go_home()) and you want to slide above the board without scraping it.

    Returns True on success, False on Unreachable (tries to recover to start).
    """
    if hover_duration is None:
        hover_duration = HOVER_DURATION

    target_x, target_y = _cell_to_xy_mm(row, column)
    hover_z_m = hover_z_mm / 1000.0

    start_pose = yumi.right.get_pose()

    lift_pose = copy.deepcopy(start_pose)
    lift_pose.translation[2] = hover_z_m

    over_pose = copy.deepcopy(lift_pose)
    over_pose.translation[0] = target_x / 1000.0
    over_pose.translation[1] = target_y / 1000.0

    return_pose = copy.deepcopy(over_pose)
    return_pose.translation[0] = start_pose.translation[0]
    return_pose.translation[1] = start_pose.translation[1]

    try:
        yumi.right.goto_pose(lift_pose, linear=True)
        yumi.right.goto_pose(over_pose, linear=True)
        time.sleep(hover_duration)
        yumi.right.goto_pose(return_pose, linear=True)
        yumi.right.goto_pose(start_pose, linear=True)
    except YuMiControlException as e:
        if 'Unreachable' in str(e):
            print("skip cell %s%d - unreachable" % (column, row))
            try:
                yumi.right.goto_pose(start_pose, linear=True)
            except YuMiControlException:
                pass
            return False
        raise
    return True


def move_to_cell(row, column, z_mm=None):
    """Visit cell (row, column) with the right gripper, then return.

    Captures the current pose as 'start', moves to (cell_x, cell_y) while
    keeping the start pose's orientation AND Z unchanged, holds for
    HOVER_DURATION, then moves back to start. Pass z_mm to override Z.

    Motion is linear Cartesian (linear=True): the TCP slides in a straight
    line in the lateral plane, with orientation and (by default) Z fixed.

    Returns True if the cell was reached, False if the controller reported
    'Unreachable Pose'. Other YuMiControlExceptions still propagate.
    """
    target_x, target_y = _cell_to_xy_mm(row, column)

    start_pose = yumi.right.get_pose()
    visit_pose = copy.deepcopy(start_pose)
    visit_pose.translation[0] = target_x / 1000.0
    visit_pose.translation[1] = target_y / 1000.0
    if z_mm is not None:
        visit_pose.translation[2] = z_mm / 1000.0

    try:
        yumi.right.goto_pose(visit_pose, linear=True)
    except YuMiControlException as e:
        if 'Unreachable' in str(e):
            print("skip cell %s%d - unreachable" % (column, row))
            return False
        raise
    time.sleep(HOVER_DURATION)
    yumi.right.goto_pose(start_pose, linear=True)
    return True


if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        print("Current pose translation:", yumi.right.get_pose().translation)
        go_home()
        # Pattern 1: safe-Z visits. Lift up off the table, slide laterally,
        # hover, slide back, descend. Use this when the start pose is low.
        for col in 'abcdefgh':
            safe_hover(1, col, hover_z_mm=BOARD_SURFACE_Z + HOVER_HEIGHT)

        # Pattern 2: lateral-only at the *current* Z. Use this when you've
        # already raised the arm (manually jogged, or after a safe_hover
        # didn't descend) and just want pure XY sweeps.
        #
        # for col in 'abcdefgh':
        #     move_to_cell(1, col)
    finally:
        yumi.stop()
