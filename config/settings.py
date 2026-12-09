"""Application configuration and persistent profile paths for MiniBrowser."""

from pathlib import Path

APP_ID = "org.minibrowser.MiniBrowser"
APP_TITLE = "MiniBrowser"
DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 800

DATA_ROOT = Path.home() / ".local" / "share" / "minibrowser"
PROFILE_DIR = DATA_ROOT / "profile"
CACHE_DIR = DATA_ROOT / "cache"
STORAGE_DIR = DATA_ROOT / "storage"
CONFIG_DIR = DATA_ROOT / "config"
COOKIES_DB_PATH = PROFILE_DIR / "cookies.sqlite"
API_TOKEN_PATH = CONFIG_DIR / "api_token"
ALLOWED_DOMAINS_PATH = CONFIG_DIR / "allowed_domains.json"

API_HOST = "127.0.0.1"
COOKIE_API_PORT = 8765
BROWSER_API_PORT = 8766
DEFAULT_ALLOWED_DOMAINS = ["localhost", "127.0.0.1", "::1"]

SEARCH_URL_TEMPLATE = "https://www.google.com/search?q={query}"

START_PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>MiniBrowser</title>
  <style>
    body {
      font-family: system-ui, -apple-system, sans-serif;
      background: #fafafa;
      color: #222;
      display: flex;
      align-items: center;
      justify-content: center;
      height: 90vh;
      margin: 0;
    }
    .card {
      text-align: center;
      max-width: 460px;
      padding: 2rem;
    }
    h1 { font-size: 1.6rem; margin-bottom: 0.4rem; }
    p { color: #555; font-size: 0.95rem; line-height: 1.5; }
    kbd {
      background: #eee;
      border: 1px solid #ccc;
      border-radius: 4px;
      padding: 2px 6px;
      font-size: 0.85rem;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>MiniBrowser</h1>
    <p>Enter a URL or search query in the bar above.</p>
    <p>Press <kbd>Ctrl</kbd> + <kbd>H</kbd> to open the built-in Inspector.</p>
  </div>
</body>
</html>
"""
