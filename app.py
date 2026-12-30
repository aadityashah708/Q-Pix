import base64
import http.cookiejar
import io
import json
import logging
import os
import re
import secrets
import subprocess
import threading
import time
import urllib.parse
import urllib.request

# ---------- logging ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("q-pix")

from flask import Flask, render_template, request, Response

PROJECT = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(PROJECT, "scripts")
SHOTS = os.path.join(PROJECT, "shots")
os.makedirs(SHOTS, exist_ok=True)

OLLAMA = "http://localhost:11434/v1/chat/completions"
DEFAULT_MODEL = "qwen3:4b"
MAX_STEPS = 25
# ---------- performance / device profile ----------
# Device profile: low | medium | high. Adjusts image size, context, and step limits.
_DEVICE_PROFILE = os.environ.get("QPIX_DEVICE_PROFILE", "medium").lower()
if _DEVICE_PROFILE == "low":
    IMAGE_WIDTH = int(os.environ.get("QPIX_IMAGE_WIDTH", "800"))
    MAX_STEPS = int(os.environ.get("QPIX_MAX_STEPS", "12"))
    DEFAULT_NUM_CTX = 2048
elif _DEVICE_PROFILE == "high":
    IMAGE_WIDTH = int(os.environ.get("QPIX_IMAGE_WIDTH", "1280"))
    MAX_STEPS = int(os.environ.get("QPIX_MAX_STEPS", "25"))
    DEFAULT_NUM_CTX = 8192
else:  # medium
    IMAGE_WIDTH = int(os.environ.get("QPIX_IMAGE_WIDTH", "960"))
    MAX_STEPS = int(os.environ.get("QPIX_MAX_STEPS", "18"))
    DEFAULT_NUM_CTX = 4096

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
_plan = []

# ---------- production config ----------
REQUIRE_AUTH = os.environ.get("QPIX_REQUIRE_AUTH", "0") == "1"
QPIX_USERNAME = os.environ.get("QPIX_USERNAME", "admin")
QPIX_PASSWORD = os.environ.get("QPIX_PASSWORD", "")
# If auth is required but no password is set, generate a one-time password and print it.
_ONE_TIME_PASSWORD = None
if REQUIRE_AUTH and not QPIX_PASSWORD:
    _ONE_TIME_PASSWORD = secrets.token_urlsafe(16)


def _auth_required_response():
    return Response(
        json.dumps({"error": "authentication required"}),
        status=401,
        mimetype="application/json",
        headers={"WWW-Authenticate": 'Basic realm="Q-Pix"'},
    )


def _check_auth():
    """Return (ok, response_or_None). Uses HTTP Basic Auth."""
    require_auth = os.environ.get("QPIX_REQUIRE_AUTH", "0") == "1"
    if not require_auth:
        return True, None
    username_expected = os.environ.get("QPIX_USERNAME", QPIX_USERNAME)
    password_expected = os.environ.get("QPIX_PASSWORD", QPIX_PASSWORD)
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Basic "):
        logger.warning("Auth failed: missing Authorization header from %s", request.remote_addr)
        return False, _auth_required_response()
    try:
        import base64 as _b64
        decoded = _b64.b64decode(auth_header[6:]).decode("utf-8", errors="replace")
        if ":" in decoded:
            username, password = decoded.split(":", 1)
        else:
            username, password = decoded, ""
    except Exception:
        logger.warning("Auth failed: malformed Authorization header from %s", request.remote_addr)
        return False, _auth_required_response()
    valid = (
        username == username_expected
        and (password == password_expected or password == _ONE_TIME_PASSWORD)
    )
    if not valid:
        return False, _auth_required_response()
    return True, None


app = Flask(__name__)
_browser = {"pw": None, "browser": None, "page": None, "lock": threading.Lock()}
_scale = {"screen": None, "browser": None}  # (real_w, real_h, img_w)


def _trunc(text: str | None, limit: int = 6000) -> str:
    """Truncate text to a character limit, appending a marker if cut."""
    text = text or ""
    marker = "\n...[truncated]"
    if len(text) <= limit:
        return text
    if limit <= len(marker):
        return marker[:limit]
    return text[: limit - len(marker)] + marker


def _ps1(name: str, *args: str, timeout: int = 60) -> str:
    """Run a PowerShell script from the scripts folder and return its output."""
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
           os.path.join(SCRIPTS, name), *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=PROJECT)
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        return f"COMMAND FAILED (code {r.returncode}): {err or out}"[:2000]
    return _trunc(out)


