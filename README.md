# Autonomous Mobile Robot (AMR) — Software & Backend Setup

A differential-drive AMR running a full ROS 2 Humble stack on a Raspberry Pi 5, using LiDAR for odometry, SLAM mapping, and autonomous navigation. Motor commands are forwarded to an Arduino over USB serial via a custom ROS 2 bridge package.

---

## Hardware Overview

| Component | Details |
|---|---|
| Compute | Raspberry Pi 5 |
| OS | Raspberry Pi OS (64-bit) |
| LiDAR | RPLIDAR A1 (via USB, `/dev/ttyUSB0`) |
| Microcontroller | Arduino (connected via USB serial) |
| Motor Driver | L298N (driven via PWM from Arduino) |

> **Note on OS:** The Raspberry Pi 5 does not support Ubuntu 22.04, which is the officially recommended OS for ROS 2 Humble. For this reason, ROS 2 Humble runs inside a Docker container on top of Raspberry Pi OS. If you are using a **Raspberry Pi 4 or older**, Ubuntu 22.04 installs natively and ROS 2 Humble can be installed directly without Docker.

---

## Software Architecture

```
[ LiDAR (RPLIDAR A1) ]
        |
        | /scan (sensor_msgs/LaserScan)
        ↓
[ rf2o_laser_odometry ]  ──→  /odom
        |
        ↓
[ slam_toolbox ]  ──→  /map  (mapping mode)
                  ──→  localization (navigation mode)
        |
        ↓
[ nav2 stack ]  ──→  /cmd_vel (geometry_msgs/Twist)
        |
        ↓
[ serial_bridge_node ]  ──→  USB Serial  ──→  [ Arduino ]  ──→  [ L298N ]  ──→  Motors
```

Visualization is handled by **Foxglove Studio** over a WebSocket bridge running on the Pi.

---

## Installation

### Option A — Raspberry Pi 4 or older (native Ubuntu)

Raspberry Pi 4 and below support Ubuntu 22.04, so you can install ROS 2 Humble directly without Docker.

**1. Install ROS 2 Humble**

Follow the official guide: https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html

**2. Clone the repo into your home directory**

```bash
cd ~
git clone https://github.com/sudoVed/autonomous-mobile-robot.git
```

This places the repo at `~/autonomous-mobile-robot/`. The params files (`rf2o_params.yaml`, `slam_params.yaml`, `slam_localization_params.yaml`) live at the root of the repo, so all run commands reference them as `~/autonomous-mobile-robot/<file>.yaml`. If you clone the repo to a different location, update those paths in every run command accordingly.

**3. Install all dependencies**

```bash
sudo apt update

# SLAM, Nav2, visualization, and teleop
sudo apt install -y \
  ros-humble-slam-toolbox \
  ros-humble-nav2-bringup \
  ros-humble-nav2-planner \
  ros-humble-nav2-map-server \
  ros-humble-foxglove-bridge \
  ros-humble-teleop-twist-keyboard \
  python3-pip \
  python3-rosdep

# Python serial library (required by serial_bridge)
pip3 install pyserial

# Install build dependencies for workspace packages
# (rplidar_ros and rf2o_laser_odometry are built from source)
sudo rosdep init  # skip if already initialised
rosdep update
cd ~/autonomous-mobile-robot/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
```

**4. Build the workspace**

```bash
cd ~/autonomous-mobile-robot/ros2_ws
colcon build
source install/setup.bash
echo "source ~/autonomous-mobile-robot/ros2_ws/install/setup.bash" >> ~/.bashrc
```

---

### Option B — Raspberry Pi 5 (Docker)

The Raspberry Pi 5 does not support Ubuntu 22.04, so ROS 2 Humble must run inside a Docker container on top of Raspberry Pi OS.

**1. Install Docker on Raspberry Pi OS**

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# Log out and back in for the group change to take effect
```

**2. Clone the repo into your home directory**

```bash
cd ~
git clone https://github.com/sudoVed/autonomous-mobile-robot.git
```

**3. Create the Docker container (run once)**

```bash
docker run -it \
  --name ros2humble \
  --privileged \
  --network host \
  -v ~/autonomous-mobile-robot:/root/autonomous-mobile-robot \
  -v /dev:/dev \
  ros:humble \
  bash
