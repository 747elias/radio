# Radio TUI

A small web radio player for the Linux terminal, powered by mpv.
The station list shows each stream's current song title when its server provides ICY metadata.

## Install

```bash
curl -fsSLO https://raw.githubusercontent.com/747elias/radio/HEAD/setup.sh
bash setup.sh
```

Choose `1` to install or `2` to uninstall. Do not run it with sudo.

Then open **Radio** from your app menu or run `~/.local/bin/radio-tui`.

## Supported systems

Missing dependencies (mpv, yt-dlp, curl, Python 3) are installed with pacman, apt, dnf, zypper, apk or xbps. Bash is required. On other systems, install the dependencies yourself first. Immutable systems such as NixOS are not supported.

## Updates

At each start, the launcher checks this repository's `main` branch for an updated `radio-tui.py`. It validates the download before replacing the installed copy, and uses the installed version if the check fails or there is no connection. Your stations are kept.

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

Claude Live, FM1, SRF3, SRF Virus, Radio Top, Radio Zürich See

Your list is stored in `~/.config/radio-tui/stations.json`.
Song titles are refreshed in the background without playing the other stations.

## Files

- `setup.sh`: installs and uninstalls the player
- `radio-tui.py`: the player itself
- `index.html`: standalone web version for the browser (not installed by `setup.sh`)

## Web version

Open `index.html` in a browser, or publish it with GitHub Pages. Stations you add are stored in that browser.
