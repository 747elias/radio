# Radio

Ein schneller Webradio-Player für Linux und den Browser. Die Terminal-Version verwendet `mpv`; die Web-Version läuft direkt mit HTML, CSS und JavaScript ohne Build-Schritt.

## Funktionen

- Terminal-Player mit `curses`-Oberfläche
- Responsive Browser-Version
- YouTube-Livestream-Unterstützung
- Stationsuche, Lautstärkeregelung und Direktwahl
- Eigene Sender hinzufügen und Reihenfolge ändern
- ICY-Songtitel für kompatible Streams
- Gespeicherte Senderlisten für TUI und Browser
- Automatische Updates der Terminal-Version

## Schnellstart

### Terminal-Version

```bash
curl -fsSLO https://raw.githubusercontent.com/747elias/radio/main/setup.sh
bash setup.sh
```

Das Setup zeigt `1) Install`, `2) Uninstall` und `q) Quit`. Führe es nicht mit `sudo` aus.

Nach der Installation findest du **Radio** im App-Menü oder startest es direkt:

```bash
~/.local/bin/radio-tui
```

### Browser-Version

```bash
python3 -m http.server 8000
```

Dann [http://localhost:8000](http://localhost:8000) öffnen. Alternativ kann `index.html` direkt geöffnet oder über GitHub Pages veröffentlicht werden.

## Voraussetzungen

Für die Terminal-Version werden `mpv`, `yt-dlp`, `curl`, `Python 3` und Bash benötigt. Das Setup erkennt fehlende Pakete und unterstützt:

- Arch Linux / pacman
- Debian / Ubuntu / apt
- Fedora / dnf
- openSUSE / zypper
- Alpine / apk
- Void / xbps

Auf anderen Distributionen installiere die Abhängigkeiten manuell. System-Pakete werden über `sudo` installiert; der Player selbst darf nicht mit Root-Rechten gestartet werden.

Die Browser-Version benötigt einen modernen Browser. YouTube-Videos werden über die YouTube IFrame API eingebettet.

## Standard-Sender

Terminal und Browser enthalten diese Sender:

- Claude Live
- FM1
- SRF 3
- SRF Virus
- Radio Top
- Radio Zürich See

Die Browser-Version enthält zusätzlich **Energy Dance**.

## Terminal-Steuerung

| Taste | Aktion |
| --- | --- |
| `↑` / `↓` oder `j` / `k` | Sender auswählen |
| `Enter` | Sender abspielen |
| `Leertaste` oder `p` | Pause / fortsetzen |
| `n` oder `Tab` | Zum nächsten Sender |
| `s` | Wiedergabe stoppen |
| `/` oder `f` | Suche öffnen |
| `a` | Sender hinzufügen |
| `o` | Senderreihenfolge ändern |
| `+` / `=` oder `→` | Lautstärke erhöhen |
| `-` / `_` oder `←` | Lautstärke verringern |
| `m` | Stummschaltung |
| `1`–`9` | Sender direkt auswählen |
| `q` | Beenden |

## Browser-Steuerung

- Einen Sender anklicken, um ihn abzuspielen
- `Leertaste`: Abspielen oder pausieren
- `n`: Nächster Sender
- `s`: Wiedergabe stoppen
- `m`: Stummschaltung
- `1`–`9`: Sender direkt auswählen
- `Edit`: Senderreihenfolge ändern oder eigene Sender löschen

## Eigene Sender

Eigene Sender werden lokal gespeichert:

- Terminal: `~/.config/radio-tui/stations.json`
- Browser: `localStorage` (`radio.custom`, `radio.order`, `radio.volume`)

Beim Laden bestehender TUI-Senderlisten wird Claude Live an den Anfang ergänzt, falls er noch nicht vorhanden ist. Gespeicherte eigene Sender bleiben erhalten und ihre Reihenfolge wird nicht verändert.

## Updates und Deinstallation

Beim Start prüft `~/.local/bin/radio-tui` bis zu 10 Sekunden lang die `main`-Version in diesem Repository. Nur gültiger Python-Code wird ersetzt. Bei Verbindungsproblemen bleibt die installierte Version erhalten.

Zum Deinstallieren erneut:

```bash
bash setup.sh
```

Wähle `2`. Danach kannst du optional auch `~/.config/radio-tui` und damit die gespeicherte Senderliste löschen. Für die Deinstallation bleiben `mpv`, `curl` und Python installiert.

## Projektdateien

- `radio-tui.py` – Terminal-Player
- `setup.sh` – Installer, Launcher und Deinstaller
- `index.html` – eigenständige Browser-Version
- `test_radio_tui.py` – Tests für ICY-Metadaten und gespeicherte Senderlisten

## Entwicklung

Die Tests erfordern keine zusätzlichen Python-Pakete:

```bash
python3 -m unittest test_radio_tui.py
```
