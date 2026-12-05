from PySide6.QtWidgets import QApplication

from main import ControlScreen
from tests.rig import Rig

app = QApplication.instance() or QApplication([])


def test_the_controls_drive_the_fan_and_fog():
    rig = Rig()
    screen = ControlScreen(rig.exhibit)
    screen.fan_speed.setValue(40)
    screen.fan_toggle.click()
    assert rig.fan_pwm() == round(40 * 255 / 100)
    assert screen.fan_speed_label.text() == "40%"
    screen.fog_toggle.click()
    assert rig.fog_on()
    screen.fan_toggle.click()
    assert rig.fan_pwm() == 0