```

> Mounting the repo into `/root/` inside the container ensures all `--params-file ~/...` paths resolve correctly.

**4. Inside the container — install dependencies and build**

```bash
apt update

# SLAM, Nav2, visualization, teleop, and workspace build deps
apt install -y \
  ros-humble-slam-toolbox \
  ros-humble-nav2-bringup \
  ros-humble-nav2-planner \
  ros-humble-nav2-map-server \
  ros-humble-foxglove-bridge \
  ros-humble-teleop-twist-keyboard \
  python3-pip \
  python3-rosdep \
  libeigen3-dev

# Python serial library (required by serial_bridge)
pip3 install pyserial

# Install build dependencies for workspace packages
rosdep init  # skip if already initialised
rosdep update
cd /root/autonomous-mobile-robot/ros2_ws
rosdep install --from-paths src --ignore-src -r -y

# Build
colcon build
source install/setup.bash
echo "source /root/autonomous-mobile-robot/ros2_ws/install/setup.bash" >> ~/.bashrc
```

**Starting the container in future sessions:**

```bash
# Start the container
docker start -ai ros2humble

# Open an additional shell inside the running container (from a new terminal)
docker exec -it ros2humble bash
```

---

## Terminal Management (tmux)

```bash
tmux                  # start a session

Ctrl+B then %         # split vertically
Ctrl+B then "         # split horizontally
Ctrl+B then arrow     # switch between panes
```

---

## ROS 2 Package Details

### 1. `rplidar_ros` [↗](https://github.com/slamtec/rplidar_ros)
Publishes raw LiDAR scan data from the RPLIDAR A1.

- **Topic published:** `/scan` (`sensor_msgs/LaserScan`)
- **Launch:**
  ```bash
  sudo chmod 666 /dev/ttyUSB0
  ros2 launch rplidar_ros rplidar_a1_launch.py
  ```
- To identify the correct port: `ls /dev/ttyUSB* /dev/ttyACM*`

---

### 2. `rf2o_laser_odometry` [↗](https://github.com/MAPIRlab/rf2o_laser_odometry)
Estimates the robot's pose by comparing consecutive LiDAR scans (scan matching). Does not require wheel encoders or IMU.

- **Subscribes to:** `/scan`
- **Publishes:** `/odom` (`nav_msgs/Odometry`)
- **Launch:**
  ```bash
  ros2 run rf2o_laser_odometry rf2o_laser_odometry_node --ros-args \
    --params-file ~/autonomous-mobile-robot/rf2o_params.yaml
  ```

---

### 3. `robot` (URDF / Robot Description)
Publishes the robot's URDF model and TF frame tree for visualization in Foxglove.

- **Launch:**
  ```bash
  ros2 launch robot display_robot.launch.py
  ```

---

### 4. `serial_bridge` *(custom package)*
A custom ROS 2 node that bridges `/cmd_vel` commands from the ROS stack to the Arduino over USB serial. This is the interface between the ROS 2 software stack and the physical hardware.

**How it works:**
- Subscribes to `/cmd_vel` (`geometry_msgs/Twist`)
- Reads `linear.x` (forward speed) and `angular.z` (turn rate)
- Normalizes both into left and right motor speed values in the range **-1.0 to 1.0** using differential drive kinematics
- Sends a serial packet to the Arduino in the format:
  ```
  left_speed,right_speed\n
  ```
  For example: `0.50,-0.30` means left motor at 50% forward, right motor at 30% reverse (turning right).

**Watchdog:** If no `/cmd_vel` message is received for more than 500 ms, the node automatically sends a stop command (`0.00,0.00`) to prevent the robot from continuing to move uncontrolled.

**Parameters (configurable via launch file):**

| Parameter | Default | Description |
|---|---|---|
| `port` | `/dev/ttyACM0` | Serial port for Arduino |
| `baud` | `115200` | Baud rate |
| `max_speed` | `0.5` | Max linear speed (m/s) |
| `max_turn` | `1.0` | Max angular speed (rad/s) |
| `watchdog_ms` | `500` | Stop timeout in milliseconds |

- **Launch:**
  ```bash
  ros2 launch serial_bridge serial_bridge.launch.py
  ```
- **Rebuild after edits:**
  ```bash
  cd ~/ros2_ws
  colcon build --packages-select serial_bridge
  source install/setup.bash
  ```

---

### 5. `slam_toolbox`
Handles both real-time SLAM mapping and localization on a pre-built map.

- **Mapping mode:**
  ```bash
  ros2 run slam_toolbox async_slam_toolbox_node --ros-args \
    --params-file ~/autonomous-mobile-robot/slam_params.yaml
  ```
- **Save the map:**
  ```bash
  ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: '/root/my_map'}"
  ros2 run nav2_map_server map_saver_cli -f /root/my_map
  ```
- **Localization mode (navigation):**
  ```bash
  ros2 run slam_toolbox localization_slam_toolbox_node --ros-args \
    --params-file ~/autonomous-mobile-robot/slam_localization_params.yaml
  ```

---

### 6. `nav2` (Navigation Stack)
Handles path planning and autonomous navigation using a saved map.

```bash
# Path planner
ros2 run nav2_planner planner_server

