#!/usr/bin/env python3
"""Build script to generate cloudflare-build/ from web/ and functions/."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_TEMPLATES = ROOT / "web" / "templates"
WEB_STATIC = ROOT / "web" / "static"
FUNCTIONS_DIR = ROOT / "functions"
OUT_DIR = ROOT / "cloudflare-build"


def build_cloudflare(out_dir: Path = OUT_DIR) -> Path:
    """Generate Cloudflare Pages deployment directory from canonical sources."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # Copy index.html
    src_index = WEB_TEMPLATES / "index.html"
    if not src_index.exists():
        raise FileNotFoundError(f"Missing template: {src_index}")
    shutil.copy2(src_index, out_dir / "index.html")

    # Sync static/
    out_static = out_dir / "static"
    if out_static.exists():
        shutil.rmtree(out_static)
    if WEB_STATIC.exists():
        shutil.copytree(WEB_STATIC, out_static)

    # Sync functions/
    out_functions = out_dir / "functions"
    if out_functions.exists():
        shutil.rmtree(out_functions)
    if FUNCTIONS_DIR.exists():
        shutil.copytree(FUNCTIONS_DIR, out_functions)

    return out_dir


if __name__ == "__main__":
    target = build_cloudflare()
    print(f"Built Cloudflare artifacts in {target}")
