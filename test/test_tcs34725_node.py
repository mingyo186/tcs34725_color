# Copyright 2025 The tcs34725_color Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""Launch test for TCS34725 RGB color sensor node."""

import unittest

import launch
import launch_ros.actions
import launch_testing
import launch_testing.actions
import launch_testing.markers
from launch_testing_ros import WaitForTopics
import pytest
from rcl_interfaces.srv import SetParameters
import rclpy
from rclpy.parameter import Parameter
from sensor_msgs.msg import Illuminance
from std_msgs.msg import ColorRGBA
from std_srvs.srv import Trigger


@pytest.mark.launch_test
@launch_testing.markers.keep_alive
def generate_test_description():
    """Launch TCS34725 node in fake_mode for testing."""
    tcs34725_node = launch_ros.actions.Node(
        package='tcs34725_color',
        executable='tcs34725_node.py',
        name='tcs34725_color_node',
        parameters=[{
            'fake_mode': True,
            'publish_rate': 50.0,
        }],
    )

    return launch.LaunchDescription([
        tcs34725_node,
        launch_testing.actions.ReadyToTest(),
    ]), {'tcs34725_node': tcs34725_node}


class TestTCS34725Topics(unittest.TestCase):
    """Verify that the color and illuminance topics publish valid data."""

    def test_color_topic_published(self):
        """Color topic should receive at least one message."""
        topic_list = [('tcs34725/color', ColorRGBA)]
        with WaitForTopics(topic_list, timeout=10.0) as wait:
            received = wait.topics_received()
            self.assertEqual(received, {'tcs34725/color'})

    def test_color_values(self):
        """RGB values should be in 0.0-1.0 range."""
        topic_list = [('tcs34725/color', ColorRGBA)]
        with WaitForTopics(
            topic_list, timeout=10.0, messages_received_buffer_length=5
        ) as wait:
            msgs = wait.received_messages('tcs34725/color')
            self.assertGreater(len(msgs), 0)
            for msg in msgs:
                self.assertGreaterEqual(msg.r, 0.0)
                self.assertLessEqual(msg.r, 1.0)
                self.assertGreaterEqual(msg.g, 0.0)
                self.assertLessEqual(msg.g, 1.0)
                self.assertGreaterEqual(msg.b, 0.0)
                self.assertLessEqual(msg.b, 1.0)

    def test_illuminance_topic_published(self):
        """Illuminance topic should receive at least one message."""
        topic_list = [('tcs34725/illuminance', Illuminance)]
        with WaitForTopics(topic_list, timeout=10.0) as wait:
            received = wait.topics_received()
            self.assertEqual(received, {'tcs34725/illuminance'})


class TestTCS34725Services(unittest.TestCase):
    """Verify calibrate and reset services."""

    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node('test_tcs34725_services')

    def tearDown(self):
        self.node.destroy_node()

    def test_calibrate_service(self):
        """Calibrate should return success=True with 'fake' in message."""
        client = self.node.create_client(Trigger, 'tcs34725/calibrate')
        self.assertTrue(
            client.wait_for_service(timeout_sec=10.0),
            'calibrate service not available',
        )

        future = client.call_async(Trigger.Request())
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done(), 'calibrate call timed out')

        result = future.result()
        self.assertTrue(result.success)
        self.assertIn('fake', result.message.lower())
        self.node.destroy_client(client)

    def test_reset_service(self):
        """Reset should return success=True with 'reset complete' message."""
        client = self.node.create_client(Trigger, 'tcs34725/reset')
        self.assertTrue(
            client.wait_for_service(timeout_sec=10.0),
            'reset service not available',
        )

        future = client.call_async(Trigger.Request())
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done(), 'reset call timed out')

        result = future.result()
        self.assertTrue(result.success)
        self.assertIn('reset complete', result.message.lower())
        self.node.destroy_client(client)


class TestTCS34725Parameters(unittest.TestCase):
    """Verify runtime parameter changes."""

    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node('test_tcs34725_params')

    def tearDown(self):
        self.node.destroy_node()

    def test_change_publish_rate(self):
        """Publish_rate should be changeable at runtime."""
        client = self.node.create_client(
            SetParameters, 'tcs34725_color_node/set_parameters')
        self.assertTrue(
            client.wait_for_service(timeout_sec=10.0),
            'set_parameters service not available',
        )

        request = SetParameters.Request()
        request.parameters = [
            Parameter('publish_rate', value=20.0).to_parameter_msg(),
        ]
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done(), 'set_parameters call timed out')

        result = future.result()
        self.assertTrue(result.results[0].successful)
        self.node.destroy_client(client)


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    """Verify clean shutdown."""

    def test_exit_code(self, proc_info):
        """Node should exit cleanly."""
        launch_testing.asserts.assertExitCodes(
            proc_info, allowable_exit_codes=[0, -2, -15])
