"""The aim state machine: two buttons turn the laser, and the laser turns off after a while with no press.

This is a Moore machine. OUTPUTS gives the laser and motor output of each state, and next_state()
picks the next state from the current state and the inputs. Neither one touches the hardware, so
the tests can check every rule with no boards.
"""

from enum import Enum, auto

from pydantic import BaseModel, ConfigDict, NonNegativeFloat

from config import Timing


class AimState(Enum):
    # The laser is off and the motor is stopped.
    IDLE = auto()
    MOVING_LEFT = auto()
    MOVING_RIGHT = auto()
    # The button changed while the motor moved. The motor stops before it moves again, because a
    # motor that turns around while it moves fast overshoots, and can pass a limit.
    BRAKING = auto()
    # No button is pressed and the motor is stopped. The laser stays on until the timeout.
    HOLDING = auto()


class Motion(Enum):
    STOP = auto()
    # Move toward Aim.left_limit or Aim.right_limit. The motor stops at the limit.
    LEFT = auto()
    RIGHT = auto()


class AimInputs(BaseModel):
    model_config = ConfigDict(frozen=True)

    left_pressed: bool
    right_pressed: bool
    motor_stopped: bool
    # Seconds since an aim button was last pressed.
    seconds_since_press: NonNegativeFloat

    @property
    def direction(self) -> Motion:
        """Both buttons at once count as no button, so the laser never fights itself."""
        if self.left_pressed and not self.right_pressed:
            return Motion.LEFT
        if self.right_pressed and not self.left_pressed:
            return Motion.RIGHT
        return Motion.STOP


class AimOutputs(BaseModel):
    model_config = ConfigDict(frozen=True)

    laser_on: bool
    motion: Motion


OUTPUTS: dict[AimState, AimOutputs] = {
    AimState.IDLE: AimOutputs(laser_on=False, motion=Motion.STOP),
    AimState.MOVING_LEFT: AimOutputs(laser_on=True, motion=Motion.LEFT),
    AimState.MOVING_RIGHT: AimOutputs(laser_on=True, motion=Motion.RIGHT),
    AimState.BRAKING: AimOutputs(laser_on=True, motion=Motion.STOP),
    AimState.HOLDING: AimOutputs(laser_on=True, motion=Motion.STOP),
}

MOVING_STATE = {Motion.LEFT: AimState.MOVING_LEFT, Motion.RIGHT: AimState.MOVING_RIGHT}


def next_state(state: AimState, inputs: AimInputs, timing: Timing) -> AimState:
    match state:
        case AimState.IDLE | AimState.HOLDING:
            if inputs.direction in MOVING_STATE:
                return MOVING_STATE[inputs.direction]
            if state == AimState.HOLDING and inputs.seconds_since_press >= timing.laser_timeout_s:
                return AimState.IDLE
            return state

        case AimState.MOVING_LEFT | AimState.MOVING_RIGHT:
            if OUTPUTS[state].motion == inputs.direction:
                return state
            return AimState.BRAKING

        case AimState.BRAKING:
            if not inputs.motor_stopped:
                return state
            return MOVING_STATE.get(inputs.direction, AimState.HOLDING)
