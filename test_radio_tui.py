import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock


SPEC = importlib.util.spec_from_file_location(
    "radio_tui", Path(__file__).with_name("radio-tui.py")
)
radio_tui = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(radio_tui)


class MetadataHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.metadata_requested = self.headers.get("Icy-MetaData")
        metadata = b"StreamTitle='Artist - Song';"
        metadata += b"\0" * ((-len(metadata)) % 16)
        self.send_response(200)
        self.send_header("icy-metaint", "5")
        self.end_headers()
        self.wfile.write(b"audio")
        self.wfile.write(bytes([len(metadata) // 16]))
        self.wfile.write(metadata)
        self.wfile.flush()

    def log_message(self, format, *args):
        pass


class MetadataFetcherTests(unittest.TestCase):
    def test_reads_title_from_icy_stream_without_playing_it(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), MetadataHandler)
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/radio"
            self.assertEqual(radio_tui.fetch_stream_title(url), "Artist - Song")
            self.assertEqual(server.metadata_requested, "1")
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join()


class StationDefaultsTests(unittest.TestCase):
    def test_existing_station_file_gets_new_default_without_losing_saved_stations(self):
        with tempfile.TemporaryDirectory() as config_dir:
            stations_file = Path(config_dir) / "stations.json"
            saved_stations = [{"name": "My station", "url": "https://example.com/live"}]
            stations_file.write_text(json.dumps(saved_stations), encoding="utf-8")
            with mock.patch.object(radio_tui, "CONFIG_DIR", config_dir), mock.patch.object(
                radio_tui, "STATIONS_FILE", str(stations_file)
            ):
                stations = radio_tui.load_stations()
                loaded_again = radio_tui.load_stations()

            self.assertEqual(stations[0], radio_tui.DEFAULT_STATIONS[0])
            self.assertEqual(stations[1:], saved_stations)
            self.assertEqual(loaded_again, stations)
            self.assertEqual(json.loads(stations_file.read_text(encoding="utf-8")), stations)


if __name__ == "__main__":
    unittest.main()
