"""Publish synchronized Cartesian replay streams in the recorded source frame."""
import math

import rclpy
from geometry_msgs.msg import PointStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from .core import RATE_HZ, MotionFilter, inject_jitter, load_trial, synthetic_trial

from .recorded import RECORDED_HZ, TRIALS, load_recorded


class Replay(Node):
    def __init__(self):
        super().__init__("motion_lab")
        trial = self.declare_parameter("trial", "").value
        instrument = self.declare_parameter("instrument", "PSM1").value
        amplitude = self.declare_parameter("jitter_mm", 0.8).value
        frame_id = self.declare_parameter("frame_id", "trajectory_source").value
        if instrument not in ("PSM1", "PSM2") or not math.isfinite(amplitude) or amplitude < 0 or not frame_id:
            raise ValueError("Set a valid instrument, nonnegative jitter, and nonempty frame ID")

        self.frame_id = frame_id
        archive = self.declare_parameter("recorded_archive", "").value
        trial_name = self.declare_parameter("recorded_trial", "dynamic_physical").value
        scale = self.declare_parameter("metres_per_unit", 0.0).value
        self.commanded = None
        rate = RATE_HZ
        if archive:
            if trial or trial_name not in TRIALS:
                raise ValueError("Select one source and a valid recorded trial")
            recording = load_recorded(archive, trial_name, scale)
            self.reference = recording.measured
            self.commanded = recording.commanded
            rate = RECORDED_HZ
        else:
            self.reference = load_trial(trial, instrument) if trial else synthetic_trial()
        self.noisy = inject_jitter(self.reference, amplitude, rate_hz=rate)
        self.filters = MotionFilter(rate)
        streams = ["reference", "noisy", "fixed", "adaptive"]
        if self.commanded is not None:
            streams.append("commanded")
        self.index = 0
        self.stream_publishers = {
            name: self.create_publisher(PointStamped, f"~/{name}", 10)
            for name in streams
        }
        self.timer = self.create_timer(1 / rate, self.publish_frame)

    def publish_frame(self):
        point = self.noisy[self.index]
        fixed, adaptive = self.filters.update(point)
        stamp = self.get_clock().now().to_msg()
        positions = [self.reference[self.index], point, fixed, adaptive]
        if self.commanded is not None:
            positions.append(self.commanded[self.index])
        for name, position in zip(self.stream_publishers, positions):
            message = PointStamped()
            message.header.stamp = stamp
            message.header.frame_id = self.frame_id
            message.point.x, message.point.y, message.point.z = map(float, position)
            self.stream_publishers[name].publish(message)

        self.index += 1
        if self.index == len(self.reference):
            self.timer.cancel()
            self.get_logger().info(f"Published {self.index} frames. Replay complete.")


def main():
    rclpy.init()
    node = None
    try:
        node = Replay()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
