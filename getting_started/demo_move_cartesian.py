from __future__ import print_function
from yumi import YumiRobot

if __name__ == "__main__":
    with YumiRobot() as yumi:
        pose = yumi.left.get_pose()
        pose[0] += 0.01   # +1 cm in X
        yumi.left.goto_pose(pose, v=20, a=50)
        print("Moved 1 cm in X")
