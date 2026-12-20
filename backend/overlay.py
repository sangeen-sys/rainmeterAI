import argparse
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLineEdit

DATA_DIR = Path(__file__).resolve().parent / "data"
QUESTION_FILE = DATA_DIR / "question.txt"


def notify_rainmeter(rainmeter_exe: str | None, config_name: str | None):
    if rainmeter_exe and config_name:
        subprocess.Popen(
            [rainmeter_exe, "!CommandMeasure", "MeasureToggle", "Refresh()", config_name]
        )


class Overlay(QLineEdit):
    def __init__(self, rainmeter_exe: str | None = None, config_name: str | None = None):
        super().__init__()
        self.rainmeter_exe = rainmeter_exe
        self.config_name = config_name

        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint
        )

        self.setPlaceholderText("Ask a question...")
        self.resize(320, 32)

        self.returnPressed.connect(self.finish)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def finish(self):
        text = self.text().strip()
        if text:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            QUESTION_FILE.write_text(text, encoding="utf-8")
            notify_rainmeter(self.rainmeter_exe, self.config_name)
        print(text)
        self.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rainmeter", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    app = QApplication(sys.argv)

    overlay = Overlay(rainmeter_exe=args.rainmeter, config_name=args.config)
    overlay.show()
    overlay.activateWindow()
    overlay.setFocus()

    sys.exit(app.exec())

