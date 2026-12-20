"""Offline tests. All executables and home directories are temporary fixtures."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1]


def script(path, body="exit 0"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
    path.chmod(0o700)
    return path


class LauncherTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="compat test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("springro-launch", "springro-wine", "springro.conf.example"):
            shutil.copy(SOURCE / name, self.root)
        self.launcher = self.root / "springro-launch"
        self.data = self.root / "actual data"
        self.data.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(self.data)
        self.bin = self.root / "bin"
        script(self.bin / "kdialog", "exit 1")
        script(self.bin / "umu-run")
        self.env = dict(HOME=str(self.root), PATH=f"{self.bin}:{Path(sys.executable).parent}:/usr/bin:/bin",
                        XDG_DATA_HOME=str(alias), GDK_BACKEND="original")
        self.proton = self.data / "Steam/compatibilitytools.d/UMU-Proton-test"
        self.make_runtime(self.proton)
        self.app = script(self.root / "SpringRO_Linux_Launcher1.AppImage")
        self.configure(APPIMAGE_MODE="extract", WAYLAND_WORKAROUND="disabled")

    def make_runtime(self, directory):
        script(directory / "proton")
        script(directory / "files/bin/wine")

    def configure(self, **changes):
        lines = (self.root / "springro.conf.example").read_text().splitlines()
        for i, line in enumerate(lines):
            key = line.partition("=")[0]
            if key in changes:
                lines[i] = key + "=" + changes[key]
        (self.root / "springro.conf").write_text("\n".join(lines) + "\n")

    def invoke(self, *args, success=True):
        out = subprocess.run([self.launcher, *args], env=self.env, cwd=self.root,
                             text=True, capture_output=True, timeout=10)
        self.assertEqual(out.returncode == 0, success, out)
        return out.stdout + out.stderr

    def test_end_to_end(self):
        script(self.app, '''
test "$1" = --appimage-extract-and-run
test "$XDG_DATA_HOME" = "$HOME/actual data"
export GDK_BACKEND=changed GTK_PATH=app
exec "$WINE" "Game File.exe" "private argument" '$(false)'
''')
        (self.root / "Game File.exe").touch()
        script(self.bin / "umu-run", '''
test "$GDK_BACKEND" = original && test -z "${GTK_PATH+x}" || exit 2
test "$XDG_DATA_HOME" = "$HOME/alias"
test "$1" = "$HOME/Game File.exe"
test "$2" = "private argument"
test "$3" = '$(false)'
test "$WINEPREFIX" = "$HOME/actual data/com.springro.launcher/wineprefix"
test "$PROTONPATH" = "$HOME/actual data/Steam/compatibilitytools.d/UMU-Proton-test"
echo "private output" >&2
touch "$HOME/passed"
''')
        self.invoke()
        self.assertTrue((self.root / "passed").exists())
        for name in ("startup.log", "proton.log"):
            self.assertNotIn("private", (self.root / "logs" / name).read_text())

    def test_diagnose_does_not_launch(self):
        script(self.app, "touch launched")
        self.assertIn(str(self.data), self.invoke("--diagnose"))
        self.assertFalse((self.root / "launched").exists())
        self.assertFalse((self.root / "logs").exists())

    def test_ambiguous_image_and_pin(self):
        script(self.root / "SpringRO_Linux_Launcher2.AppImage")
        self.invoke("--diagnose", success=False)
        self.configure(APPIMAGE=self.app.name, WAYLAND_WORKAROUND="disabled")
        self.invoke("--diagnose")

    def test_symlink_rejected(self):
        self.app.unlink()
        self.app.symlink_to(self.bin / "umu-run")
        self.invoke("--diagnose", success=False)

    def test_no_parent_traversal(self):
        self.configure(APPIMAGE="../other.AppImage")
        self.assertIn("local AppImage", self.invoke("--diagnose", success=False))

    def test_config_is_data(self):
        with (self.root / "springro.conf").open("a") as config:
            config.write("LOGGING=$(touch unsafe)\n")
        self.invoke("--diagnose", success=False)
        self.assertFalse((self.root / "unsafe").exists())

    def test_runtime_choice(self):
        self.make_runtime(self.proton.parent / "GE-Proton-test")
        self.assertIn("Candidates", self.invoke("--diagnose", success=False))
        self.configure(PROTON_VERSION=str(self.proton), WAYLAND_WORKAROUND="disabled")
        self.invoke("--diagnose")

    def test_fallback_declined(self):
        self.configure(PROTON_VERSION="missing", WAYLAND_WORKAROUND="disabled")
        script(self.app, "touch launched")
        self.invoke(success=False)
        self.assertFalse((self.root / "launched").exists())

    def test_mount_retry_only_on_mount_failure(self):
        self.configure(WAYLAND_WORKAROUND="disabled")
        with patch.dict(os.environ, self.env, clear=True):
            mod = runpy.run_path(str(self.launcher))
            mod["config"]()
            launch = mod["launch"]
            with patch.dict(launch.__globals__, fuse_ready=lambda: True, original_mask=0o077):
                for message, code in [("Cannot mount AppImage", 0), ("ordinary error", 7)]:
                    script(self.app, f'''
if [ "$#" = 0 ]; then echo "{message}" >&2; exit 7; fi
test "$1" = --appimage-extract-and-run
''')
                    self.assertEqual(launch(), code)

    def test_desktop_replaces_link_safely(self):
        target = self.root / "SpringRO.desktop"
        target.symlink_to(self.app)
        before = self.app.read_bytes()
        self.invoke("--install")
        self.assertEqual(before, self.app.read_bytes())
        self.assertIn(str(self.launcher), target.read_text())
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", target], check=True)

    def test_log_rotation(self):
        self.invoke()
        log = self.root / "logs/startup.log"
        log.write_bytes(b"x" * 262144)
        self.invoke()
        self.assertTrue(log.with_suffix(".log.1").exists())

    def test_logging_disabled(self):
        self.configure(LOGGING="disabled", WAYLAND_WORKAROUND="disabled")
        self.invoke()
        self.assertFalse((self.root / "logs").exists())
