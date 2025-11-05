# Build
docker build -f Dockerfile.ros -t yumi-ros:kinetic .

# Run (interactive, with ROS env + workspace sourced via .bashrc)
docker run -it --rm --network host --name yumi-ros yumi-ros:kinetic
