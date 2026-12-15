"""Servidor independiente para la Presentacion del Jurado en :4000 (separado del Demo :3000)."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

DOCS_PRES = Path(__file__).resolve().parents[2] / "docs" / "presentacion"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 4000


class PresentationHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0].lstrip("/")
        if not clean:
            clean = "presentacion-tequio.html"
        return str(DOCS_PRES / clean)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), PresentationHandler)
    print(f"Presentaciones Tequio (independientes del demo) en http://localhost:{PORT}/")
    print(f"  - Presentación con Voz (13 láminas): http://localhost:{PORT}/presentacion-tequio.html")
    print(f"  - Expediente Interactivo Jurado:     http://localhost:{PORT}/expediente-interactivo-jurado.html")
    print(f"  - Simulador AWS Local:               http://localhost:{PORT}/guia-interactiva-aws-presentacion.html")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
