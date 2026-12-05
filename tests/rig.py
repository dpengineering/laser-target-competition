"""A simulated exhibit: the real Exhibit on dpeaDPi's simulated boards and a simulated clock."""

from dpeaDPi.simulation import SimState, SimulatedDPiComputer, SimulatedDPiPowerDrive, SimulatedDPiStepper

from config import Config
from exhibit import Exhibit


class Rig:
    def __init__(self, config: Config | None = None):
        self.config = config = config or Config()
        self.sim = SimState()
        self.computer = SimulatedDPiComputer(state=self.sim)
        self.stepper = SimulatedDPiStepper(state=self.sim)
        self.power_drive = SimulatedDPiPowerDrive(state=self.sim)
        self.exhibit = Exhibit(self.computer, self.stepper, self.power_drive, config, clock=self.sim.clock.now)
        self.hold(left=False, right=False)
        self.exhibit.start()

    @property
    def now(self) -> float:
        return self.sim.clock.now()

    def hold(self, left: bool, right: bool) -> None:
        wiring = self.config.wiring
        self.computer.controls.set_digital_in(wiring.left_button, left == wiring.buttons_active_high)
        self.computer.controls.set_digital_in(wiring.right_button, right == wiring.buttons_active_high)

    def run(self, seconds: float, tick_s: float = 0.01) -> None:
        end = self.now + seconds
        while self.now < end:
            self.sim.clock.advance(tick_s)
            self.exhibit.tick()

    def position(self) -> int:
        return self.stepper.getCurrentPositionInSteps(self.config.wiring.aim_stepper)

    def laser_on(self) -> bool:
        return self.power_drive.driver_states[self.config.wiring.laser_driver]

    def fog_on(self) -> bool:
        return self.power_drive.driver_states[self.config.wiring.fog_driver]

    def fan_pwm(self) -> int:
        return self.power_drive.pwm_values[self.config.wiring.fan_driver]
