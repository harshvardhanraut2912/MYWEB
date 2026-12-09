# MiniBrowser — Lightweight Local Browser with Cookie Control

A minimal, lightweight Linux desktop browser built with **Python**, **GTK 4**, and **WebKitGTK 6.0**, featuring a persistent isolated browser profile, a built-in developer inspector (`Ctrl + H`) with native `WebKitCookieManager` control, and (in later stages) a local FastAPI HTTP control API.

---

## Architecture & Approach

MiniBrowser uses the system-installed **WebKitGTK** engine directly via PyGObject (`gi`), avoiding Electron or bundled Chromium binaries to keep the application footprint small and memory usage low.

### Key Design Principles

- **Native Cookie Management:** All cookie reads, additions, edits, and deletions go through `WebKit.CookieManager` (backed by `Soup.Cookie` and SQLite persistent storage), never `document.cookie`, so `HttpOnly` and `SameSite` attributes are fully supported.
- **Isolated Persistent Profile:** Browser data, cache, and cookies are stored in `~/.local/share/minibrowser/` and never touch existing Chrome, Firefox, or system browser profiles.
- **Lazy-Loaded Inspector:** The developer inspector panel (`Ctrl + H`) is constructed only when opened.
- **Main-Thread UI Safety:** All WebKitGTK and GTK UI updates run on the GTK main loop.
- **No Sensitive Logging:** Cookie values and authentication tokens are never written to logs.

---

## Project Structure

```text
minibrowser/
├── main.py                  # Application entry point (python3 main.py)
├── config/
│   └── settings.py          # Profile paths, start page, and configuration
├── browser/
│   ├── engine.py            # WebKit.WebView wrapper & WebKit.CookieManager operations
│   ├── navigation.py        # URL normalization, https:// prefixing, Google search fallback
│   ├── profile.py           # Persistent NetworkSession & SQLite cookie storage setup
│   └── lifecycle.py         # Startup and clean shutdown management
├── inspector/
│   ├── panel.py             # Lazy-loaded Inspector container (Ctrl + H)
│   ├── cookies.py           # Native Cookie Inspector (view, add, edit, delete, clear, refresh)
│   ├── storage.py           # (Stage 4) LocalStorage, SessionStorage, IndexedDB
│   ├── console.py           # (Stage 4) JavaScript Console
│   └── network.py           # (Stage 4) Basic Network Inspector
├── api/                     # (Stage 5–6) Local FastAPI servers (127.0.0.1:8765 & 8766)
│   ├── cookie_api.py
│   ├── browser_api.py
│   ├── request_api.py
│   └── security.py
├── ui/
│   ├── window.py            # Main GTK 4 window, WebView + Inspector split, Ctrl+H shortcut
│   ├── toolbar.py           # Compact navigation bar (Back, Forward, Reload, URL/Search, Inspector)
│   └── styles.css           # Minimal GTK 4 CSS styling
└── README.md
```

---

## Staged Development Plan

1. **Stage 1 — Core Browser:** Working WebKitGTK 6.0 / GTK 4 browser window with Back, Forward, Reload, URL/search bar (`https://` auto-prefix and Google search fallback), and minimal start page.
2. **Stage 2 — Persistent Profile & Cookie Manager:** Isolated `~/.local/share/minibrowser/` profile using `WebKit.NetworkSession` and SQLite-backed `WebKit.CookieManager`.
3. **Stage 3 — Inspector Panel (`Ctrl + H`) & Cookie Editor:** Toggleable built-in inspector displaying all cookie properties (`name`, `value`, `domain`, `path`, `expires`, `httpOnly`, `secure`, `sameSite`, `session`) with working **Add**, **Edit**, **Delete**, **Delete All**, and **Refresh** actions.
4. **Stage 4 — Storage, Console & Network Inspection:** LocalStorage/SessionStorage editor, IndexedDB check, JS console, and basic network request list.
5. **Stage 5 — Local HTTP API:** FastAPI + Uvicorn servers on `127.0.0.1:8765` (Cookie API) and `127.0.0.1:8766` (Browser & Request API) coordinated with the GTK main loop.
6. **Stage 6 — Security, Testing & Packaging:** Local bearer token auth, domain allowlisting, `install.sh` / `run.sh`, and a local test website for automated verification.

---

## Running MiniBrowser

### Prerequisites (Ubuntu / Zorin OS)

- Python 3.10+
- System packages: `python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-webkit-6.0`, `gir1.2-soup-3.0`

### Start the Browser

```bash
python3 main.py
```

### Keyboard Shortcuts

- `Ctrl + H` — Toggle the built-in Inspector panel
- `Enter` (in URL bar) — Navigate to URL or search Google

### Persistent Profile Location

```text
~/.local/share/minibrowser/
├── profile/    # WebKit website data & SQLite cookies
├── cache/      # WebKit cache
├── storage/    # Application storage
└── config/     # Local configuration
```
