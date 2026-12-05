import pytest
from pydantic import ValidationError

from config import Aim, Wiring


def test_buttons_cannot_share_an_input():
    with pytest.raises(ValidationError, match="buttons"):
        Wiring(left_button=2, right_button=2)


def test_power_drive_drivers_cannot_be_shared():
    with pytest.raises(ValidationError, match="driver"):
        Wiring(laser_driver=0, fog_driver=0)


def test_connector_numbers_must_exist():
    with pytest.raises(ValidationError):
        Wiring(laser_driver=4)


def test_start_must_be_inside_the_limits():
    with pytest.raises(ValidationError):
        Aim(left_limit=10, right_limit=400)
