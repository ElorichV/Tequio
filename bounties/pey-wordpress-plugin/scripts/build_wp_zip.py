#!/usr/bin/env python3
"""Empaqueta plugin/ en dist/codi-woocommerce-gateway.zip listo para subir en WordPress."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugin"
DIST_DIR = ROOT / "dist"
OUT_ZIP = DIST_DIR / "codi-woocommerce-gateway.zip"


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(PLUGIN_DIR.rglob("*")):
            if file_path.is_file():
                arcname = Path("codi-woocommerce-gateway") / file_path.relative_to(PLUGIN_DIR)
                zf.write(file_path, arcname.as_posix())
    print(f"Plugin empaquetado: {OUT_ZIP}")


if __name__ == "__main__":
    main()
