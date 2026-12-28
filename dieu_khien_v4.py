import math
import os
import sys

from PyQt5.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt5.QtGui import (
    QColor, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
)
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)


def send_command(device: str, value: str) -> None:
    """Gửi lệnh tới phần cứng (đang mô phỏng). Thay bằng Serial/MQTT/GPIO."""
    print(f"{device}: {value}")


class Picture(QWidget):
    """Hình thiết bị tự vẽ, có chuyển động."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.on = False
        self.speed = 2      # mức gió 1-3
        self.level = 20.0   # % nước trong bể
        self.tick = 0.0
        self.setMinimumSize(150, 140)

    def step(self):
        if self.on:
            self.tick += self.speed
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        getattr(self, "draw_" + self.kind)(p)

    def draw_light(self, p):
        if self.on:
            r = 68 + 4 * math.sin(self.tick / 8)
            glow = QRadialGradient(0, -10, r)
            glow.setColorAt(0, QColor(255, 214, 80, 230))
            glow.setColorAt(1, QColor(255, 214, 80, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(0, -10), r, r)
        p.setPen(QPen(QColor("#dbe7f3"), 2))
        p.setBrush(QColor("#ffd650" if self.on else "#43526a"))
        p.drawEllipse(QPointF(0, -12), 32, 32)
        p.setBrush(QColor("#8b9bb0"))
        p.drawRoundedRect(QRectF(-15, 20, 30, 28), 5, 5)

    def draw_fan(self, p):
        p.setPen(QPen(QColor("#6f829c"), 4))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0, 0), 60, 60)
        p.rotate((self.tick * 7) % 360)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#4fd1c5" if self.on else "#53647d"))
        for _ in range(3):
            p.drawEllipse(QRectF(-16, -54, 32, 48))
            p.rotate(120)
        p.setBrush(QColor("#eef5fb"))
        p.drawEllipse(QPointF(0, 0), 11, 11)

    def draw_ac(self, p):
        p.setPen(QPen(QColor("#8b9bb0"), 2))
        p.setBrush(QColor("#eef5fb"))
        p.drawRoundedRect(QRectF(-68, -52, 136, 48), 12, 12)
        p.drawLine(QPointF(-54, -17), QPointF(54, -17))
        p.setBrush(QColor("#38d996" if self.on else "#8b9bb0"))
        p.drawEllipse(QPointF(52, -36), 4, 4)
        if not self.on:
            return
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#6cc4ff"), 3, Qt.SolidLine, Qt.RoundCap))
        for x in (-36, 0, 36):
            path = QPainterPath()
            for i in range(0, 52, 4):
                px = x + 6 * math.sin((i - self.tick * 2) / 9)
                if i == 0:
                    path.moveTo(px, 4)
                else:
                    path.lineTo(px, 4 + i)
            p.drawPath(path)

    def draw_pump(self, p):
        tank = QRectF(-42, -60, 84, 120)
        clip = QPainterPath()
        clip.addRoundedRect(tank, 14, 14)
        p.save()
        p.setClipPath(clip)
        top = 60 - 1.2 * self.level
        wave = QPainterPath(QPointF(-42, 60))
        for x in range(-42, 43, 4):
            dy = 3 * math.sin((x + self.tick * 3) / 10) if self.on else 0
            wave.lineTo(x, top + dy)
        wave.lineTo(42, 60)
        p.fillPath(wave, QColor("#2f9be8"))
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#dbe7f3"), 3))
        p.drawPath(clip)
        p.drawText(tank, Qt.AlignCenter, f"{int(self.level)}%")


class DeviceCard(QFrame):
    def __init__(self, name, kind, on_change):
        super().__init__()
        self.name = name
        self.on_change = on_change
        self.remaining = 0
        self.setObjectName("card")
        self.picture = Picture(kind)
        folder = os.path.dirname(os.path.abspath(sys.argv[0]))
        file = {"light": "den", "fan": "quat", "ac": "maylanh", "pump": "maybom"}[kind]
        self.background = QPixmap()
        for ext in ("png", "jpg", "jpeg"):
            if self.background.load(os.path.join(folder, "hinh", f"{file}.{ext}")):
                break

        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 14, 18, 14)
        title = QLabel(name)
        title.setObjectName("name")
        self.button = QPushButton()
        self.button.setCheckable(True)
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.clicked.connect(self.set_power)
        head = QHBoxLayout()
        head.addWidget(title)
        head.addStretch()
        head.addWidget(self.button)
        self.box.addLayout(head)
        self.box.addWidget(self.picture, 1)
        self.accent = {"light": "#ffc83d", "fan": "#2ee6c5",
                       "ac": "#4db8ff", "pump": "#8b7bff"}[kind]
        self.glow = QGraphicsDropShadowEffect(self)
        self.glow.setOffset(0, 8)
        self.setGraphicsEffect(self.glow)
        self.set_power(False, send=False)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.background.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 22, 22)
        p.setClipPath(clip)
        image = self.background.scaled(
            self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        p.setOpacity(0.28)
        p.drawPixmap((self.width() - image.width()) // 2,
                     (self.height() - image.height()) // 2, image)

    def set_power(self, on, send=True):
        if send:
            try:
                send_command(self.name, "ON" if on else "OFF")
            except Exception as error:
                QMessageBox.warning(self, "Không gửi được lệnh", str(error))
                on = self.picture.on
        self.picture.on = on
        self.button.setChecked(on)
        self.button.setText("ON" if on else "OFF")
        self.picture.update()
        self.paint_theme(on)
        self.on_change()

    def paint_theme(self, on):
        glow = QColor(self.accent if on else "#000000")
        glow.setAlpha(150 if on else 90)
        self.glow.setColor(glow)
        self.glow.setBlurRadius(46 if on else 24)
        border = self.accent if on else "#2a3458"
        top = "#26335c" if on else "#1a2342"
        self.setStyleSheet(f"""
            QFrame#card {{ border: 2px solid {border}; border-radius: 24px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {top}, stop:1 #141b33); }}
            QPushButton:checked {{ background: {self.accent}; color: #0d1328;
                border-color: {self.accent}; }}
            QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: #313d66; }}
            QSlider::sub-page:horizontal {{ border-radius: 3px; background: {self.accent}; }}
            QSlider::handle:horizontal {{ width: 18px; margin: -6px 0; border-radius: 9px; background: white; }}
        """)

    def add_row(self, text, widget):
        row = QHBoxLayout()
        label = QLabel(text)
        label.setMinimumWidth(90)
        row.addWidget(label)
        row.addWidget(widget, 1)
        self.box.addLayout(row)
        return label

    def add_fan_speed(self):
        combo = QComboBox()
        combo.addItems(["Gió nhẹ", "Gió vừa", "Gió mạnh"])
        combo.setCurrentIndex(1)

        def change(i):
            self.picture.speed = i + 1
            send_command(self.name, combo.currentText())

        combo.currentIndexChanged.connect(change)
        self.add_row("Mức gió", combo)

    def add_ac_controls(self):
        mode = QComboBox()
        mode.addItems(["Làm lạnh", "Hút ẩm", "Chỉ quạt", "Tự động", "Ngủ"])
        mode.currentTextChanged.connect(lambda t: send_command(self.name, t))
        self.add_row("Chế độ", mode)

        temp = QSlider(Qt.Horizontal)
        temp.setRange(16, 30)
        temp.setValue(25)
        label = self.add_row("Nhiệt độ 25°C", temp)
        temp.valueChanged.connect(lambda v: label.setText(f"Nhiệt độ {v}°C"))
        temp.valueChanged.connect(lambda v: send_command(self.name, f"{v}°C"))
        self.add_fan_speed()

        self.minutes = QSpinBox()
        self.minutes.setRange(1, 720)
        self.minutes.setValue(30)
        self.minutes.setSuffix(" phút")
        self.add_row("Hẹn giờ", self.minutes)
        self.timer_button = QPushButton("Đặt hẹn giờ")
        self.timer_button.clicked.connect(self.toggle_timer)
        self.box.addWidget(self.timer_button)

    def toggle_timer(self):
        self.remaining = 0 if self.remaining else self.minutes.value() * 60
        self.show_timer()

    def show_timer(self):
        if not self.remaining:
            self.timer_button.setText("Đặt hẹn giờ")
            return
        m, s = divmod(self.remaining, 60)
        action = "Tắt" if self.picture.on else "Bật"
        self.timer_button.setText(f"{action} sau {m:02d}:{s:02d} (bấm để hủy)")

    def every_second(self):
        if self.remaining:
            self.remaining -= 1
            if not self.remaining:
                self.set_power(not self.picture.on)
            self.show_timer()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nhà thông minh")
        self.cards = []
        self.setAttribute(Qt.WA_StyledBackground)
        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 34)
        root.setSpacing(12)
        header = QLabel("Nhà thông minh")
        header.setObjectName("header")
        self.summary = QLabel()
        root.addWidget(header)
        root.addWidget(self.summary)
        grid = QGridLayout()
        grid.setSpacing(24)
        root.addLayout(grid)

        specs = [("Đèn", "light"), ("Quạt", "fan"),
                 ("Máy lạnh", "ac"), ("Máy bơm", "pump")]
        for i, (name, kind) in enumerate(specs):
            card = DeviceCard(name, kind, self.update_summary)
            self.cards.append(card)
            grid.addWidget(card, 0, i)
        _, fan, self.ac, self.pump = self.cards
        fan.add_fan_speed()
        fan.box.addStretch()
        self.ac.add_ac_controls()
        drain = QPushButton("Xả bể")
        drain.clicked.connect(self.drain)
        self.pump.box.addWidget(drain)
        self.cards[0].box.addStretch()
        self.pump.box.addStretch()
        self.update_summary()

        for interval, slot in ((40, self.animate), (1000, self.ac.every_second)):
            timer = QTimer(self)
            timer.timeout.connect(slot)
            timer.start(interval)

    def animate(self):
        tank = self.pump.picture
        if tank.on:
            tank.level = min(100, tank.level + 0.3)
            if tank.level >= 100:
                self.pump.set_power(False)
                self.notice = QMessageBox(
                    QMessageBox.Information, "Máy bơm",
                    "Bể đã đầy nước. Máy bơm đã được tắt.", QMessageBox.Ok, self)
                self.notice.show()
        for card in self.cards:
            card.picture.step()

    def drain(self):
        self.pump.picture.level = 0
        self.pump.picture.update()

    def update_summary(self):
        if hasattr(self, "summary"):
            count = sum(c.picture.on for c in self.cards)
            self.summary.setText(f"{count} thiết bị đang bật")


STYLE = """
QWidget { color: #f1f5ff; font-family: 'Segoe UI'; font-size: 14px; }
MainWindow { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
    stop:0 #0b1024, stop:0.55 #171b45, stop:1 #2a1748); }
QMessageBox { background: #1a2342; }
QLabel { background: transparent; }
QLabel#header { font-size: 34px; font-weight: 800; }
QLabel#name { font-size: 20px; font-weight: 700; }
QPushButton, QComboBox, QSpinBox { background: #273158; border: 1px solid #414f86;
    border-radius: 12px; padding: 8px 14px; font-weight: 600; }
QPushButton:hover, QPushButton:focus { border-color: white; }
QComboBox QAbstractItemView { background: #273158; }
"""


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.resize(1200, 600)
    window.show()
    sys.exit(app.exec_())