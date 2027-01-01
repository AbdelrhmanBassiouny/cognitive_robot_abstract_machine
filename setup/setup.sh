set -ex
curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key | gpg --dearmor > /usr/share/keyrings/ros.gpg
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/ros.gpg] http://packages.ros.org/ros2/ubuntu noble main" > /etc/apt/sources.list.d/ros.list
apt-get update -qq || true
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends $(awk '{print $1}' /opt/cram/rec/ros_packages.txt) libegl1 libgles2 libosmesa6 libgl1 python3-dev graphviz libgraphviz-dev build-essential ffmpeg >/opt/cram/apt.log 2>&1 || { tail -5 /opt/cram/apt.log; exit 1; }
cd /opt/cram
mkdir -p robocasa_repo robosuite_repo
curl -fsSL https://codeload.github.com/robocasa/robocasa/tar.gz/8471065 | tar xz --strip 1 -C robocasa_repo
curl -fsSL https://codeload.github.com/ARISE-Initiative/robosuite/tar.gz/5ce6643 | tar xz --strip 1 -C robosuite_repo
patch -p1 -d robosuite_repo < rec/robosuite_for_mujoco_4.patch
uv venv --python /usr/bin/python3.12 /opt/cram/venv
. /opt/cram/venv/bin/activate
export UV_LINK_MODE=copy
uv pip install --no-deps --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match -r rec/packages.txt
echo SETUP_DONE
