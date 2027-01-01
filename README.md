# Radio TUI

A small web radio player for the Linux terminal, powered by mpv.

## Install

```bash
curl -fsSLO https://raw.githubusercontent.com/747elias/radio/HEAD/setup.sh
bash setup.sh
```

Choose `1` to install or `2` to uninstall. Do not run it with sudo.

Then open **Radio** from your app menu or run `~/.local/bin/radio-tui`.

## Supported systems

Missing dependencies (mpv, curl, Python 3) are installed with pacman, apt, dnf, zypper, apk or xbps. Bash is required. On other systems, install the dependencies yourself first. Immutable systems such as NixOS are not supported.

## Updates

Every start downloads the latest `radio-tui.py` from this repository. Without a connection, the installed version is used. Your stations are kept.

## Controls

| Key | Action |
| --- | --- |
| ↑/↓ or j/k | Select station |
| Enter | Play |
| Space or p | Pause |
| n or Tab | Next station |
| s | Stop |
| / or f | Search |
| a | Add station |
| o | Reorder stations |
| +/- or ←/→ | Volume |
| m | Mute |
| 1-9 | Play station by number |
| q | Quit |

## Default stations

FM1, SRF3, SRF Virus, Radio Top, Radio Zürich See

Your list is stored in `~/.config/radio-tui/stations.json`.

## Files

- `setup.sh`: installs and uninstalls the player
- `radio-tui.py`: the player itself
- `index.html`: standalone web version for the browser (not installed by `setup.sh`)

## Web version

Open `index.html` in a browser, or publish it with GitHub Pages. Stations you add are stored in that browser.
