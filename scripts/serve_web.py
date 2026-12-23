"""Preview the new frontend locally.

    python scripts/serve_web.py --data site/data --port 8123

Serves web/ and maps /data/ to the folder produced by `python -m ghostjobs.export`.
Local preview only: it binds to 127.0.0.1 and is not how the site is deployed.
"""
import argparse
import functools
import http.server
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Handler(http.server.SimpleHTTPRequestHandler):
    data_dir: Path

    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/"):
            target = (self.data_dir / clean[len("/data/"):]).resolve()
            return str(target) if self.data_dir in target.parents else str(self.data_dir / "_missing")
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="site/data")
    ap.add_argument("--port", type=int, default=8123)
    a = ap.parse_args()
    Handler.data_dir = Path(a.data).resolve()
    handler = functools.partial(Handler, directory=str(ROOT / "web"))
    with http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler) as srv:
        print(f"http://127.0.0.1:{a.port}/  (data: {Handler.data_dir})")
        srv.serve_forever()


if __name__ == "__main__":
    main()
