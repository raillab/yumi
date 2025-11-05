from __future__ import print_function
import time
from yumi import YumiRobot

if __name__ == "__main__":
    with YumiRobot() as yumi:
        q_left = [0, -130, 30, 0, 40, 0, 135]
        yumi.left.goto_state(q_left, v=20, a=50)

        q_right = [0, -130, 30, 0, 40, 0, -135]
        yumi.right.goto_state(q_right, v=20, a=50)

        time.sleep(1)
        print("Done.")