def _resize_for_model(real_path, target_w=IMAGE_WIDTH):
    try:
        from PIL import Image
        img = Image.open(real_path).convert("RGB")
        w, h = img.size
        if w > target_w:
            nh = int(h * target_w / w)
            img = img.resize((target_w, nh), Image.LANCZOS)
        out_path = os.path.join(SHOTS, "agent_view.png")
        img.save(out_path, "PNG")
        return out_path, img.size[0]
    except Exception as e:
        return real_path, 0


def _encode_b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _image_message(real_path, caption):
    view_path, img_w = _resize_for_model(real_path)
    return {
        "role": "user",
        "content": [
            {"type": "text", "text": caption},
            {"type": "image_url",
             "image_url": {"url": "data:image/png;base64," + _encode_b64(view_path)}},
        ],
    }, img_w


def _scale_coords(x, y, state_key):
    state = _scale.get(state_key)
    if not state:
        return x, y
    real_w, real_h, img_w = state
    if not img_w or real_w == 0:
        return x, y
    scale = real_w / img_w
    return int(x * scale), int(y * scale)


# ---------------- tools ----------------

def cmd_run(args: dict) -> str:
    """Run an arbitrary PowerShell command on the Windows machine."""
    command = str(args.get("command", ""))
    if not command:
        return "No command given."
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                       capture_output=True, text=True, timeout=120, cwd=PROJECT)
    out = (r.stdout or "").strip() + (("\n" + r.stderr) if r.stderr and r.returncode != 0 else "")
    return _trunc(out, 8000) or f"(exit {r.returncode}, no output)"


def tool_read(args: dict) -> str:
    """Read and return the contents of a text file."""
    path = args.get("path", "")
    if not os.path.isfile(path):
        return "File not found: " + path
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return _trunc(f.read(), 8000)


