from pathlib import Path
import re

from scripts.build_cloudflare import build_cloudflare

ROOT = Path(__file__).resolve().parent.parent
FUNCTIONS_API = ROOT / "functions" / "api"
INDEX_HTML = ROOT / "web" / "templates" / "index.html"


def test_cloudflare_functions_are_pure_proxies():
    js_files = list(FUNCTIONS_API.rglob("*.js"))
    assert js_files, "Expected Cloudflare function files in functions/api/"

    proxy_js = (FUNCTIONS_API / "_proxy.js").read_text(encoding="utf-8")
    assert "ANALYSIS_API_BASE_URL" in proxy_js
    assert "fetch(upstreamUrl" in proxy_js

    for js_file in js_files:
        text = js_file.read_text(encoding="utf-8")
        assert "Math.random" not in text, f"Found fabricated randomness in {js_file}"
        assert not re.search(r"\b(Qxf7|Bxf7|axb4|Stockfish)\b", text), (
            f"Found heuristic/hardcoded chess data in {js_file}"
        )


def test_frontend_no_fake_auth_and_safe_dom_rendering():
    html = INDEX_HTML.read_text(encoding="utf-8")

    # No fake localStorage sign-in/sign-up
    assert "localStorage" not in html
    assert "sign in" not in html.lower()
    assert "sign up" not in html.lower()

    # No raw innerHTML assignments
    assert ".innerHTML" not in html
    assert "escapeHtml" in html
    assert ".textContent" in html


def test_frontend_features_and_honest_demo():
    html = INDEX_HTML.read_text(encoding="utf-8")

    # Honest demo labeling
    assert "Sample Demo Dataset (whysooraj)" in html

    # PGN upload + async polling
    assert 'id="pgnFile"' in html
    assert 'id="pgnText"' in html
    assert "/api/analyze" in html
    assert "/api/status/" in html
    assert "/api/results/" in html

    # Why this move, Why not, analytics, shareable link
    assert 'id="whyMovePanel"' in html
    assert 'id="whyNotSection"' in html
    assert 'id="statRate"' in html
    assert 'id="copyShareBtn"' in html


def test_build_cloudflare_generates_matching_artifacts(tmp_path):
    out = build_cloudflare(tmp_path / "cf-out")
    assert (out / "index.html").read_text(encoding="utf-8") == INDEX_HTML.read_text(encoding="utf-8")
    assert (out / "functions" / "api" / "_proxy.js").exists()
    assert (out / "functions" / "api" / "analyze.js").exists()
