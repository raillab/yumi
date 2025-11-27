import yumipy as yp

# https://berkeleyautomation.github.io/yumipy/install/install.html
# This is the link to website where you can find documentation

# z = -0.075 is the z coordinate value you want to use to pick up blocks
# You probably want to move the arm to a z coordinate value of about 0.075 above
# the block before moving the arm down to z = -0.075 in order to avoid collisions. 

y = yp.YuMiRobot()

home_l = yp.YuMiState([0,-130,30,0,40,0,135])
home_r = yp.YuMiState([0,-130,30,0,40,0,-135])

gripper_rotated_l = yp.YuMiState([0,-130,40,0,-34,-14,135]) 
gripper_rotated_r = yp.YuMiState([0,-130,40,0,-34,14,-135])

coord_left_mid_ready = [0.4, 0.2, 0.15]
coord_right_mid_ready = [0.4, -0.2, 0.15]


def get_z_adj(x_co_ord):
    # The z adj to add linearly increases as the x-coord increases. Thus these values below
    # were just determined by solving a straight line equation after determining two points
    # on the straight line manually
    z_adj = 0.0339*x_co_ord - 0.0073
    return z_adj

def move_gripper_to_co_ord(co_ord, arm):
    # I think this code can just be replaced with arm.goto_pose(co_ord)
    # For any z-value the arm seems to go lower when further away. To compensate, a 
    # value is added to the destination z-coord which is based on the destination x-coord
    z_adj = get_z_adj(co_ord[0])
    delta_to_move = co_ord - arm.get_pose().translation
    arm.goto_pose_delta((delta_to_move[0], delta_to_move[1], delta_to_move[2]+z_adj))

def ready():
    """
    Gets robot in position to move pieces
    """
   
    y.left.goto_state(gripper_rotated_l)
    y.right.goto_state(gripper_rotated_r)
    y.right.open_gripper()
    y.left.open_gripper()
    # y.calibrate_grippers()
    # y.stop()


def ready_no_collision():
    # Gets robot in position to move pieces but first moves arms to an intermediate position
    # to avoid collisions. You probably want to use this if the arms in odd positions and you need
    # to get them back into the ready position.
    move_gripper_to_co_ord(coord_left_mid_ready, y.left)
    move_gripper_to_co_ord(coord_right_mid_ready, y.right)
    ready()

def home():
    """
    Gets robot back to calibration position
    """
    y.right.goto_state(home_r)
    y.left.goto_state(home_l)
    y.right.open_gripper()
    y.left.open_gripper()
    # y.stop()


#move_gripper_to_co_ord([0.215, -0.21537, 0.075], y.right)
home()
# ready()
# ready_no_collision()

print('Finshed')