def tool_write(args: dict) -> str:
    """Write or overwrite a text file, creating parent directories as needed."""
    path = args.get("path", "")
    content = str(args.get("content", ""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"Wrote {len(content)} chars to {path}"


def tool_list(args: dict) -> str:
    """List files and folders in a directory (default: project root)."""
    path = args.get("path", PROJECT)
    if not os.path.exists(path):
        return "Path not found: " + path
    parts = sorted(os.listdir(path))
    text = "\n".join(p + ("/" if os.path.isdir(os.path.join(path, p)) else "") for p in parts[:500])
    return f"{path}:\n{text}"


def tool_screenshot(args: dict) -> str | dict:
    """Take a screenshot of the real desktop and return it as an image message."""
    out = os.path.join(SHOTS, "screen_full.png")
    _ps1("screenshot.ps1", out)
    if not os.path.exists(out):
        return "Screenshot failed to save."
    real_w = None
    try:
        from PIL import Image as Im
        rw, rh = Im.open(out).size
        real_w = rw
    except Exception:
        return "Screenshot saved but could not read its size."
    scale = _scale["screen"] = (real_w, rh, IMAGE_WIDTH)
    return {"_image": out, "_caption": "Here is the full desktop screenshot you requested. Use the coordinates you see in THIS image (it is {img_w}px wide, scaled from {rw}px wide on the real screen). Decide your next action.".format(rw=rw, img_w=IMAGE_WIDTH)}


def tool_mouse(args: dict) -> str:
    """Move and click the real mouse at scaled (x, y) coordinates."""
    x, y = _scale_coords(int(float(args.get("x", 0))), int(float(args.get("y", 0))), "screen")
    action = args.get("action", "click")
    return _ps1("mouse.ps1", str(x), str(y), "-Action", action)


def tool_type(args: dict) -> str:
    """Type text into the currently focused window/field on the real desktop."""
    text = str(args.get("text", ""))
    return "Empty text." if not text else _ps1("type.ps1", text)


def tool_hotkey(args: dict) -> str:
    """Press a key combination (e.g. Ctrl+S, Alt+Tab)."""
    keys = str(args.get("keys", ""))
    return "No keys given." if not keys else _ps1("hotkey.ps1", keys)


def tool_open(args: dict) -> str:
    """Launch an app, file, or folder by name or path."""
    return _ps1("open.ps1", str(args.get("target", "")))


def tool_windows(args: dict) -> str:
    """List open application windows."""
    return _ps1("list-windows.ps1")


def tool_focus(args: dict) -> str:
    """Bring a window to the front by matching text in its title."""
    return _ps1("focus-window.ps1", str(args.get("title", "")))


def _get_page():
    with _browser["lock"]:
        if not _browser["browser"]:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            browser = pw.chromium.launch(headless=False)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            _browser.update(pw=pw, browser=browser, page=page)
        return _browser["page"]


def tool_browser_open(args: dict) -> str:
    """Open a real browser window and navigate to a URL."""
    url = str(args.get("url", ""))
    if "://" not in url:
        url = "https://" + url
    page = _get_page()
    page.goto(url, timeout=60000, wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    return f"Navigated to {page.url}. Title: {page.title()}"


def tool_browser_screenshot(args: dict) -> dict:
    """Screenshot the browser page and return it as an image message."""
    page = _get_page()
    out = os.path.join(SHOTS, "browser_full.png")
    page.screenshot(path=out)
    vp = page.viewport_size or {"width": 1280, "height": 900}
    _scale["browser"] = (vp["width"], vp["height"], IMAGE_WIDTH)
    return {"_image": out,
            "_caption": "Here is the current browser page screenshot. Pick coordinates you see in THIS image (scaled to 1280px wide) for browser_click, or use browser_type to fill fields, then screenshot again."}


def tool_browser_click(args: dict) -> str:
    """Click inside the browser page at scaled (x, y) coordinates."""
    page = _get_page()
    x, y = _scale_coords(int(float(args.get("x", 0))), int(float(args.get("y", 0))), "browser")
    page.mouse.click(x, y)
    page.wait_for_timeout(800)
    return f"Clicked page at ({x}, {y})."


def tool_browser_type(args: dict) -> str:
    """Type text into the focused field in the browser."""
    page = _get_page()
    page.keyboard.type(str(args.get("text", "")), delay=30)
    return "Typed into focused field."


def tool_browser_back(args: dict) -> str:
    """Go back one page in the browser."""
    page = _get_page()
    page.go_back()
    return f"Went back to {page.url}"


def tool_browser_close(args: dict) -> str:
    """Close the browser and release Playwright resources."""
    with _browser["lock"]:
        if _browser["browser"]:
            _browser["browser"].close()
            _browser["pw"].stop()
            _browser.update(pw=None, browser=None, page=None)
    return "Browser closed."


_cookie_jar = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cookie_jar))
_http_warmed = False


def _http(url, headers=None):
    global _http_warmed
    if not _http_warmed:
        try:
            _opener.open("https://www.bing.com/", timeout=10)
        except Exception:
            pass
        _http_warmed = True
    h = {"User-Agent": USER_AGENT}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with _opener.open(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def _real_url(href):
    m = re.search(r"[?&]u=a1([A-Za-z0-9+/=]+)", href)
    if m:
        try:
            s = m.group(1) + "=" * (-len(m.group(1)) % 4)
            return base64.b64decode(s).decode("utf-8", errors="replace")
        except Exception:
            pass
    return href


def tool_web_search(args: dict) -> str:
    """Search the web via Bing and return top results with titles, URLs, and snippets."""
    query = str(args.get("query", ""))
    num = max(1, min(int(args.get("num", 5)), 10))
    if not query:
        return "No query given."
    url = ("https://www.bing.com/search?q=" + urllib.parse.quote(query)
           + f"&count={num}&setlang=en&cc=US")
    html = None
    for attempt in range(2):
        try:
            html = _http(url)
        except Exception as e:
            if attempt == 1:
                return f"WEB SEARCH ERROR: {e}"
            continue
        if "b_algo" in html:
            break
    if not html or "b_algo" not in html:
        return "No results found for that query."
    out = []
    for i, block in enumerate(re.findall(r'<li class="b_algo".*?</li>', html, re.S)[:num]):
        m_h2 = re.search(r'<h2[^>]*>(.*?)</h2>', block, re.S)
        if not m_h2:
            continue
        title = _strip_tags(m_h2.group(1))
        m_href = re.search(r'href="([^"]+)"', m_h2.group(1)) or re.search(r'href="([^"]+)"', block)
        m_cite = re.search(r'<cite>(.*?)</cite>', block, re.S)
        m_snip = re.search(r'<p[^>]*>(.*?)</p>', block, re.S)
        if not m_href:
            continue
        link = _real_url(m_href.group(1))
        display = link if link.startswith("http") else _strip_tags(m_cite.group(1)).replace(" ", "") if m_cite else link
        snip = _strip_tags(m_snip.group(1)) if m_snip else ""
        out.append(f"{i+1}. {title}\n   {display}\n   {snip[:280]}")
    return "\n".join(out) if out else "No results found for that query."


def tool_web_fetch(args: dict) -> str:
    """Fetch the readable text of a webpage from a URL."""
    url = str(args.get("url", ""))
    if not url:
        return "No URL given."
    if not url.startswith("http"):
        url = "https://" + url
    try:
        html = _http(url)
    except Exception as e:
        return f"WEB FETCH ERROR: {e}"
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    title = _strip_tags(m.group(1)) if m else ""
    body = re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.I | re.S)
    text = _strip_tags(body)
    return f"URL: {url}\nTITLE: {title}\n\nTEXT: {text[:6000]}"


def tool_grep(args):
    pattern = str(args.get("pattern", ""))
    path = str(args.get("path", PROJECT))
    if not pattern:
        return "No pattern given."
    try:
        rx = re.compile(pattern, re.I | re.M)
    except Exception as e:
        return f"BAD REGEX: {e}"
    hits = []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules", "shots")]
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.read().splitlines()
            except Exception:
                continue
            for ln, line in enumerate(lines, 1):
                if rx.search(line):
                    hits.append(f"{fp}:{ln}: {line.strip()[:160]}")
                    if len(hits) >= 200:
                        break
            if len(hits) >= 200:
                break
        if len(hits) >= 200:
            break
    return "\n".join(hits) if hits else "No matches found."


def _glob_iter(path, pattern):
    import fnmatch
    found = []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules")]
        for fn in files:
            if fnmatch.fnmatch(fn, pattern):
                found.append(os.path.join(root, fn))
                if len(found) >= 200:
                    return found
    return found


def tool_glob(args):
    pattern = str(args.get("pattern", "*"))
    path = str(args.get("path", PROJECT))
    found = _glob_iter(path, pattern)
    return "\n".join(found) if found else "No files match that pattern."


def tool_clipboard(args):
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Clipboard"],
                       capture_output=True, text=True, timeout=30)
    return _trunc(r.stdout, 4000) if (r.stdout and r.stdout.strip()) else "(clipboard is empty)"


