from __future__ import print_function
from yumipy import YuMiRobot

if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        pose = yumi.left.get_pose()
        yumi.left.goto_pose_delta((0.01, 0.0, 0.0))
        print("Moved 1 cm in X")
    finally:
        yumi.stop()
