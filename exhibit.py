"""The exhibit: reads the buttons, runs the aim state machine, and drives the boards.

tick() runs every Timing.tick_ms on the Qt thread and never blocks. The laser and the motor change
only when the aim state changes. The fan and fog change only when their settings change.
"""

import math
from collections.abc import Callable
from time import monotonic

from dpeaDPi.protocols import ComputerDriver, PowerDriveDriver, StepperDriver
from pydantic import BaseModel, ConfigDict

from aim import OUTPUTS, AimInputs, AimOutputs, AimState, Motion, next_state
from config import Config, Percent


class Atmosphere(BaseModel):
    """The fan and fog settings from the screen. The fan and fog outputs follow from these alone."""

    model_config = ConfigDict(frozen=True)

    fan_on: bool = False
    fan_speed: Percent = 100
    fog_on: bool = False

    @property
    def fan_pwm(self) -> int:
        return round(self.fan_speed * 255 / 100) if self.fan_on else 0


class Exhibit:
    def __init__(self, computer: ComputerDriver, stepper: StepperDriver, power_drive: PowerDriveDriver,
                 config: Config, clock: Callable[[], float] = monotonic):
        self.computer = computer
        self.stepper = stepper
        self.power_drive = power_drive
        self.config = config
        # Tests pass a simulated clock here.
        self.clock = clock
        self.state = AimState.IDLE
        self.last_press_at = 0.0
        self.atmosphere = Atmosphere(fan_speed=config.fan.default_speed)

    def start(self) -> None:
        wiring, aim = self.config.wiring, self.config.aim
        self.stepper.setBoardNumber(wiring.stepper_board)
        self.power_drive.setBoardNumber(wiring.power_drive_board)
        self.computer.initialize()
        self.stepper.initialize()
        self.power_drive.initialize()

        self.stepper.setMicrostepping(aim.microstepping)
        self.stepper.setSpeedInStepsPerSecond(wiring.aim_stepper, aim.speed)
        self.stepper.setAccelerationInStepsPerSecondPerSecond(wiring.aim_stepper, aim.acceleration)
        # The limits are measured from where the laser points now.
        self.stepper.setCurrentPositionInSteps(wiring.aim_stepper, 0)
        self.stepper.enableMotors(True)
        self.power_drive.setPWMFrequency(self.config.fan.pwm_frequency)

        self.apply_atmosphere()
        self.enter(AimState.IDLE)

    def shutdown(self) -> None:
        wiring = self.config.wiring
        self.power_drive.switchDriverOnOrOff(wiring.laser_driver, False)
        self.power_drive.switchDriverOnOrOff(wiring.fog_driver, False)
        self.power_drive.setDriverPWM(wiring.fan_driver, 0)
        self.stepper.decelerateToAStop(wiring.aim_stepper)
        self.stepper.enableMotors(False)

    # ------------------------------------------------------------ called by the screen

    def set_atmosphere(self, **changes: bool | int) -> None:
        self.atmosphere = Atmosphere.model_validate(self.atmosphere.model_dump() | changes)
        self.apply_atmosphere()

    def apply_atmosphere(self) -> None:
        wiring = self.config.wiring
        self.power_drive.setDriverPWM(wiring.fan_driver, self.atmosphere.fan_pwm)
        self.power_drive.switchDriverOnOrOff(wiring.fog_driver, self.atmosphere.fog_on)

    # ------------------------------------------------------------ main loop

    def read_inputs(self, now: float) -> AimInputs:
        wiring = self.config.wiring
        left_pressed = self.computer.readDigitalIn(wiring.left_button) == wiring.buttons_active_high
        right_pressed = self.computer.readDigitalIn(wiring.right_button) == wiring.buttons_active_high
        if left_pressed or right_pressed:
            self.last_press_at = now
        return AimInputs(
            left_pressed=left_pressed,
            right_pressed=right_pressed,
            motor_stopped=self.stepper.getMotionComplete(wiring.aim_stepper),
            seconds_since_press=now - self.last_press_at,
        )

    def tick(self) -> None:
        now = self.clock()
        state = next_state(self.state, self.read_inputs(now), self.config.timing)
        if state != self.state:
            self.enter(state)

    def enter(self, state: AimState) -> None:
        print(state.name)
        self.state = state
        self.apply(OUTPUTS[state])

    def stop_position(self) -> int:
        """Where the motor can ramp down to a stop, but never past a limit.

        decelerateToAStop() is not used here. It rounds its stopping distance, so a stop next to a
        limit can end a step past it. A move to a target inside the limits never passes that target.
        """
        wiring, aim = self.config.wiring, self.config.aim
        position = self.stepper.getCurrentPositionInSteps(wiring.aim_stepper)
        velocity = self.stepper.getCurrentVelocityInStepsPerSecond(wiring.aim_stepper)
        # One extra step, so the target is never closer than the motor needs to slow down.
        stopping_distance = math.ceil(velocity ** 2 / (2 * aim.acceleration)) + 1 if velocity else 0
        target = position + math.copysign(stopping_distance, velocity)
        return int(min(max(target, aim.left_limit), aim.right_limit))

    def apply(self, outputs: AimOutputs) -> None:
        wiring, aim = self.config.wiring, self.config.aim
        self.power_drive.switchDriverOnOrOff(wiring.laser_driver, outputs.laser_on)
        match outputs.motion:
            case Motion.STOP:
                self.stepper.moveToAbsolutePositionInSteps(wiring.aim_stepper, self.stop_position(), False)
            case Motion.LEFT:
                self.stepper.moveToAbsolutePositionInSteps(wiring.aim_stepper, aim.left_limit, False)
            case Motion.RIGHT:
                self.stepper.moveToAbsolutePositionInSteps(wiring.aim_stepper, aim.right_limit, False)
