#!/usr/bin/env python3
"""Plan and preview an OMX-F ping-pong throw without sending motor commands."""

import argparse
import math

import numpy as np
from scipy.optimize import differential_evolution, lsq_linear

from preview_ball_throw import ARM_JOINTS, kinematics, read_chain, read_live_state


GRAVITY = 9.81
SPEED_LIMIT = 1.8
ACCELERATION_LIMIT = 12.0


def ballistic_velocity(release, target, flight_time):
    velocity = (target - release) / flight_time
    velocity[2] += GRAVITY * flight_time / 2
    return velocity


def landing_at_height(position, velocity, height):
    discriminant = velocity[2] ** 2 + 2 * GRAVITY * (position[2] - height)
    if discriminant < 0:
        return None
    flight_time = (velocity[2] + math.sqrt(discriminant)) / GRAVITY
    if flight_time <= 0:
        return None
    landing = position + velocity * flight_time
    landing[2] -= GRAVITY * flight_time ** 2 / 2
    return landing


def ramp_duration(velocity):
    return max(0.12, 1.5 * np.max(np.abs(velocity)) / ACCELERATION_LIMIT)


def ramp_state(release, velocity, duration, offset):
    """Sample a continuous-acceleration symmetric ramp around the release."""
    fraction = min(abs(offset) / duration, 1.0)
    integral = fraction - fraction ** 3 + fraction ** 4 / 2
    position = release + math.copysign(duration * integral, offset) * velocity
    speed = (1 - 3 * fraction ** 2 + 2 * fraction ** 3) * velocity
    return position, speed


def find_release(chain, measured, target, minimum_tcp_height=0.0):
    # Keep the wrist roll fixed and screen a limited forward-facing working region.
    lower = np.array([measured[0] - .3, -1.82, -1.50, -1.40])
    upper = np.array([measured[0] + .3, 1.58, 1.60, 1.40])

    def evaluate(candidate):
        q = np.r_[candidate[:4], measured[4]]
        flight = candidate[4]
        point, jacobian, urdf_limits = kinematics(chain, dict(zip(ARM_JOINTS, q)))
        desired = ballistic_velocity(point, target, flight)
        capped = np.minimum(urdf_limits[:4], SPEED_LIMIT)
        solved = lsq_linear(jacobian[:, :4], desired, bounds=(-capped, capped), lsq_solver='exact')
        velocity = np.r_[solved.x, 0.0]
        ramp = ramp_duration(velocity)
        before = q[:4] - velocity[:4] * ramp / 2
        after = q[:4] + velocity[:4] * ramp / 2
        bounds_error = max(0, np.max(lower - before), np.max(before - upper),
                           np.max(lower - after), np.max(after - upper))
        region_error = max(0, .16 - point[0], point[0] - .37,
                           .10 - point[2], point[2] - .26,
                           abs(point[1] - target[1]) - .06)
        ramp_heights = [
            kinematics(chain, dict(zip(ARM_JOINTS, np.r_[positions, measured[4]])))[0][2]
            for positions in (before, after)
        ]
        height_error = max(0, minimum_tcp_height - min(ramp_heights))
        rising_at_target = max(0, desired[2] - GRAVITY * flight)
        residual = float(np.linalg.norm(jacobian @ velocity - desired))
        constraints = max(bounds_error, region_error, rising_at_target, height_error)
        score = residual + 20 * constraints + .002 * np.linalg.norm(q - measured)
        return score, q, point, velocity, ramp, residual, constraints

    bounds = [*zip(lower, upper), (.16, .55)]
    result = differential_evolution(
        lambda candidate: evaluate(candidate)[0], bounds, seed=11,
        maxiter=45, popsize=8, polish=False,
    )
    return evaluate(result.x)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--distance-cm', type=float, default=40.0)
    parser.add_argument('--target-height-cm', type=float, default=8.0)
    parser.add_argument('--minimum-tcp-height-cm', type=float, default=0.0)
    args = parser.parse_args()
    if not math.isfinite(args.distance_cm) or args.distance_cm <= 0:
        parser.error('Distance must be positive and finite.')
    if not math.isfinite(args.target_height_cm) or args.target_height_cm < 0:
        parser.error('Target height must be nonnegative and finite.')
    if not math.isfinite(args.minimum_tcp_height_cm) or args.minimum_tcp_height_cm < 0:
        parser.error('Minimum TCP height must be nonnegative and finite.')

    chain = read_chain()
    sample = read_live_state()
    measured = np.array([sample[name] for name in ARM_JOINTS])
    current, _, _ = kinematics(chain, sample)
    target = current + np.array([args.distance_cm / 100, 0, 0])
    target[2] = args.target_height_cm / 100
    minimum_height = args.minimum_tcp_height_cm / 100
    _, q, release, velocity, ramp, error, constraints = find_release(
        chain, measured, target, minimum_height,
    )
    heights = []
    for offset in np.linspace(-ramp, ramp, 101):
        joints, _ = ramp_state(q, velocity, ramp, offset)
        point, _, _ = kinematics(chain, dict(zip(ARM_JOINTS, joints)))
        heights.append(point[2])
    reachable = error <= 0.06 and constraints <= 1e-6 and min(heights) >= minimum_height

    print('Measured TCP (m):', current.round(4))
    print('Target (m):', target.round(4))
    print('Candidate TCP release (m):', release.round(4))
    print('Arm release speed (rad/s):', velocity.round(3))
    print(f'Velocity residual: {error:.3f} m/s')
    print(f'Lowest sampled TCP height: {100 * min(heights):.2f} cm')
    print('Kinematic screening:', 'passed' if reachable else 'failed')
    if reachable:
        start_q, _ = ramp_state(q, velocity, ramp, -ramp)
        end_q, _ = ramp_state(q, velocity, ramp, ramp)
        print(f'Acceleration and braking duration per segment: {ramp:.3f} s')
        print('Ramp start / release / ramp end (rad):')
        for joints in (start_q, q, end_q):
            print(joints.round(4))
        print(f'Peak ramp acceleration: {1.5 * np.max(np.abs(velocity)) / ramp:.2f} rad/s²')
        print('Estimated target-plane offsets at release timing offsets:')
        for milliseconds in (-20, 0, 20):
            joints, speeds = ramp_state(q, velocity, ramp, milliseconds / 1000)
            point, jacobian, _ = kinematics(chain, dict(zip(ARM_JOINTS, joints)))
            landing = landing_at_height(point, jacobian @ speeds, target[2])
            if landing is not None:
                offset = 100 * (landing - target)
                print(f'{milliseconds:+} ms: dx={offset[0]:+.1f} cm, dy={offset[1]:+.1f} cm')
    print('Preview only: does not check link clearance, gripper release delay or air drag.')
    return 0 if reachable else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from error
