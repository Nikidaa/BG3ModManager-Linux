import argparse
from pathlib import Path

from PySide6.QtWidgets import QApplication

from .window import Window


def main():
    parser = argparse.ArgumentParser(description="Baldur’s Gate 3 Mod Manager")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--profile", type=Path, help="path to modsettings.lsx")
    source.add_argument(
        "--demo", action="store_true", help="skip setup and open a temporary sample profile"
    )
    source.add_argument("--setup", action="store_true", help="open the profile setup wizard")
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    window = Window(args.profile, args.demo, args.setup)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
