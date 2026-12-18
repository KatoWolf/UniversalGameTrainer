from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from ui import TrainerWindow

def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Universal Game Trainer")
    app.setOrganizationName("KatoWolf")
    app.setStyle("Fusion")
    window = TrainerWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
