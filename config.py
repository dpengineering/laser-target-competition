"""Every number for the exhibit. Change a value here, not in the other files.

Each group is a frozen pydantic model, so a bad value fails when the program starts, not while
someone aims the laser.
"""

from pathlib import Path
from typing import Annotated

from dpeaDPi.DPiComputer import DPiComputer
from dpeaDPi.specs.computer import ComputerInputConnector
from dpeaDPi.specs.power_drive import PowerDriveDriverNumber
from dpeaDPi.specs.stepper import StepperMicrostepping, StepperNumber, StepperRate
from dpeaDPi.types import BoardNumber, PWMFrequency
from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, PositiveInt, model_validator

PROJECT_DIR = Path(__file__).resolve().parent

Percent = Annotated[int, Field(ge=0, le=100)]


class Wiring(BaseModel):
    """Which board connector each part of the exhibit plugs into. If a cable moves, change its number here."""

    model_config = ConfigDict(frozen=True)

    stepper_board: BoardNumber = 0
    power_drive_board: BoardNumber = 0
    # The DPiStepper driver for the motor that turns the laser.
    aim_stepper: StepperNumber = 0
    # The DPiComputer IN connectors for the two aim buttons.
    left_button: ComputerInputConnector = DPiComputer.IN_CONNECTOR__IN_0
    right_button: ComputerInputConnector = DPiComputer.IN_CONNECTOR__IN_1
    # True if a pressed button reads HIGH. Set to False for buttons wired to pull the input LOW.
    buttons_active_high: bool = True
    # The DPiPowerDrive drivers. The old code switched drivers 0 and 2 on together for the fog,
    # so driver 2 is probably the fan. Check this on the exhibit.
    laser_driver: PowerDriveDriverNumber = 1
    fog_driver: PowerDriveDriverNumber = 0
    fan_driver: PowerDriveDriverNumber = 2

    @model_validator(mode="after")
    def no_connector_is_used_twice(self) -> "Wiring":
        if self.left_button == self.right_button:
            raise ValueError("the left and right buttons use the same input")
        drivers = (self.laser_driver, self.fog_driver, self.fan_driver)
        if len(set(drivers)) != len(drivers):
            raise ValueError("the laser, fog, and fan must each have their own power drive driver")
        return self


class Aim(BaseModel):
    """Positions in steps and speeds in steps per second, at this microstepping.

    Position 0 is where the laser points when the program starts. Not yet tried on the hardware.
    """

    model_config = ConfigDict(frozen=True)

    microstepping: StepperMicrostepping = 8
    speed: StepperRate = 400
    acceleration: StepperRate = 1600
    # The laser never turns past these. At 8x microstepping, 1600 steps is one turn of the motor shaft.
    left_limit: int = -400
    right_limit: int = 400

    @model_validator(mode="after")
    def start_is_inside_the_limits(self) -> "Aim":
        if not self.left_limit < 0 < self.right_limit:
            raise ValueError("left_limit must be below 0 and right_limit above 0")
        return self


class Fan(BaseModel):
    model_config = ConfigDict(frozen=True)

    pwm_frequency: PWMFrequency = 1000
    default_speed: Percent = 100


class Timing(BaseModel):
    model_config = ConfigDict(frozen=True)

    tick_ms: PositiveInt = 10
    # The laser turns off when no aim button is pressed for this long.
    laser_timeout_s: PositiveFloat = 10


class Config(BaseModel):
    model_config = ConfigDict(frozen=True)

    font_file: Path = PROJECT_DIR / "assets" / "fonts" / "Tiny5-Regular.ttf"
    wiring: Wiring = Wiring()
    aim: Aim = Aim()
    fan: Fan = Fan()
    timing: Timing = Timing()