# Full nav2 stack (controller, bt_navigator, costmaps, etc.)
ros2 launch nav2_bringup navigation_launch.py use_sim_time:=false
```

---

### 7. `foxglove_bridge`
Streams all ROS topics over WebSocket to the Foxglove Studio browser visualizer.

```bash
ros2 launch foxglove_bridge foxglove_bridge_launch.xml
```

Open [Foxglove Studio](https://app.foxglove.dev), click **Open Connection**, and enter your Raspberry Pi's IP address.

---

### 8. `teleop_twist_keyboard`
Manual keyboard control for driving the robot during testing.

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

---

## Connecting to the Raspberry Pi (SSH)

Make sure your computer and the Raspberry Pi are on the same network, then connect via SSH to send commands remotely.

```bash
ssh <username>@<ip_address>
```

The default username on Raspberry Pi OS is `pi`. For example: `ssh pi@192.168.1.42`

---

### Finding the Raspberry Pi's IP address

**Option 1 — nmap (network scan)**

Install nmap if not already installed:

```bash
# Ubuntu/Debian
sudo apt install nmap

# macOS
brew install nmap

# Windows
# Download installer from https://nmap.org/download.html
```

First find your own machine's IP to determine the network range:

```bash
# Linux/macOS
ip a        # look for your active interface (e.g. eth0, wlan0)
# or
ifconfig

# Windows
ipconfig     # look for IPv4 Address under your active adapter
```

Then scan the network (replace the range to match your IP, e.g. if your IP is `192.168.0.105` scan `192.168.0.0/24`):

```bash
nmap -sn 192.168.1.0/24
```

Look for a host named `raspberrypi` in the results, or identify it by MAC address prefix — `B8:27:EB` for Pi 3/4, `D8:3A:DD` for Pi 5.

---

**Option 2 — arp (faster, no install needed)**

After the Pi has been on the network at least once:

```bash
arp -a
```

This lists all devices your machine has recently talked to. It does not show the name of the device, which is why nmap is preferred.

---

**Option 3 — ping the hostname directly**

Raspberry Pi OS broadcasts its hostname over mDNS, so you can often skip the IP lookup entirely:

```bash
ssh pi@raspberrypi.local
```

This works on most local networks without needing to find the IP at all.

---

## Running the Full Stack

All commands assume you are inside the ROS 2 environment — either a Docker shell (`docker exec -it ros2humble bash`) or a native terminal with ROS 2 sourced. Use `tmux` to manage multiple terminals in a single SSH session.

---

### Step 1 — Always start these first (every mode)

These four terminals are required regardless of whether you are mapping, navigating, or just driving manually. Start them in order and confirm each one is running before moving to the next.

**Terminal 1 — Foxglove visualization bridge**

Streams all ROS topics to the Foxglove Studio browser UI over WebSocket.

```bash
ros2 launch foxglove_bridge foxglove_bridge_launch.xml
```

Then open [https://app.foxglove.dev](https://app.foxglove.dev), click **Open Connection**, and enter your Raspberry Pi's IP address. To find the Pi's IP: `nmap -sn -R 192.168.1.0/24`

**Terminal 2 — Robot description**

Publishes the URDF model and all TF frames so Foxglove can render the robot correctly.

```bash
ros2 launch robot display_robot.launch.py
```

**Terminal 3 — LiDAR**

Starts the RPLIDAR A1 and publishes scan data to `/scan`. The `chmod` is needed every boot to grant serial access.

```bash
sudo chmod 666 /dev/ttyUSB0
ros2 launch rplidar_ros rplidar_a1_launch.py
```

If the LiDAR fails to start, check which port it's on and update the launch file if needed:

```bash
ls /dev/ttyUSB* /dev/ttyACM*
```

**Terminal 4 — Laser odometry**

Estimates the robot's position by comparing consecutive LiDAR scans. Publishes pose to `/odom`. No encoders or IMU required.

```bash
ros2 run rf2o_laser_odometry rf2o_laser_odometry_node --ros-args \
  --params-file ~/autonomous-mobile-robot/rf2o_params.yaml
