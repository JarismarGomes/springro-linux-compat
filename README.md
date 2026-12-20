# springro-linux-compat

An **unofficial community tool** for launching SpringRO on Linux through its
original AppImage and running the Windows client with UMU and Proton. It was
developed on Bazzite and has no affiliation with or endorsement from SpringRO.

This repository contains only compatibility scripts, documentation and tests.
Obtain the launcher and game separately from SpringRO. Use an account and
software you are authorized to use. The scripts run with your user permissions.

## Requirements

- A Linux desktop compatible with the SpringRO AppImage and its graphics stack.
  The original working setup used x86-64 Bazzite, AMD Mesa and UMU-Proton 10.0-4.
- Python 3.9+ with the standard library, GNU env with -S support and a POSIX shell.
- A working `umu-run` on PATH and an installed Proton build containing executable
  `proton` and `files/bin/wine` files. Install these through your distribution or
  preferred compatibility tool manager before launching.
- For the default graphics workaround, a trusted host Wayland client exporting
  `wl_fixes_interface` and a mounted /proc for automatic library discovery.
- FUSE and fusermount or fusermount3 are optional when extraction is supported.
  KDE's kdialog is optional for error messages and fallback confirmation.

## Installation

1. Clone this repository using its GitHub **Code** URL or unpack its source
   archive into a private, user-writable directory. Keep it separate from any
   existing installation. Enter the directory in a terminal.
2. Place one trusted, executable `SpringRO_Linux_Launcher*.AppImage` in the
   repository root. Verify its origin before use. If needed, grant execute
   permission to that specific file in your file manager.
3. Prepare the scripts and local configuration on first installation.

   ```sh
   chmod +x springro-launch springro-wine
   cp -n springro.conf.example springro.conf
   ./springro-launch --diagnose
   ```

4. If diagnostics list multiple Proton candidates, edit `springro.conf` and
   set `PROTON_VERSION` to the desired directory. For an existing prefix,
   select the same build that created it. Run diagnostics again, then launch.

   ```sh
   ./springro-launch
   ```

5. Optionally run `./springro-launch --install` to generate or replace
   `SpringRO.desktop` in this directory. Mark it trusted if your desktop asks.
   Repeat after moving the directory. No system menu entry is installed.

The first run may download game data and initialize a Wine prefix. Ensure
sufficient free space for both. The default data location is
`~/.local/share/com.springro.launcher/`, with the prefix under `wineprefix/`.
An absolute XDG_DATA_HOME overrides that base. Two copies of this tool using
the same data location **share game files and the prefix**. Close the other
launcher first and back up important data before switching Proton builds.

## Configuration

The example is used when `springro.conf` is absent. Keep every key exactly
once. Use literal values without quotes, shell variables or inline comments.

| Key | Behavior |
| --- | --- |
| APPIMAGE | Blank requires exactly one matching file. Set a local filename to choose a version. Symlinks are rejected. |
| APPIMAGE_MODE | `auto` checks FUSE and retries recognized mount errors with extraction. `extract` always extracts. `fuse` runs the AppImage directly. |
| WAYLAND_WORKAROUND | `enabled` preloads the host Wayland client for the launcher. Use `disabled` if your build already works. |
| WAYLAND_LIBRARY | Blank uses the system loader. Otherwise supply a trusted absolute library path without whitespace or colons. |
| PROTON_VERSION | Absolute directory or a tool directory name. Blank discovers a single UMU-Proton or GE-Proton candidate. |
| LOGGING | `enabled` writes local logs. Set `disabled` to turn off wrapper logging. |

Discovery checks Steam's `compatibilitytools.d` in the XDG data directory,
the default local data directory and `~/.steam/root`. Other layouts require an
absolute path. If a configured runtime disappears, kdialog can offer an
alternative for that session. Otherwise select a build explicitly.

## Why the workarounds exist

### EGL initialization failure

**Observed on the original setup.** The bundled libraries reproduced
`EGL_BAD_PARAMETER`. Loading Mesa's EGL implementation reported an unresolved
`wl_fixes_interface` symbol. Preloading the host Wayland client restored the
EGL test and the user confirmed the launcher opened.

**Fix.** Resolve the host library before AppImage startup and set LD_PRELOAD
for the launcher. The wrapper restores selected original environment values
before UMU starts. Other EGL failures can have different causes.

### Incorrect free space

**Observed.** The launcher reported zero available bytes despite sufficient
space on the home filesystem. An earlier investigation recorded a
`statvfs("/")` call. Root reported zero free bytes. On that system /home
resolved to /var/home. Using the resolved data path allowed patching to finish.

**Hypothesis.** A lexical mount-point comparison may select the root mount
when given a symlinked path. A root query could also occur during ordinary
mount enumeration. References to Rust sysinfo do not establish which code
selected the value. The launcher's internal decision remains unconfirmed.

**Fix.** Resolve the XDG data directory before launch. No filesystem statistics
are intercepted. This cannot remedy genuine storage exhaustion.

### Wine executable missing

**Observed.** After patching, SpringRO.exe existed. The log showed an attempt
to invoke `wine`, which was absent from PATH. The desktop user confirmed that
the game ran through UMU-Proton.

**Fix.** Set WINE to the local wrapper. Restore selected pre-AppImage variables,
preserve arguments, select the dedicated Wine prefix and invoke umu-run.

## Troubleshooting and limitations

Run `./springro-launch --diagnose` from a terminal. It stops at the first
blocking check. Missing game files are expected before patching. If the XDG
directory is absent, create it or start normally to let the wrapper create it.

- **Mount errors:** try `APPIMAGE_MODE=extract`. Extraction requires temporary
  storage and permission to run programs there. Auto mode recognizes only
  specific English mount errors.
- **Graphics errors:** check the reported host symbol and driver installation.
  Try disabling the workaround for newer launcher releases.
- **Disk errors:** compare the diagnostic data path with `df -h` for that
  directory. Check quotas and temporary storage separately.
- **UMU errors:** check `umu-run --version`, confirm the Proton directory and
  launch from a terminal. A valid directory alone cannot prove game compatibility.
- **Updates:** move obsolete AppImages outside the directory or pin one filename.
  Recheck the available settings after upgrading the scripts.

Logs under `logs/` rotate at approximately 256 KiB with one previous copy per
log. The wrapper omits game arguments and raw subprocess output from its logs.
Local paths can identify you. Redact paths, account details and tokens from
all diagnostics before sharing. The game and UMU have separate logging policies.

Use trusted executables, libraries and configuration only. The wrapper performs
no signature verification or isolation. Avoid running it as root. Desktop
environments may provide a different PATH from your terminal. The original
deployment was tested on Bazzite. The portable version has offline fixture
tests. Other distributions, game updates and native FUSE need live validation.

## Testing

```sh
python3 -B -W error -m unittest discover -s tests -v
```

Tests use temporary directories and simulated executables. No game download,
account, network, Proton installation or graphical session is required.
Desktop validation also runs if desktop-file-validate is installed.

## Uninstallation

Close SpringRO and remove the generated desktop file. Move any AppImage or
local settings you want to keep elsewhere, then remove this checkout.
Game data, Wine prefixes and system dependencies remain in place. Only remove
the dedicated data directory separately after backing it up and checking
whether another installation uses it.

## Credits and license

Community troubleshooting, implementation and documentation were assisted by
OpenAI ChatGPT and Codex. User testing informed the original fixes.

The [MIT license](LICENSE) applies to this project's own files. SpringRO,
its assets and external runtime components remain under their respective terms.
