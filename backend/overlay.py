import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLineEdit


class Overlay(QLineEdit):
    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint
        )

        self.setPlaceholderText("Ask a question...")
        self.resize(320, 32)

        self.returnPressed.connect(self.finish)

    def finish(self):
        print(self.text())
        self.close()


app = QApplication(sys.argv)

overlay = Overlay()
overlay.show()

app.exec()