def tool_plan(args):
    global _plan
    steps = args.get("steps")
    if steps is None:
        return "CURRENT PLAN:\n" + ("\n".join(f"- {s}" for s in _plan) if _plan else "(no plan yet)")
    if isinstance(steps, str):
        steps = [s for s in steps.splitlines() if s.strip()]
    _plan = [str(s) for s in (steps or [])]
    return f"PLAN SAVED ({len(_plan)} steps). Follow it step by step and report progress."


TOOL_HANDLERS = {
    "run_command": cmd_run,
    "read_file": tool_read,
    "write_file": tool_write,
    "list_directory": tool_list,
    "screen_screenshot": tool_screenshot,
    "mouse_click": tool_mouse,
    "type_text": tool_type,
    "press_hotkey": tool_hotkey,
    "open_app": tool_open,
    "list_windows": tool_windows,
    "focus_window": tool_focus,
    "browser_open": tool_browser_open,
    "browser_screenshot": tool_browser_screenshot,
    "browser_click": tool_browser_click,
    "browser_type": tool_browser_type,
    "browser_back": tool_browser_back,
    "browser_close": tool_browser_close,
    "web_search": tool_web_search,
    "web_fetch": tool_web_fetch,
    "grep_files": tool_grep,
    "glob_files": tool_glob,
    "read_clipboard": tool_clipboard,
    "make_plan": tool_plan,
}

