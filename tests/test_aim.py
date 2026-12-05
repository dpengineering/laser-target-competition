"""Rules of the aim state machine, with no hardware."""

from hypothesis import given
from hypothesis import strategies as st

from aim import OUTPUTS, AimInputs, AimState, Motion, next_state
from config import Timing

TIMING = Timing()
MOVING = {AimState.MOVING_LEFT, AimState.MOVING_RIGHT}
states = st.sampled_from(AimState)
inputs = st.builds(AimInputs, left_pressed=st.booleans(), right_pressed=st.booleans(), motor_stopped=st.booleans(),
                   seconds_since_press=st.floats(min_value=0, max_value=60))


def test_every_state_has_outputs():
    assert set(OUTPUTS) == set(AimState)


@given(states, inputs)
def test_the_laser_is_on_while_a_button_is_pressed(state, aim_inputs):
    if aim_inputs.direction != Motion.STOP:
        assert OUTPUTS[next_state(state, aim_inputs, TIMING)].laser_on


@given(states, inputs)
def test_the_motor_moves_only_toward_the_one_pressed_button(state, aim_inputs):
    assert OUTPUTS[next_state(state, aim_inputs, TIMING)].motion in (aim_inputs.direction, Motion.STOP)


@given(states, inputs)
def test_the_motor_stops_before_it_changes_direction(state, aim_inputs):
    new = next_state(state, aim_inputs, TIMING)
    if new in MOVING and new != state:
        assert state not in MOVING
        assert state != AimState.BRAKING or aim_inputs.motor_stopped


@given(states, inputs)
def test_the_laser_turns_off_only_after_the_timeout(state, aim_inputs):
    was_on = OUTPUTS[state].laser_on
    is_on = OUTPUTS[next_state(state, aim_inputs, TIMING)].laser_on
    if was_on and not is_on:
        assert state == AimState.HOLDING
        assert aim_inputs.seconds_since_press >= TIMING.laser_timeout_s
