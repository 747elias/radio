#!/usr/bin/env python3
import curses
import http.client
import json
import os
import queue
import re
import signal
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request

CONFIG_DIR = os.path.expanduser("~/.config/radio-tui")
STATIONS_FILE = os.path.join(CONFIG_DIR, "stations.json")
IPC_SOCK = f"/tmp/radio-tui-mpv-{os.getuid()}.sock"
METADATA_TIMEOUT = 5
METADATA_REFRESH = 60

DEFAULT_STATIONS = [
    {
        "name": "Claude Live",
        "url": "https://www.youtube.com/watch?v=tRsQsTMvPNg",
    },
    {
        "name": "FM1",
        "url": "https://stream.streambase.ch/radiofm1/mp3-192/direct/",
    },
    {
        "name": "SRF3",
        "url": "https://stream.srg-ssr.ch/srgssr/srf3/mp3/128",
    },
    {
        "name": "SRF Virus",
        "url": "https://stream.srg-ssr.ch/srgssr/srfvirus/mp3/128",
    },
    {
        "name": "Radio Top",
        "url": "https://radiotop.ice.infomaniak.ch/radiotop96.aac",
    },
    {
        "name": "Radio Zürich See",
        "url": "https://mp3.radio.ch/radiozuerisee256k",
    },
]


def load_stations():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if os.path.exists(STATIONS_FILE):
        try:
            with open(STATIONS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and all(
                isinstance(s, dict) and "name" in s and "url" in s for s in data
            ):
                live_station = DEFAULT_STATIONS[0]
                added = (
                    [dict(live_station)]
                    if not any(saved.get("url") == live_station["url"] for saved in data)
                    else []
                )
                if added:
                    data = added + data
                    save_stations(data)
                return data
        except Exception:
            pass
    stations = [dict(s) for s in DEFAULT_STATIONS]
    save_stations(stations)
    return stations


def save_stations(stations):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp_file = STATIONS_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(stations, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, STATIONS_FILE)


def fetch_stream_title(url):
    try:
        request = urllib.request.Request(
            url,
            headers={"Icy-MetaData": "1", "User-Agent": "radio-tui"},
        )
        with urllib.request.urlopen(request, timeout=METADATA_TIMEOUT) as response:
            interval = int(response.headers.get("icy-metaint", "0"))
            if interval <= 0 or interval > 262_144:
                return None

            for _ in range(3):
                remaining = interval
                while remaining:
                    chunk = response.read(min(remaining, 8192))
                    if not chunk:
                        return None
                    remaining -= len(chunk)

                length = response.read(1)
                if len(length) != 1:
                    return None
                metadata_length = length[0] * 16
                metadata = bytearray()
                while len(metadata) < metadata_length:
                    chunk = response.read(metadata_length - len(metadata))
                    if not chunk:
                        return None
                    metadata.extend(chunk)
                metadata = metadata.rstrip(b"\0")
                try:
                    text = metadata.decode("utf-8")
                except UnicodeDecodeError:
                    text = metadata.decode("latin-1")
                match = re.search(r"(?:^|;)StreamTitle='((?:\\.|[^'])*)'", text)
                if match:
                    title = match.group(1).replace("\\'", "'").strip()
                    if title:
                        return title
    except (http.client.HTTPException, OSError, ValueError, urllib.error.URLError):
        return None
    return None


class MetadataFetcher:
    def __init__(self, stations):
        self.results = queue.Queue()
        self._lock = threading.Lock()
        self._stations = tuple(station["url"] for station in stations)
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set_stations(self, stations):
        with self._lock:
            self._stations = tuple(station["url"] for station in stations)
        self._wake.set()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _run(self):
        while not self._stop.is_set():
            with self._lock:
                stations = self._stations
            for url in stations:
                if self._stop.is_set():
                    return
                title = fetch_stream_title(url)
                if title:
                    self.results.put((url, title))
            self._wake.wait(METADATA_REFRESH)
            self._wake.clear()


class RadioPlayer:
    def __init__(self):
        self.proc = None
        self.current_index = None
        self.current_url = None
        self.paused = False
        self.muted = False
        self.volume = 80
        self.status_msg = "Ready"
        self.now_playing = ""
        self.station_titles = {}

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
        if os.path.exists(IPC_SOCK):
            try:
                os.remove(IPC_SOCK)
            except OSError:
                pass
        self.current_index = None
        self.current_url = None
        self.paused = False
        self.now_playing = ""
        self.status_msg = "Stopped"

    def play(self, stations, station_idx):
        self.stop()
        station = stations[station_idx]
        cmd = [
            "mpv",
            "--no-video",
            "--really-quiet",
            f"--volume={self.volume}",
            f"--mute={'yes' if self.muted else 'no'}",
            f"--input-ipc-server={IPC_SOCK}",
            "--ytdl=yes",
            station["url"],
        ]
        try:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.current_index = station_idx
            self.current_url = station["url"]
            self.paused = False
            self.now_playing = ""
            self.status_msg = f"Playing: {station['name']}"
        except FileNotFoundError:
            self.status_msg = "Error: 'mpv' is not installed"

    def _ipc(self, command):
        if not os.path.exists(IPC_SOCK):
            return None
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.15)
                sock.connect(IPC_SOCK)
                payload = json.dumps({"command": command}) + "\n"
                sock.sendall(payload.encode("utf-8"))
                data = sock.recv(4096).decode("utf-8", errors="ignore")
                for line in data.splitlines():
                    try:
                        return json.loads(line)
                    except json.JSONDecodeError:
                        continue
        except Exception:
            return None
        return None

    def toggle_pause(self, stations):
        if self.proc is None or self.current_index is None:
            return
        self.paused = not self.paused
        self._ipc(["set_property", "pause", self.paused])
        name = stations[self.current_index]["name"]
        self.status_msg = f"Paused: {name}" if self.paused else f"Playing: {name}"

    def toggle_mute(self):
        self.muted = not self.muted
        if self.proc is not None:
            self._ipc(["set_property", "mute", self.muted])

    def change_volume(self, delta):
        self.volume = max(0, min(100, self.volume + delta))
        if self.proc is not None:
            self._ipc(["set_property", "volume", self.volume])

    def refresh_metadata(self):
        if self.proc is None:
            return
        if self.proc.poll() is not None:
            self.status_msg = "Stream ended or connection lost"
            self.proc = None
            self.current_index = None
            self.current_url = None
            self.now_playing = ""
            return
        res = self._ipc(["get_property", "media-title"])
        if res and res.get("error") == "success":
            title = res.get("data") or ""
            if isinstance(title, str) and not title.startswith("http"):
                self.now_playing = title.strip()
                if self.now_playing and self.current_url:
                    self.station_titles[self.current_url] = self.now_playing


