import functools
import http.server
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class ImpersonationTests(unittest.TestCase):
    def test_downloader_can_use_browser_transport(self):
        """Exercise yt-dlp's installed browser backend without an external site."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            content = b"pi-downloader browser transport fixture\n"
            (root / "fixture.mp4").write_bytes(content)
            handler = functools.partial(QuietHandler, directory=directory)
            with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    output = root / "downloaded.mp4"
                    result = subprocess.run([
                        sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-cache-dir",
                        "--no-progress", "--no-playlist", "--impersonate", "chrome",
                        "-o", str(output),
                        f"http://127.0.0.1:{server.server_port}/fixture.mp4",
                    ], capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(output.read_bytes(), content)
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
