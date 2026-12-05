"""The whole exhibit on simulated boards."""

from hypothesis import given
from hypothesis import strategies as st

from aim import AimState
from tests.rig import Rig

presses = st.lists(st.tuples(st.booleans(), st.booleans(), st.floats(min_value=0.01, max_value=12)), max_size=12)


def test_starts_with_everything_off():
    rig = Rig()
    assert rig.exhibit.state == AimState.IDLE
    assert not rig.laser_on() and not rig.fog_on() and rig.fan_pwm() == 0


def test_a_press_turns_on_the_laser_and_it_turns_off_after_the_timeout():
    rig = Rig()
    timeout = rig.config.timing.laser_timeout_s
    rig.hold(left=False, right=True)
    rig.run(1)
    assert rig.laser_on() and rig.position() > 0
    rig.hold(left=False, right=False)
    rig.run(timeout - 0.1)
    assert rig.laser_on()
    rig.run(0.2)
    assert not rig.laser_on()


def test_a_press_restarts_the_timeout():
    rig = Rig()
    timeout = rig.config.timing.laser_timeout_s
    for _ in range(3):
        rig.hold(left=True, right=False)
        rig.run(0.1)
        rig.hold(left=False, right=False)
        rig.run(timeout - 1)
    assert rig.laser_on()


def test_holding_a_button_stops_at_the_limit():
    rig = Rig()
    aim = rig.config.aim
    rig.hold(left=True, right=False)
    rig.run(abs(aim.left_limit) / aim.speed + 3)
    assert rig.position() == aim.left_limit
    rig.hold(left=False, right=True)
    rig.run((aim.right_limit - aim.left_limit) / aim.speed + 3)
    assert rig.position() == aim.right_limit


@given(presses)
def test_the_laser_never_turns_past_a_limit(sequence):
    rig = Rig()
    aim = rig.config.aim
    for left, right, seconds in sequence:
        rig.hold(left=left, right=right)
        end = rig.now + seconds
        while rig.now < end:
            rig.run(0.05)
            assert aim.left_limit <= rig.position() <= aim.right_limit
            assert rig.laser_on() == (rig.exhibit.state != AimState.IDLE)


def test_fan_and_fog_follow_the_screen():
    rig = Rig()
    rig.exhibit.set_atmosphere(fan_speed=50)
    assert rig.fan_pwm() == 0
    rig.exhibit.set_atmosphere(fan_on=True)
    assert rig.fan_pwm() == 128
    rig.exhibit.set_atmosphere(fog_on=True)
    assert rig.fog_on()


def test_shutdown_turns_everything_off():
    rig = Rig()
    rig.exhibit.set_atmosphere(fan_on=True, fog_on=True)
    rig.hold(left=True, right=False)
    rig.run(0.5)
    rig.exhibit.shutdown()
    assert not rig.laser_on() and not rig.fog_on() and rig.fan_pwm() == 0