def draw_ui(
    stdscr,
    stations,
    player,
    selected,
    mode,
    search_query,
    filtered_indices,
    add_step,
    add_name,
    add_url,
    notice_msg,
):
    stdscr.erase()
    height, width = stdscr.getmaxyx()

    def safe_add(y, x, text, attr=0):
        if 0 <= y < height and x < width:
            max_len = max(0, width - x - 1)
            if max_len > 0:
                try:
                    stdscr.addnstr(y, x, text, max_len, attr)
                except curses.error:
                    pass

    title_attr = curses.A_BOLD
    active_attr = curses.A_BOLD
    selected_attr = curses.A_REVERSE | curses.A_BOLD
    reorder_attr = curses.A_REVERSE | curses.A_BOLD
    dim_attr = curses.A_DIM
    if curses.has_colors():
        title_attr |= curses.color_pair(1)
        active_attr |= curses.color_pair(2)
        reorder_attr = curses.color_pair(3) | curses.A_REVERSE | curses.A_BOLD

    safe_add(1, 2, "RADIO", title_attr)
    vol_str = f"Volume: {'MUTED' if player.muted else f'{player.volume}%'}"
    safe_add(1, max(12, width - len(vol_str) - 3), vol_str, dim_attr)
    safe_add(2, 2, "─" * max(10, width - 4), dim_attr)

    # Status line
    status_icon = "■"
    if player.current_index is not None:
        status_icon = "❚❚" if player.paused else "▶"
    safe_add(
        3,
        2,
        f"{status_icon} {player.status_msg}",
        active_attr if player.current_index is not None else 0,
    )
    if notice_msg:
        safe_add(4, 4, notice_msg, curses.A_BOLD)

    # Search bar / mode banner
    list_start_y = 6
    if mode == "search" or search_query:
        cursor_hint = "_" if mode == "search" else ""
        safe_add(5, 2, f"Search: {search_query}{cursor_hint}", curses.A_BOLD)
        list_start_y = 7
    elif mode == "reorder":
        safe_add(
            5,
            2,
            "Reorder mode: ↑/↓ move, Enter/Esc save",
            curses.A_BOLD,
        )
        list_start_y = 7

    # Reserve space at the bottom (input or two-line help)
    bottom_reserve = 5 if mode == "add" else 4
    max_list_y = height - bottom_reserve

    # Station list
    if not filtered_indices:
        safe_add(list_start_y, 4, "No station found.", dim_attr)
    else:
        visible_rows = max(1, max_list_y - list_start_y)
        scroll_offset = 0
        if selected >= visible_rows:
            scroll_offset = selected - visible_rows + 1

        for view_row, st_idx in enumerate(
            filtered_indices[scroll_offset : scroll_offset + visible_rows]
        ):
            row_idx = scroll_offset + view_row
            y = list_start_y + view_row
            if y >= max_list_y:
                break
            station = stations[st_idx]
            is_playing = player.current_index == st_idx
            is_selected = row_idx == selected
            title = player.station_titles.get(station["url"], "")
            if is_playing and player.now_playing:
                title = player.now_playing
            if mode == "reorder" and is_selected:
                marker = "↕ "
            elif is_playing:
                marker = "▶ "
            else:
                marker = "  "
            line = f" {marker}{st_idx + 1}. {station['name']}"
            line_width = max(10, width - 4)
            if title:
                title_width = min(len(title), max(8, line_width // 2))
                shown_title = title[:title_width]
                if len(title) > title_width and title_width > 1:
                    shown_title = title[: title_width - 1] + "…"
                prefix_width = line_width - title_width
                line = line[:prefix_width].ljust(prefix_width) + shown_title
            else:
                line = line[:line_width]
            if is_selected:
                attr = reorder_attr if mode == "reorder" else selected_attr
            elif is_playing:
                attr = active_attr
            else:
                attr = 0
            safe_add(y, 2, line, attr)

    # Bottom area: new station input OR key help
    sep_y = height - bottom_reserve
    safe_add(sep_y, 2, "─" * max(10, width - 4), dim_attr)

    if mode == "add":
        if add_step == 1:
            safe_add(sep_y + 1, 2, "Add new station (step 1/2)", curses.A_BOLD)
            safe_add(sep_y + 2, 2, f"Name: {add_name}_", curses.A_BOLD)
        else:
            safe_add(sep_y + 1, 2, f"New station '{add_name}' (step 2/2)", curses.A_BOLD)
            safe_add(sep_y + 2, 2, f"Stream-URL: {add_url}_", curses.A_BOLD)
        safe_add(sep_y + 3, 2, "Enter Next/Save  |  Esc Cancel", dim_attr)
    else:
        if mode == "reorder":
            line1 = "↑/↓ Move station up/down"
            line2 = "Enter or Esc: save new order and exit"
        else:
            line1 = "↑/↓ Select   Enter Play   Space Pause   n Next   / Search   s Stop"
            line2 = "a Add station   o Reorder   +/- Volume   m Mute   q Quit"
        safe_add(sep_y + 1, 2, line1, dim_attr)
        safe_add(sep_y + 2, 2, line2, dim_attr)

    stdscr.refresh()


def is_backspace(ch):
    return ch in (curses.KEY_BACKSPACE, 127, 8, "\b", "\x7f")


def is_enter(ch):
    return ch in (curses.KEY_ENTER, 10, 13, "\n", "\r")


def is_escape(ch):
    return ch in (27, "\x1b")


def main(stdscr):
    curses.curs_set(0)
    stdscr.timeout(500)
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        curses.init_pair(2, curses.COLOR_GREEN, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)

    stations = load_stations()
    player = RadioPlayer()
    metadata_fetcher = MetadataFetcher(stations)
    selected = 0
    mode = "normal"  # normal | search | add | reorder
    search_query = ""
    add_step = 1
    add_name = ""
    add_url = ""
    notice_msg = ""

    def handle_sig(signum, frame):
        player.stop()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    try:
        while True:
            q = search_query.lower().strip()
            filtered_indices = [
                i for i, s in enumerate(stations) if not q or q in s["name"].lower()
            ]
            if filtered_indices:
                selected = max(0, min(selected, len(filtered_indices) - 1))
            else:
                selected = 0

            player.refresh_metadata()
            while True:
                try:
                    url, title = metadata_fetcher.results.get_nowait()
                except queue.Empty:
                    break
                player.station_titles[url] = title
            draw_ui(
                stdscr,
                stations,
                player,
                selected,
                mode,
                search_query,
                filtered_indices,
                add_step,
                add_name,
                add_url,
                notice_msg,
            )

            try:
                ch = stdscr.get_wch()
            except curses.error:
                continue

            if mode == "search":
                if is_escape(ch):
                    mode = "normal"
                    search_query = ""
                elif is_enter(ch):
                    mode = "normal"
                    if filtered_indices:
                        player.play(stations, filtered_indices[selected])
                elif is_backspace(ch):
                    search_query = search_query[:-1]
                elif ch == curses.KEY_UP and filtered_indices:
                    selected = (selected - 1) % len(filtered_indices)
                elif ch == curses.KEY_DOWN and filtered_indices:
                    selected = (selected + 1) % len(filtered_indices)
                elif isinstance(ch, str) and ch.isprintable():
                    search_query += ch
                continue

            if mode == "add":
                if is_escape(ch):
                    mode = "normal"
                    add_name = ""
                    add_url = ""
                    notice_msg = "Adding cancelled"
                elif is_enter(ch):
                    if add_step == 1:
                        if add_name.strip():
                            add_step = 2
                            notice_msg = ""
                        else:
                            notice_msg = "Please enter a station name"
                    else:
                        url_clean = add_url.strip()
                        name_clean = add_name.strip()
                        if url_clean.startswith(("http://", "https://")):
                            stations.append({"name": name_clean, "url": url_clean})
                            save_stations(stations)
                            metadata_fetcher.set_stations(stations)
                            search_query = ""
                            selected = len(stations) - 1
                            mode = "normal"
                            add_name = ""
                            add_url = ""
                            notice_msg = f"Station '{name_clean}' added"
                        else:
                            notice_msg = "URL must start with http:// or https://"
                elif is_backspace(ch):
                    if add_step == 1:
                        add_name = add_name[:-1]
                    else:
                        add_url = add_url[:-1]
                elif isinstance(ch, str) and ch.isprintable():
                    if add_step == 1:
                        add_name += ch
                    else:
                        add_url += ch
                continue

            if mode == "reorder":
                if is_escape(ch) or is_enter(ch) or ch in ("o", "O"):
                    save_stations(stations)
                    mode = "normal"
                    notice_msg = "Order saved"
                elif ch in (curses.KEY_UP, "k") and len(stations) > 1:
                    if selected > 0:
                        stations[selected], stations[selected - 1] = (
                            stations[selected - 1],
                            stations[selected],
                        )
                        if player.current_index == selected:
                            player.current_index = selected - 1
                        elif player.current_index == selected - 1:
                            player.current_index = selected
                        selected -= 1
                elif ch in (curses.KEY_DOWN, "j") and len(stations) > 1:
                    if selected < len(stations) - 1:
                        stations[selected], stations[selected + 1] = (
                            stations[selected + 1],
                            stations[selected],
                        )
                        if player.current_index == selected:
                            player.current_index = selected + 1
                        elif player.current_index == selected + 1:
                            player.current_index = selected
                        selected += 1
                continue

            # Normal mode
            notice_msg = ""
            if ch in ("q", "Q"):
                break
            elif is_escape(ch):
                if search_query:
                    search_query = ""
            elif ch in (curses.KEY_UP, "k"):
                if filtered_indices:
                    selected = (selected - 1) % len(filtered_indices)
            elif ch in (curses.KEY_DOWN, "j"):
                if filtered_indices:
                    selected = (selected + 1) % len(filtered_indices)
            elif is_enter(ch):
                if filtered_indices:
                    player.play(stations, filtered_indices[selected])
            elif ch in (" ", "p", "P"):
                if player.current_index is not None:
                    player.toggle_pause(stations)
                elif filtered_indices:
                    player.play(stations, filtered_indices[selected])
            elif ch in ("n", "N", "\t", 9):
                if filtered_indices:
                    selected = (selected + 1) % len(filtered_indices)
                    player.play(stations, filtered_indices[selected])
            elif ch in ("s", "S"):
                player.stop()
            elif ch in ("/", "f", "F"):
                mode = "search"
                search_query = ""
                selected = 0
            elif ch in ("a", "A"):
                mode = "add"
                add_step = 1
                add_name = ""
                add_url = ""
            elif ch in ("o", "O"):
                if stations:
                    if search_query and filtered_indices:
                        selected = filtered_indices[selected]
                    search_query = ""
                    mode = "reorder"
            elif ch in ("+", "=", curses.KEY_RIGHT):
                player.change_volume(5)
            elif ch in ("-", "_", curses.KEY_LEFT):
                player.change_volume(-5)
            elif ch in ("m", "M"):
                player.toggle_mute()
            elif isinstance(ch, str) and "1" <= ch <= "9":
                idx = int(ch) - 1
                if idx < len(stations):
                    search_query = ""
                    selected = idx
                    player.play(stations, idx)
    finally:
        metadata_fetcher.stop()
        player.stop()


if __name__ == "__main__":
    curses.wrapper(main)
