"""Servidor estático local del Demo (/, /desktop/) en :3000 (independiente de la presentación :4000)."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent / "apps"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 3000


class TequioStaticHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean == "/desktop" or clean.startswith("/desktop/"):
            rel = clean[len("/desktop"):].lstrip("/") or "index.html"
            return str(ROOT / "desktop" / "dist" / rel)
        rel = clean.lstrip("/") or "index.html"
        return str(ROOT / "site" / "dist" / rel)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), TequioStaticHandler)
    print(f"Tequio Demo Web listo en http://localhost:{PORT}/")
    print(f"  - Sitio principal:          http://localhost:{PORT}/")
    print(f"  - Mostrador Tienda/Cliente: http://localhost:{PORT}/desktop/")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