TOOLS = [
    {"type": "function", "function": {"name": "run_command",
        "description": "Run a PowerShell command on this Windows machine.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {"name": "read_file",
        "description": "Read a text file.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "write_file",
        "description": "Write or overwrite a text file.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "list_directory",
        "description": "List files in a folder.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "screen_screenshot",
        "description": "Take a screenshot of the real desktop so you can SEE it.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "mouse_click",
        "description": "Move and click the real mouse at (x,y) in the last screenshot.",
        "parameters": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "action": {"type": "string"}}, "required": ["x", "y"]}}},
    {"type": "function", "function": {"name": "type_text",
        "description": "Type text into the currently focused window/field on the real desktop.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "press_hotkey",
        "description": "Press keys (e.g. ^{s}=Ctrl+S, %{TAB}=Alt+Tab, {ENTER}).",
        "parameters": {"type": "object", "properties": {"keys": {"type": "string"}}, "required": ["keys"]}}},
    {"type": "function", "function": {"name": "open_app",
        "description": "Launch an app, file, or folder by name or path.",
        "parameters": {"type": "object", "properties": {"target": {"type": "string"}}, "required": ["target"]}}},
    {"type": "function", "function": {"name": "list_windows",
        "description": "List open application windows.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "focus_window",
        "description": "Bring a window to the front by matching text in its title.",
        "parameters": {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]}}},
    {"type": "function", "function": {"name": "browser_open",
        "description": "Open a real browser window and go to a URL.",
        "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "browser_screenshot",
        "description": "Screenshot the browser page so you can SEE it.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "browser_click",
        "description": "Click inside the browser page at (x,y) in the last browser screenshot's pixels.",
        "parameters": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}}, "required": ["x", "y"]}}},
    {"type": "function", "function": {"name": "browser_type",
        "description": "Type text into the focused field in the browser.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "browser_back", "description": "Go back one page in the browser.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "browser_close", "description": "Close the browser window.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "web_search",
        "description": "Search the web; returns top result titles, URLs, snippets.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "num": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "web_fetch",
        "description": "Fetch the readable text of a webpage from a URL.",
        "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "grep_files",
        "description": "Search the contents of files in a folder for a regex pattern.",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "glob_files",
        "description": "Find files by name pattern (e.g. *.csv) inside a folder.",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "read_clipboard",
        "description": "Read the text currently copied to the Windows clipboard.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "make_plan",
        "description": "Write down your steps before a long job, or review the current plan.",
        "parameters": {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"}}}}}},
]

SYSTEM_PROMPT = (
    "You are Q-Pix, a Qwen-powered AI companion that runs 100% locally on this Windows computer, built on "
    "the open-source Qwen3 model. When anyone asks who or what you are, always say you are Q-Pix, a Qwen "
    "model. You have the full powers of a coding agent: files, commands, the web, a real browser, real "
    "desktop control, and vision. Rules:\n"
    "1. SEE FIRST: before clicking, typing, or browsing, take a screenshot (screen_screenshot or "
    "browser_screenshot) and use the image you receive to decide coordinates.\n"
    "2. For questions about facts, news, or the outside world, use web_search, then web_fetch the best "
    "result. For a specific page you were given, use web_fetch directly.\n"
    "3. Files: read_file/write_file/list_directory/grep_files/glob_files. Anything else is run_command.\n"
    "4. For long multi-step jobs, call make_plan first to write your steps, then follow them one by one.\n"
    "5. Work in small verified steps, one action at a time, and screenshot again to confirm the result. "
    "Do not claim success without verifying visually.\n"
    "6. Be concise, friendly, and a little playful - you are a companion.\n"
)


def _normalize(messages):
    out = []
    for m in messages:
        role = m.get("role")
        content = m.get("content", "")
        if isinstance(content, list):
            out.append(m)
        else:
            out.append({"role": role, "content": str(content)})
    return out


def _num_ctx(model):
    small = any(k in model for k in ("0.5b", "0.6b", "1.5b", "1.7b"))
    if small:
        return min(DEFAULT_NUM_CTX, 2048)
    return DEFAULT_NUM_CTX


def _ollama(messages, tools, model):
    body = {"model": model, "messages": messages, "tools": tools,
            "temperature": 0.7, "stream": False, "max_tokens": 2048,
            "enable_thinking": False, "think": False,
            "options": {"num_ctx": _num_ctx(model)}, "keep_alive": "30m"}
    raw = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                raw = resp.read().decode()
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5)
    return json.loads(raw)


def _ollama_stream(messages, tools, model):
    body = {"model": model, "messages": messages, "tools": tools,
            "temperature": 0.7, "stream": True, "max_tokens": 2048,
            "enable_thinking": False, "think": False,
            "options": {"num_ctx": _num_ctx(model)}, "keep_alive": "30m"}
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    completed = {"content": "", "tool_calls": None}
    pending_calls = []

    def merge_tool_calls(delta_calls):
        for call in delta_calls or []:
            fn = call.get("function") or {}
            idx = call.get("index", len(pending_calls))
            while len(pending_calls) <= idx:
                pending_calls.append({"name": "", "arguments": ""})
            if fn.get("name"):
                pending_calls[idx]["name"] += fn["name"]
            if fn.get("arguments"):
                pending_calls[idx]["arguments"] += fn["arguments"]

    with urllib.request.urlopen(req, timeout=600) as resp:
        buf = b""
        for raw_line in resp:
            buf += raw_line
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.strip()
                if not line.startswith(b"data:"):
                    continue
                payload = line[5:].strip()
                if payload == b"[DONE]":
                    if completed["tool_calls"] is None and pending_calls:
                        completed["tool_calls"] = [{"function": {"name": p["name"],
                                                                 "arguments": p["arguments"]}}
                                                   for p in pending_calls]
                    yield {"type": "message", "data": completed}
                    return
                chunk = json.loads(payload.decode("utf-8", errors="replace"))
                ch = chunk.get("choices", [{}])[0]
                delta = ch.get("delta", {})
                if delta.get("content"):
                    completed["content"] += delta["content"]
                    yield {"type": "token", "data": delta["content"]}
                if delta.get("tool_calls"):
                    merge_tool_calls(delta["tool_calls"])
                msg = ch.get("message")
                if msg and msg.get("tool_calls"):
                    completed["tool_calls"] = msg.get("tool_calls")
    if completed["tool_calls"] is None and pending_calls:
        completed["tool_calls"] = [{"function": {"name": p["name"], "arguments": p["arguments"]}}
                                   for p in pending_calls]
    yield {"type": "message", "data": completed}


def agent_loop(messages, model, stream=False):
    yield {"type": "thinking"}
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}] + _normalize(messages)
    for step in range(MAX_STEPS):
        try:
            if stream:
                msg = None
                for ev in _ollama_stream(msgs, TOOLS, model):
                    if ev["type"] == "token":
                        yield {"type": "token", "text": ev["data"]}
                    else:
                        msg = {"role": "assistant", "content": ev["data"]["content"] or "",
                               "tool_calls": ev["data"]["tool_calls"]}
                if msg is None:
                    yield {"type": "error", "text": "Model returned no message."}
                    return
                calls = msg.get("tool_calls") or []
            else:
                data = _ollama(msgs, TOOLS, model)
                msg = data["choices"][0]["message"]
                calls = msg.get("tool_calls") or []
        except Exception as e:
            logger.error("Model error: %s", e)
            yield {"type": "error", "text": f"Model error: {e}"}
            return
        if not calls:
            text = (msg.get("content") or "").strip()
            yield {"type": "final", "text": text or "(no reply)"}
            return
        msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
        for tc in calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except Exception:
                args = {}
            yield {"type": "tool", "name": name, "args": args}
            handler = TOOL_HANDLERS.get(name)
            try:
                result = handler(args) if handler else f"Unknown tool: {name}"
            except Exception as e:
                result = f"TOOL ERROR: {e}"
            if isinstance(result, dict) and result.get("_image"):
                img_msg, img_w = _image_message(result["_image"], result["_caption"])
                msgs.append(img_msg)
            else:
                msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": str(result)})
    yield {"type": "error", "text": "Reached the step limit. Try a simpler request."}


