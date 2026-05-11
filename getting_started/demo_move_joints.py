from __future__ import print_function
import time
from yumipy import YuMiRobot, YuMiState

if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        q_left = YuMiState([0, -130, 30, 0, 40, 0, 135])
        yumi.left.goto_state(q_left)

        q_right = YuMiState([0, -130, 30, 0, 40, 0, -135])
        yumi.right.goto_state(q_right)

        time.sleep(1)
        print("Done.")
    finally:
        yumi.stop()
