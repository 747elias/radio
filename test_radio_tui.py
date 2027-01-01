import importlib.util
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
