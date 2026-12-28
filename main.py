import sys

from PyQt5.QtCore import Qt, QPoint, QTimer
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import (
    QAbstractButton, QApplication, QComboBox, QDial, QGroupBox, QLabel,
    QMainWindow, QMessageBox, QSpinBox,
)

from dieu_khien_v4 import Picture
from giaodien import Ui_MainWindow


class Hinh(Picture):
    """Hình của v4, tự thu nhỏ cho vừa ô."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        tile = min(1.0, self.width() / 150, self.height() / 140)
        p.scale(tile, tile)
        getattr(self, "draw_" + self.kind)(p)


class CuaSo(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.XabeButton.setStyleSheet("font-size: 14pt;")
        # Lấy 4 ô từ trái sang phải: đèn, quạt, máy lạnh, máy bơm
        boxes = sorted(
            self.centralwidget.findChildren(QGroupBox, options=Qt.FindDirectChildrenOnly),
            key=lambda b: b.x())
        if len(boxes) != 4:
            raise RuntimeError(f"Cần 4 Group Box, đang có {len(boxes)}")

        self.hinh, self.nguon = [], []
        for box, loai in zip(boxes, ["light", "fan", "ac", "pump"]):
            self.tao_o(box, loai)

        self.cai_may_lanh(boxes[2])
        for nut in boxes[3].findChildren(QAbstractButton):
            if "Xả" in nut.text():
                nut.clicked.connect(self.xa_be)

        self.dong_ho = QTimer(self)
        self.dong_ho.timeout.connect(self.chuyen_dong)
        self.dong_ho.start(40)

    def xep_theo_y(self, box, kieu):
        return sorted(box.findChildren(kieu),
                      key=lambda x: x.mapTo(box, QPoint(0, 0)).y())

    def tao_o(self, box, loai):
        combos = self.xep_theo_y(box, QComboBox)
        nguon = combos[0]  # combo trên cùng là TẮT/BẬT
        nguon.clear()
        nguon.addItems(["TẮT", "BẬT"])

        # Đặt hình vào khoảng trống phía trên các nút điều khiển
        duoi = [w.mapTo(box, QPoint(0, 0)).y()
                for kieu in (QComboBox, QLabel, QDial, QAbstractButton)
                for w in box.findChildren(kieu) if w is not nguon]
        day = min([y for y in duoi if y > 60], default=260)
        hinh = Hinh(loai)
        hinh.setParent(box)
        hinh.setMinimumSize(0, 0)
        hinh.setGeometry(5, 40, box.width() - 10, min(220, day - 45))

        def doi(i):
            hinh.on = i == 1
            hinh.update()
            mau = "#38d996" if hinh.on else "#414f86"
            box.setStyleSheet(f"QGroupBox {{ border: 2px solid {mau}; }}")

        nguon.currentIndexChanged.connect(doi)
        doi(0)
        self.hinh.append(hinh)
        self.nguon.append(nguon)

        if loai == "fan" and len(combos) > 1:
            self.cai_muc_gio(combos[-1], hinh)
        if loai == "ac" and len(combos) > 2:
            combos[1].clear()
            combos[1].addItems(["Làm lạnh", "Hút ẩm", "Chỉ quạt", "Tự động", "Ngủ"])
            self.cai_muc_gio(combos[2], hinh)

    def cai_muc_gio(self, combo, hinh):
        combo.clear()
        combo.addItems(["Nhẹ", "Vừa", "Mạnh"])
        combo.currentIndexChanged.connect(lambda i: setattr(hinh, "speed", i + 1))
        combo.setCurrentIndex(1)

    def cai_may_lanh(self, box):
        dial = box.findChildren(QDial)[0]
        dial.setRange(16, 30)
        nhan = next((x for x in box.findChildren(QLabel)
                     if x.text().startswith("Nhiệt")), None)

        def doi_nhiet(t):
            if nhan:
                nhan.setText(f"{t}°C")
                mau = "#4db8ff" if t <= 20 else "#2ee6c5" if t <= 25 else "#ffa24d"
                nhan.setStyleSheet(f"color: {mau};")

        dial.valueChanged.connect(doi_nhiet)
        dial.setValue(25)
        doi_nhiet(dial.value())

        self.phut = box.findChildren(QSpinBox)[0]
        self.phut.setRange(1, 720)
        self.phut.setValue(30)
        self.con_lai = 0
        self.hen = QTimer(self)
        self.hen.timeout.connect(self.moi_giay)

        for nut in box.findChildren(QAbstractButton):
            chu = nut.text().replace("&", "")
            if "Giảm" in chu:
                nut.clicked.connect(lambda _: dial.setValue(dial.value() - 1))
            elif "Tăng" in chu:
                nut.clicked.connect(lambda _: dial.setValue(dial.value() + 1))
            elif "hẹn" in chu:
                self.nut_hen = nut
                nut.clicked.connect(self.bam_hen)

    def bam_hen(self):
        if self.hen.isActive():
            self.hen.stop()
            self.nut_hen.setText("Đặt hẹn giờ")
        else:
            self.con_lai = self.phut.value() * 60
            self.hen.start(1000)
            self.hien_gio()

    def hien_gio(self):
        m, s = divmod(self.con_lai, 60)
        self.nut_hen.setText(f"Hủy ({m:02d}:{s:02d})")

    def moi_giay(self):
        self.con_lai -= 1
        if self.con_lai > 0:
            self.hien_gio()
            return
        self.bam_hen()  # dừng đồng hồ
        may_lanh = self.nguon[2]
        may_lanh.setCurrentIndex(1 - may_lanh.currentIndex())

    def chuyen_dong(self):
        bom = self.hinh[3]
        if bom.on:
            bom.level = min(100, bom.level + 0.3)
            if bom.level >= 100:
                self.nguon[3].setCurrentIndex(0)
                self.bao = QMessageBox(QMessageBox.Information, "Máy bơm",
                                       "Bể đã đầy. Đã tắt bơm.", QMessageBox.Ok, self)
                self.bao.show()
        for hinh in self.hinh:
            hinh.step()

    def xa_be(self):
        self.hinh[3].level = 0
        self.hinh[3].update()


STYLE = """
QWidget { color: #f1f5ff; }
#centralwidget { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
    stop:0 #0b1024, stop:1 #2a1748); }
QMainWindow, QMessageBox { background: #141b33; }
QLabel { background: transparent; }
QGroupBox { background: #1b2545; border: 2px solid #414f86; border-radius: 16px; }
QGroupBox::title { subcontrol-origin: padding; left: 8px; top: 4px; }
QPushButton, QComboBox, QSpinBox { background: #273158;
    border: 1px solid #5566a8; border-radius: 8px; padding: 2px 4px; }
QComboBox QAbstractItemView { background: #273158; }
"""

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = CuaSo()
    w.show()
    sys.exit(app.exec_())