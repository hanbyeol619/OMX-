#!/usr/bin/env python3
"""Run the taught-pose throw controller offline without starting a ROS node."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np
from std_srvs.srv import SetBool


HOME = Path.home()
sys.path.insert(0, str(HOME / 'physical_ai_tools/physical_ai_server'))
from physical_ai_server import throw_controller as throw  # noqa: E402


def main():
    model = HOME / 'open_manipulator/open_manipulator_description/urdf/omx_f/omx_f.urdf.xacro'
    geometry = throw.OmxGeometry(subprocess.check_output(['xacro', str(model)], text=True))
    current = np.array([-.0153, -1.5601, 1.3085, .7731, -.0383, .17])
    swing = current + np.array([.10, .08, -.10, .12, 0., 0.])
    node = Mock()
    node.get_publishers_info_by_topic.return_value = []
    clock = [10.0]
    stop_act = Mock()

    with TemporaryDirectory() as directory, patch.dict(os.environ, {
        'OMX_THROW_SETTINGS': str(Path(directory) / 'settings.json'),
        'OMX_THROW_ENABLE_HARDWARE': '0',
        'OMX_THROW_ENABLE_RELEASE': '0',
    }), patch.object(throw, 'ActionClient') as client, patch.object(
        throw.time, 'monotonic', side_effect=lambda: clock[0],
    ):
        controller = throw.ThrowController(node, stop_act)
        controller.geometry = geometry
        controller.state = (clock[0], current)
        controller.save(throw.DEFAULTS.copy(), {
            'ready': current.tolist(), 'swing': swing.tolist(), 'reset': current.tolist(),
        })
        controller.claim()
        stop_act.assert_called_once()
        controller.run('swing_test')
        assert all(abs(sample.positions[5] - .17) < 1e-9
                   for sample in controller.plan.goal.trajectory.points)
        controller.stop()
        controller.run('throw')
        print(controller.message)
        for seconds, phase in controller.plan.phases:
            clock[0] = controller.motion_start + seconds + 1e-7
            controller.tick()
            assert controller.phase == phase
            print(phase)
        clock[0] = controller.motion_start + controller.plan.duration + .01
        controller.tick()
        assert not controller.busy
        result = controller.set_dry(SetBool.Request(data=False), SetBool.Response())
        assert not result.success
        client.return_value.send_goal_async.assert_not_called()
        controller.give_back()
        assert json.loads(controller.status())['owner'] == 'act'
        print('Dry Run passed. No ROS node or hardware motion was started.')


if __name__ == '__main__':
    main()
