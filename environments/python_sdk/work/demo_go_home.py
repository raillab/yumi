import numpy as np
from autolab_core import RigidTransform
from yumipy import YuMiRobot

HOME_POSE_LEFT = RigidTransform(
    rotation=np.array([[ 0.42123368, -0.24800757,  0.87238434],
                       [-0.09806067, -0.96870106, -0.22804025],
                       [ 0.90163534,  0.01051164, -0.4323693 ]]),
    translation=np.array([0.12996002, 0.1434, 0.12996002], dtype=np.float32),
    from_frame='tool', to_frame='world',
)

HOME_POSE_RIGHT = RigidTransform(
    rotation=np.array([[ 0.43095766,  0.26677856,  0.86203521],
                       [ 0.13794481, -0.96354772,  0.22923135],
                       [ 0.89176607,  0.02012428, -0.45204899]]),
    translation=np.array([0.1235, -0.14731, 0.12949002], dtype=np.float32),
    from_frame='tool', to_frame='world',
)


if __name__ == "__main__":
    yumi = YuMiRobot()
    try:
        yumi.left.goto_pose(HOME_POSE_LEFT)
        yumi.right.goto_pose(HOME_POSE_RIGHT)
        print("Both arms returned to home pose.")
    finally:
        yumi.stop()
