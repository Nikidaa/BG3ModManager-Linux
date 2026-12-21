from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog

from bg3mm import setup
from bg3mm.__main__ import parse_args
from bg3mm.window import Window


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert Path(setup.preferences().fileName()).is_relative_to(tmp_path)
    monkeypatch.setattr(setup, "discover", lambda: pytest.fail("Demo should use sample profiles"))


def launch(qtbot, *flags):
    args = parse_args(flags)
    w = Window(demo=args.demo, skip_setup=args.skip_setup)
    qtbot.addWidget(w)
    w.show()
    return w


@pytest.mark.parametrize("flags", [("--demo-fast",), ("--demo", "--skip-setup")])
def test_fast_shortcuts(qtbot, flags):
    w = launch(qtbot, *flags)
    assert w.stack.currentIndex() == 1
    assert len(w.profile.active) == 5
    assert len(w.profile.inactive) == 4
    assert not w.profile.notes()
    assert w.profile.path.is_relative_to(w.demo.root)
    assert setup.startup_profile() is None


@pytest.mark.parametrize(
    "flags",
    [
        ("--skip-setup",),
        ("--demo", "--profile", "modsettings.lsx"),
        ("--setup", "--demo-fast"),
        ("--demo", "--setup"),
    ],
)
def test_invalid_command_combinations(flags):
    with pytest.raises(SystemExit) as exc:
        parse_args(flags)
    assert exc.value.code == 2


def test_demo_wizard_save_reload_and_cleanup(qtbot, settings, monkeypatch):
    assert setup.save_startup_profile(settings)
    w = launch(qtbot, "--demo")
    wizard = w.setup
    assert wizard.isVisible()
    assert wizard.steps.currentIndex() == 0
    assert not wizard.sample.isVisible()
    assert wizard.choices.count() == 2
    wizard.select(1)
    wizard.next.click()
    qtbot.waitUntil(lambda: wizard.candidate is not None)
    assert "Alternate" in wizard.summary.text()
    wizard.finish.click()
    assert w.profile.path.parent.name == "Alternate"
    assert setup.startup_profile() == settings
    before = w.profile.original
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.inactive.action.click()
    order = w.profile.active.copy()
    assert w.save.isEnabled()
    w.save.click()
    assert w.profile.path.read_bytes() != before
    assert next(w.profile.path.parent.glob("*.bak")).read_bytes() == before
    w.reload()
    qtbot.waitUntil(lambda: w.loader is None)
    assert order == w.profile.active
    assert not w.profile.dirty
    root = w.demo.root
    w.close()
    assert not root.exists()
    assert launch(qtbot, "--demo").setup.isVisible()


@pytest.mark.parametrize("fast", [False, True])
def test_browsing_external_profile_always_edits_a_copy(qtbot, settings, monkeypatch, fast):
    before = settings.read_bytes()
    w = launch(qtbot, "--demo-fast" if fast else "--demo")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(settings), ""))
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.browse()
    qtbot.waitUntil(lambda: w.loader is None)
    if not fast:
        assert w.setup.directory.toPlainText() == str(settings.parents[2] / "Mods")
        w.setup.finish.click()
    assert w.profile.path.is_relative_to(w.demo.root)
    assert w.profile.original == before
    w.inactive.action.click()
    w.save.click()
    w.reload()
    qtbot.waitUntil(lambda: w.loader is None)
    assert len(w.profile.active) == 2
    assert w.profile.mods[w.profile.active[1]].package == "bard.PAK"
    assert settings.read_bytes() == before
    assert list(settings.parent.iterdir()) == [settings]
    assert setup.startup_profile() is None
