import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import serial
import serial.serialutil


class SerialBridgeNode(Node):
    def __init__(self):
        super().__init__('serial_bridge_node')

        self.declare_parameter('port',        '/dev/ttyUSB0')
        self.declare_parameter('baud',        9600)
        self.declare_parameter('max_speed',   0.5)
        self.declare_parameter('max_turn',    1.0)
        self.declare_parameter('watchdog_ms', 500)

        port             = self.get_parameter('port').value
        baud             = self.get_parameter('baud').value
        self.max_speed   = self.get_parameter('max_speed').value
        self.max_turn    = self.get_parameter('max_turn').value
        watchdog_ms      = self.get_parameter('watchdog_ms').value

        self.ser = None
        try:
            self.ser = serial.Serial(port, baud, timeout=1)
            self.get_logger().info(f'Serial opened: {port} @ {baud} baud')
        except serial.serialutil.SerialException as e:
            self.get_logger().error(f'Could not open {port}: {e}')

        self.sub = self.create_subscription(Twist, '/cmd_vel', self.cmd_callback, 10)
        self.watchdog_timer = self.create_timer(watchdog_ms / 1000.0, self.watchdog_callback)
        self.last_msg_time = self.get_clock().now()
        self.is_stopped = True

        self.get_logger().info(f'serial_bridge_node ready | max_speed={self.max_speed} max_turn={self.max_turn} watchdog={watchdog_ms}ms')

    def cmd_callback(self, msg: Twist):
        self.last_msg_time = self.get_clock().now()

        lin = msg.linear.x
        ang = msg.angular.z

        left  = (lin / self.max_speed) - (ang / self.max_turn)
        right = (lin / self.max_speed) + (ang / self.max_turn)
        left  = -(max(-1.0, min(1.0, left)))
        right = max(-1.0, min(1.0, right))

        self.get_logger().info(
            f'cmd_vel  → lin={lin:.3f}  ang={ang:.3f} | '
            f'L={left:.2f}  R={right:.2f}'
        )

        self.is_stopped = False
        self._send(left, right)

    def watchdog_callback(self):
        elapsed_ms = (self.get_clock().now() - self.last_msg_time).nanoseconds / 1e6
        if elapsed_ms > self.get_parameter('watchdog_ms').value:
            if not self.is_stopped:
                self.get_logger().warn(f'No /cmd_vel for {elapsed_ms:.0f}ms — sending STOP')
                self.is_stopped = True
            self._send(0.0, 0.0)

    def _send(self, left: float, right: float):
        packet = f'{left:.2f},{right:.2f}\n'
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(packet.encode())
                self.get_logger().info(f'TX → {packet.strip()}')
            except serial.serialutil.SerialException as e:
                self.get_logger().error(f'Serial write failed: {e}')
        else:
            self.get_logger().warn(f'[NO SERIAL] would send: {packet.strip()}')

    def destroy_node(self):
        self.get_logger().info('Shutting down — sending STOP')
        self._send(0.0, 0.0)
        if self.ser and self.ser.is_open:
            self.ser.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = SerialBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
