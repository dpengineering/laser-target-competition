"""Laser target competition exhibit.

    uv run main.py               on the Pi, with the real boards, full screen
    uv run main.py --sim         on a laptop, with simulated boards. The arrow keys are the aim buttons.
    uv run main.py --windowed    in a window instead of full screen

Everything runs on the Qt thread. A QTimer calls Exhibit.tick() every Timing.tick_ms.
"""

import argparse
import sys

from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QKeyEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from config import Config
from exhibit import Exhibit

# The colors of the old Kivy screens: black, white pixel text, and the green and red LED images.
BLACK = QColor("#000000")
WHITE = QColor("#ffffff")
GREEN = QColor("#93ffb6")
RED = QColor("#ff5510")
GRAY = QColor("#444444")

STYLE = """
QWidget { background: #000000; color: #ffffff; font-family: "Tiny5"; font-size: 40px; }
QPushButton#exit { background: #444444; color: #00ffff; border: 2px solid #888888; padding: 8px 40px; }
QPushButton#exit:pressed { background: #222222; }
QSlider::groove:horizontal { height: 16px; background: #000000; border: 4px solid #ffffff; }
QSlider::sub-page:horizontal { background: #93ffb6; border: 4px solid #ffffff; }
QSlider::handle:horizontal { width: 36px; margin: -16px 0; background: #ffffff; }
"""


class ToggleSwitch(QAbstractButton):
    """A blocky on/off switch: a red OFF box, or a green ON box with the knob on the right."""

    def __init__(self) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:
        return QSize(200, 72)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        border = 4
        track = QRectF(self.rect()).adjusted(border / 2, border / 2, -border / 2, -border / 2)
        painter.setPen(QPen(WHITE, border))
        painter.setBrush(GREEN if self.isChecked() else RED)
        painter.drawRect(track)

        knob_width = track.height()
        knob_x = track.right() - knob_width if self.isChecked() else track.left()
        painter.setBrush(WHITE)
        painter.drawRect(QRectF(knob_x, track.top(), knob_width, track.height()))

        text_area = track.adjusted(0, 0, -knob_width, 0) if self.isChecked() else track.adjusted(knob_width, 0, 0, 0)
        painter.setPen(BLACK)
        painter.setFont(self.font())
        painter.drawText(text_area, Qt.AlignmentFlag.AlignCenter, "ON" if self.isChecked() else "OFF")


class ControlScreen(QWidget):
    def __init__(self, exhibit: Exhibit) -> None:
        super().__init__()
        self.exhibit = exhibit
        atmosphere = exhibit.atmosphere

        self.fan_toggle = ToggleSwitch()
        self.fan_toggle.setChecked(atmosphere.fan_on)
        self.fan_toggle.toggled.connect(lambda on: exhibit.set_atmosphere(fan_on=on))

        self.fan_speed = QSlider(Qt.Orientation.Horizontal)
        self.fan_speed.setRange(0, 100)
        self.fan_speed.setValue(atmosphere.fan_speed)
        self.fan_speed.setMinimumWidth(420)
        self.fan_speed_label = QLabel()
        self.fan_speed_label.setMinimumWidth(130)
        self.fan_speed.valueChanged.connect(self.change_fan_speed)
        self.show_fan_speed(atmosphere.fan_speed)

        self.fog_toggle = ToggleSwitch()
        self.fog_toggle.setChecked(atmosphere.fog_on)
        self.fog_toggle.toggled.connect(lambda on: exhibit.set_atmosphere(fog_on=on))

        exit_button = QPushButton("EXIT")
        exit_button.setObjectName("exit")
        exit_button.clicked.connect(QApplication.quit)

        grid = QGridLayout()
        grid.setHorizontalSpacing(48)
        grid.setVerticalSpacing(56)
        grid.addWidget(QLabel("FAN"), 0, 0)
        grid.addWidget(self.fan_toggle, 0, 1, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(QLabel("FAN SPEED"), 1, 0)
        speed_row = QHBoxLayout()
        speed_row.setSpacing(24)
        speed_row.addWidget(self.fan_speed)
        speed_row.addWidget(self.fan_speed_label)
        grid.addLayout(speed_row, 1, 1)
        grid.addWidget(QLabel("FOG"), 2, 0)
        grid.addWidget(self.fog_toggle, 2, 1, Qt.AlignmentFlag.AlignLeft)

        centered = QHBoxLayout()
        centered.addStretch()
        centered.addLayout(grid)
        centered.addStretch()

        bottom = QHBoxLayout()
        bottom.addWidget(exit_button)
        bottom.addStretch()

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addStretch()
        page.addLayout(centered)
        page.addStretch()
        page.addLayout(bottom)

    def change_fan_speed(self, percent: int) -> None:
        self.show_fan_speed(percent)
        self.exhibit.set_atmosphere(fan_speed=percent)

    def show_fan_speed(self, percent: int) -> None:
        self.fan_speed_label.setText(f"{percent}%")


class ArrowKeyButtons(QObject):
    """With --sim, the left and right arrow keys hold the simulated aim buttons down."""

    def __init__(self, computer, config: Config) -> None:
        super().__init__()
        wiring = config.wiring
        self.computer = computer
        self.connectors = {Qt.Key.Key_Left: wiring.left_button, Qt.Key.Key_Right: wiring.right_button}
        self.active_high = wiring.buttons_active_high
        for connector in self.connectors.values():
            computer.controls.set_digital_in(connector, not self.active_high)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(event, QKeyEvent) and event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            connector = self.connectors.get(Qt.Key(event.key()))
            if connector is not None and not event.isAutoRepeat():
                pressed = event.type() == QEvent.Type.KeyPress
                self.computer.controls.set_digital_in(connector, pressed == self.active_high)
                return True
        return False


def make_boards(sim: bool):
    if sim:
        from dpeaDPi.simulation import (
            SimState,
            SimulatedDPiComputer,
            SimulatedDPiPowerDrive,
            SimulatedDPiStepper,
            WallClock,
        )

        state = SimState(clock=WallClock())
        return (SimulatedDPiComputer(state=state), SimulatedDPiStepper(state=state),
                SimulatedDPiPowerDrive(state=state))

    from dpeaDPi.DPiComputer import DPiComputer
    from dpeaDPi.DPiPowerDrive import DPiPowerDrive
    from dpeaDPi.DPiStepper import DPiStepper

    return DPiComputer(), DPiStepper(), DPiPowerDrive()


def main() -> None:
    parser = argparse.ArgumentParser(description="Laser target competition exhibit")
    parser.add_argument("--sim", action="store_true", help="use simulated boards, with the arrow keys as the aim buttons")
    parser.add_argument("--windowed", action="store_true", help="show a window instead of full screen")
    args = parser.parse_args()

    config = Config()
    app = QApplication(sys.argv)
    QFontDatabase.addApplicationFont(str(config.font_file))
    app.setFont(QFont("Tiny5"))
    app.setStyleSheet(STYLE)

    computer, stepper, power_drive = make_boards(args.sim)
    exhibit = Exhibit(computer, stepper, power_drive, config)
    if args.sim:
        arrow_keys = ArrowKeyButtons(computer, config)
        app.installEventFilter(arrow_keys)
    exhibit.start()
    app.aboutToQuit.connect(exhibit.shutdown)

    screen = ControlScreen(exhibit)
    screen.setWindowTitle("Laser Target Competition")
    if args.windowed or args.sim:
        screen.resize(1280, 800)
        screen.show()
    else:
        screen.showFullScreen()

    timer = QTimer()
    timer.timeout.connect(exhibit.tick)
    timer.start(config.timing.tick_ms)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
