import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app

TTY = sys.stdout.isatty()

if TTY:
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetConsoleOutputCP(65001)
        k.SetConsoleCP(65001)
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        k.GetConsoleMode(h, ctypes.byref(mode))
        k.SetConsoleMode(h, mode.value | 0x0004)
        VT = True
    except Exception:
        VT = False
else:
    VT = False

GREEN = "\033[92m" if VT else ""
CYAN = "\033[96m" if VT else ""
YELLOW = "\033[93m" if VT else ""
MAGENTA = "\033[95m" if VT else ""
RED = "\033[91m" if VT else ""
DIM = "\033[2m" if VT else ""
RESET = "\033[0m" if VT else ""

NAME = "Q-Pix"
SPIN_FRAMES = "◐◓◑◒"


class Spinner:
    def __init__(self, label):
        self.label = label
        self._stop = threading.Event()
        self._started = time.time()
        self._thread = None

    def start(self):
        if not TTY:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        i = 0
        try:
            while not self._stop.is_set():
                frame = SPIN_FRAMES[i % len(SPIN_FRAMES)]
                el = int(time.time() - self._started)
                line = f"\r{CYAN}{frame}{RESET} {self.label} {DIM}{el}s{RESET}"
                sys.stdout.write(line + " " * max(0, 46 - len(line.replace("\x1b", ""))) + "\r")
                sys.stdout.flush()
                i += 1
                self._stop.wait(0.18)
        finally:
            sys.stdout.write("\r" + " " * 64 + "\r")
            sys.stdout.flush()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)

    @property
    def elapsed(self):
        return int(time.time() - self._started)


def short_args(args):
    try:
        s = json.dumps(args)
    except Exception:
        s = str(args)
    return s if len(s) < 60 else s[:60] + "..."


def run(messages, model):
    started = time.time()
    sp = Spinner(f"thinking with {model} ...")
    sp.start()
    prefix_done = False
    final_text = ""
    for ev in app.agent_loop(messages, model, stream=True):
        t = ev.get("type")
        if t == "token":
            if sp:
                sp.stop()
                sp = None
                print(f"\r{CYAN}{NAME}{RESET}: ", end="", flush=True)
                prefix_done = True
            txt = ev.get("text") or ev.get("data") or ""
            print(txt, end="", flush=True)
            final_text += txt
        elif t == "tool":
            if sp:
                sp.stop()
                sp = None
                print(f"{DIM}  ( {NAME} used {ev['name']} ){RESET}" if not prefix_done else
                      f"\n{DIM}  ( {NAME} used {ev['name']} ){RESET}", flush=True)
            sp = Spinner(f"running {ev['name']}: {short_args(ev.get('args')) or 'go!'}")
            sp.start()
        elif t == "final":
            if sp:
                sp.stop()
                sp = None
            text = ev.get("text", "")
            if not prefix_done:
                print(f"{CYAN}{NAME}{RESET}: {text}", flush=True)
            else:
                print(flush=True)
            if text and not final_text.strip().endswith(text.strip()):
                final_text = text
            if TTY:
                print(f"{DIM}  done in {time.time()-started:.0f}s{RESET}", flush=True)
            return text
        elif t == "error":
            if sp:
                sp.stop()
                sp = None
            print(f"\r{RED}\u26a0 {ev.get('text','')}{RESET}", flush=True)
            return None
    if sp:
        sp.stop()
    print()
    return final_text or None


def banner(model):
    if TTY:
        print(f"{CYAN}  {NAME}{RESET} - {GREEN}your Qwen-powered terminal companion{RESET}")
    else:
        print(f"{NAME} - your Qwen-powered terminal companion")
    print(f"{DIM}  runs {MAGENTA}qwen3{RESET}{DIM} locally | brain: {model} | 100% offline{RESET}")
    print(f"{DIM}  abilities: files, commands, web search/fetch, browser + desktop, vision, clipboard{RESET}")
    print(f"{DIM}  /model <name> swap brain | /fast tiny quick brain | /clear | /exit{RESET}")
    print()


def main():
    model = app.DEFAULT_MODEL
    single = [a for a in sys.argv[1:] if not a.startswith("--")]
    idx = sys.argv.index("--model") if "--model" in sys.argv else -1
    if idx != -1 and idx + 1 < len(sys.argv):
        model = sys.argv[idx + 1]

    if single:
        run([{"role": "user", "content": " ".join(single)}], model)
        return

    history = []
    banner(model)
    while True:
        try:
            user = input(f"{GREEN}you> {RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user:
            continue
        low = user.lower()
        if low in ("/exit", "/quit", "exit", "quit"):
            print(f"{DIM}  (￣‿￣) {NAME} waves goodbye. see you soon.{RESET}")
            break
        if low == "/clear":
            history = []
            print(f"{DIM}  (￣‿￣) memory cleared - {NAME} starts fresh{RESET}")
            continue
        if low == "/fast":
            if model.startswith("qwen2.5:1.5b"):
                print(f"{DIM}  already on the fast brain.{RESET}")
                continue
            model = "qwen2.5:1.5b"
            print(f"{YELLOW}  fast mode -> {model} (tiny + quick). /model qwen3:4b to go back{RESET}")
            continue
        if low.startswith("/model"):
            parts = user.split()
            if len(parts) == 2:
                model = parts[1]
                print(f"{YELLOW}  brain -> {model}{RESET}")
            else:
                print(f"{YELLOW}  current brain: {model}{RESET}")
            continue

        history.append({"role": "user", "content": user})
        window = history[-8:]
        ans = run(window, model)
        if ans is not None:
            history.append({"role": "assistant", "content": ans})


if __name__ == "__main__":
    main()