```

---

### Step 2A — Mapping Mode

Use this mode to drive the robot around and build a map of the environment. Run after completing Step 1.

**Terminal 5 — SLAM (async)**

Builds the map in real time from `/scan` and `/odom`. The async mode is recommended for resource-constrained hardware like the Raspberry Pi.

```bash
ros2 run slam_toolbox async_slam_toolbox_node --ros-args \
  --params-file ~/autonomous-mobile-robot/slam_params.yaml
```

**Terminal 6 — Serial bridge**

Forwards `/cmd_vel` commands from the keyboard to the Arduino over USB serial so the motors respond.

```bash
ros2 launch serial_bridge serial_bridge.launch.py
```

**Terminal 7 — Keyboard teleop**

Drive the robot around the environment using arrow keys to build out the full map.

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

**Saving the map**

Once you have covered the full area, save the map from a new terminal (or a free pane):

```bash
# Save the pose graph (for reloading into slam_toolbox later)
ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: '$HOME/my_map'}"

# Save as a standard .pgm + .yaml map file (for nav2 and map_server)
ros2 service call /slam_toolbox/save_map slam_toolbox/srv/SaveMap "name: {data: '$HOME/my_map'}"
# OR alternatively:
ros2 run nav2_map_server map_saver_cli -f $HOME/my_map
```

This produces `my_map.pgm` (the map image) and `my_map.yaml` (metadata). Keep both files — they are required for navigation mode.

> **If the path doesn't resolve correctly:** On Docker use `/root/my_map`, on native Ubuntu use `~/my_map`.

---

### Step 2B — Navigation Mode

Use this mode to autonomously navigate using a previously saved map. Run after completing Step 1. You must have a saved map from a prior mapping session before using this mode.

**Terminal 5 — Localization**

Loads the saved map and continuously localizes the robot within it using incoming LiDAR scans.

```bash
ros2 run slam_toolbox localization_slam_toolbox_node --ros-args \
  --params-file ~/autonomous-mobile-robot/slam_localization_params.yaml
```

**Terminal 6 — Path planner**

Computes a path from the robot's current pose to a given goal pose.

```bash
ros2 run nav2_planner planner_server
```

**Terminal 7 — Nav2 full stack**

Launches the complete Nav2 stack: controller server, behavior tree navigator, local and global costmaps, recovery behaviors, and lifecycle management. This is what actually moves the robot toward a goal.

```bash
ros2 launch nav2_bringup navigation_launch.py use_sim_time:=false
```

Once all three are running, set a **Nav2 Goal** in Foxglove Studio (using the 2D goal pose tool) and the robot will plan and follow a path autonomously.

---

### Step 2C — Manual Movement (no SLAM or Nav2)

Use this to drive the robot manually without any mapping or navigation. Useful for quick hardware tests.

**Terminal 5 — Serial bridge**

```bash
ros2 launch serial_bridge serial_bridge.launch.py
```

**Terminal 6 — Keyboard teleop**

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Use the arrow keys to drive. The serial bridge will forward speed commands to the Arduino automatically.

---

## Debug Tools

```bash
# Find Raspberry Pi on the network
nmap -sn -R 192.168.1.0/24

# List connected serial devices
ls /dev/tty* | grep -E 'USB|ACM'

# Print one LiDAR scan
ros2 topic echo /scan --once

# Print one odometry message
ros2 topic echo /odom --once

# View the TF tree (generates a PDF)
ros2 run tf2_tools view_frames
```