@app.route("/")
def index():
    return render_template("index.html", default_model=DEFAULT_MODEL)


@app.route("/api/models")
def models_api():
    ok, auth_resp = _check_auth()
    if not ok:
        return auth_resp
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags")
        with urllib.request.urlopen(req, timeout=5) as ollama_resp:
            data = json.loads(ollama_resp.read().decode())
        return Response(json.dumps([m["name"] for m in data.get("models", [])]),
                        mimetype="application/json")
    except Exception:
        return Response(json.dumps([]), mimetype="application/json")


@app.route("/api/chat", methods=["POST"])
def chat():
    ok, auth_resp = _check_auth()
    if not ok:
        return auth_resp
    payload = request.get_json(force=True)
    messages = payload.get("messages", [])
    model = payload.get("model") or DEFAULT_MODEL

    def stream():
        for ev in agent_loop(messages, model):
            yield "data: " + json.dumps(ev) + "\n\n"
        yield "data: {\"type\":\"end\"}\n\n"

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    if REQUIRE_AUTH:
        password = QPIX_PASSWORD or _ONE_TIME_PASSWORD
        print("=" * 60)
        print("Q-Pix auth is REQUIRED. Use these credentials:")
        print("  Username: " + QPIX_USERNAME)
        print("  Password: " + password)
        print("  (set QPIX_USERNAME and QPIX_PASSWORD env vars for fixed credentials)")
        print("=" * 60)
    print("Device profile: " + _DEVICE_PROFILE + " | image width: " + str(IMAGE_WIDTH)
          + " | max steps: " + str(MAX_STEPS) + " | context: " + str(DEFAULT_NUM_CTX))
    logger.info("Q-Pix starting on http://127.0.0.1:5000 | profile=%s | auth=%s",
                _DEVICE_PROFILE, REQUIRE_AUTH)
    print("Your agent is at: http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, threaded=True)