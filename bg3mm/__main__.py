import argparse
from pathlib import Path

from PySide6.QtWidgets import QApplication

from .window import Window


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Baldur’s Gate 3 Mod Manager", allow_abbrev=False)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--profile", type=Path, help="path to modsettings.lsx")
    source.add_argument(
        "--demo", action="store_true", help="run setup with temporary demo profiles"
    )
    source.add_argument("--demo-fast", action="store_true", help="alias for --demo --skip-setup")
    source.add_argument("--setup", action="store_true", help="open the profile setup wizard")
    parser.add_argument(
        "--skip-setup", action="store_true", help="with --demo, go straight to the editor"
    )
    args = parser.parse_args(argv)
    if args.demo_fast:
        args.demo = args.skip_setup = True
    if args.skip_setup and not args.demo:
        parser.error("--skip-setup requires --demo")
    return args


def main():
    args = parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    window = Window(path=args.profile, demo=args.demo, setup=args.setup, skip_setup=args.skip_setup)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
