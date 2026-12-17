#!/usr/bin/env python3
"""AgentB Hands PC controller — single file, Python stdlib only, no installs.
Fast path: one persistent keep-alive HTTP connection, TCP_NODELAY, no polling.
Usage:
  python AgentB-Hands-PC.py                 -> window (Tkinter) if available, else CLI
  python AgentB-Hands-PC.py --cli           -> interactive CLI
  python AgentB-Hands-PC.py ping|dump|shot|tap X Y|swipe X1 Y1 X2 Y2|type TEXT|find_tap TEXT|key back|launch PKG
Set phone:  --ip 192.168.1.5 --token XXX   (or env HANDS_IP / HANDS_TOKEN, or config file hands-config.json)
"""
import argparse, base64, http.client, json, os, socket, sys, time

CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hands-config.json")

class Hands:
    def __init__(self, ip, token, port=8765):
        self.ip, self.token, self.port = ip, token, port
        self.conn = None
    def _connect(self):
        self.conn = http.client.HTTPConnection(self.ip, self.port, timeout=10)
        self.conn.connect()
        self.conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    def cmd(self, **kw):
        body = json.dumps(kw).encode()
        for attempt in (1, 2):
            try:
                if self.conn is None: self._connect()
                t0 = time.perf_counter()
                self.conn.request("POST", "/cmd", body,
                    {"Content-Type": "application/json", "X-Hands-Token": self.token,
                     "Connection": "keep-alive"})
                r = self.conn.getresponse()
                data = r.read()
                ms = (time.perf_counter() - t0) * 1000
                out = json.loads(data or b"{}")
                out["_rtt_ms"] = round(ms, 1)
                return out
            except Exception:
                self.conn = None
                if attempt == 2: raise
    def ping(self): return self.cmd(action="ping")
    def dump(self): return self.cmd(action="dump", max=300)
    def tap(self, x, y): return self.cmd(action="tap", x=int(x), y=int(y))
    def swipe(self, x1, y1, x2, y2, d=250): return self.cmd(action="swipe", x1=int(x1), y1=int(y1), x2=int(x2), y2=int(y2), duration=int(d))
    def type(self, text): return self.cmd(action="type", text=text)
    def find_tap(self, q): return self.cmd(action="find_tap", query=q)
    def key(self, k): return self.cmd(action="key", code=k)
    def launch(self, pkg): return self.cmd(action="launch", package=pkg)
    def screenshot(self, path="phone-screen.jpg", scale=0.5, quality=55):
        r = self.cmd(action="screenshot", scale=scale, quality=quality)
        if r.get("ok"):
            with open(path, "wb") as f: f.write(base64.b64decode(r["jpeg_base64"]))
            r["saved"] = os.path.abspath(path)
            r.pop("jpeg_base64", None)
        return r
    def latency(self, n=20):
        times = []
        for _ in range(n):
            times.append(self.ping()["_rtt_ms"])
        times.sort()
        return {"min_ms": times[0], "median_ms": times[len(times)//2], "max_ms": times[-1], "n": n}

def load_cfg(args):
    cfg = {}
    if os.path.exists(CONFIG):
        try: cfg = json.load(open(CONFIG))
        except Exception: cfg = {}
    ip = args.ip or os.environ.get("HANDS_IP") or cfg.get("ip")
    token = args.token or os.environ.get("HANDS_TOKEN") or cfg.get("token")
    if not ip: ip = input("Phone IP (app mein dikhta hai): ").strip()
    if not token: token = input("Token (app se copy karke paste karo): ").strip()
    json.dump({"ip": ip, "token": token}, open(CONFIG, "w"))
    return ip, token

def cli(h):
    print("AgentB Hands CLI — commands: ping, info, dump, shot, tap X Y, swipe X1 Y1 X2 Y2,")
    print("type TEXT, find_tap TEXT, key back/home/recents, launch PKG, latency, quit")
    while True:
        try: line = input("hands> ").strip()
        except (EOFError, KeyboardInterrupt): break
        if not line: continue
        p = line.split()
        try:
            if p[0] == "quit": break
            elif p[0] == "ping": print(h.ping())
            elif p[0] == "info": print(h.cmd(action="info"))
            elif p[0] == "dump":
                d = h.dump(); tree = d.get("tree", {})
                print("package:", tree.get("package"), "rtt:", d.get("_rtt_ms"), "ms")
                for n in tree.get("nodes", []):
                    print(f"  ({n['x']},{n['y']}) {n.get('text') or n.get('desc') or ''}")
            elif p[0] == "shot": print(h.screenshot())
            elif p[0] == "tap": print(h.tap(p[1], p[2]))
            elif p[0] == "swipe": print(h.swipe(p[1], p[2], p[3], p[4]))
            elif p[0] == "type": print(h.type(line[5:]))
            elif p[0] == "find_tap": print(h.find_tap(line[9:]))
            elif p[0] == "key": print(h.key(p[1]))
            elif p[0] == "launch": print(h.launch(p[1]))
            elif p[0] == "latency": print(h.latency())
            else: print("unknown command")
        except Exception as e:
            print("ERROR:", e)

def gui(h):
    import tkinter as tk
    root = tk.Tk(); root.title("AgentB Hands — PC")
    status = tk.Label(root, text="Connect ho raha hai...", font=("Segoe UI", 11)); status.pack(padx=10, pady=6)
    img_label = tk.Label(root); img_label.pack()
    scale_map = {"sx": 1.0, "sy": 1.0}
    def refresh():
        try:
            r = h.screenshot("phone-screen.jpg", scale=0.4, quality=50)
            if r.get("ok"):
                img = tk.PhotoImage(file="phone-screen.jpg") if False else None
                # Tkinter can't read JPEG natively everywhere; show via PIL if present, else just status.
                try:
                    from PIL import Image, ImageTk
                    im = Image.open("phone-screen.jpg")
                    info = h.cmd(action="screen_size")
                    scale_map["sx"] = info["width"] / im.width
                    scale_map["sy"] = info["height"] / im.height
                    photo = ImageTk.PhotoImage(im)
                    img_label.config(image=photo); img_label.image = photo
                except ImportError:
                    status.config(text="Screenshot saved phone-screen.jpg (live view ke liye: pip install pillow)")
                status.config(text=f"Connected ✅  rtt {r.get('_rtt_ms')} ms — screen par click = tap")
            else:
                status.config(text="Error: " + str(r.get("error")))
        except Exception as e:
            status.config(text="Connect fail: " + str(e))
        root.after(1500, refresh)
    def on_click(e):
        h.tap(e.x * scale_map["sx"], e.y * scale_map["sy"])
    img_label.bind("<Button-1>", on_click)
    bar = tk.Frame(root); bar.pack(pady=6)
    for label, fn in [("Back", lambda: h.key("back")), ("Home", lambda: h.key("home")),
                      ("Recents", lambda: h.key("recents")), ("Refresh", refresh)]:
        tk.Button(bar, text=label, command=fn).pack(side="left", padx=4)
    entry = tk.Entry(root, width=40); entry.pack(pady=4)
    tk.Button(root, text="Type karo", command=lambda: h.type(entry.get())).pack(pady=4)
    refresh(); root.mainloop()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip"); ap.add_argument("--token"); ap.add_argument("--cli", action="store_true")
    ap.add_argument("rest", nargs="*")
    args = ap.parse_args()
    ip, token = load_cfg(args)
    h = Hands(ip, token)
    if args.rest:
        p = args.rest
        if p[0] == "ping": print(h.ping())
        elif p[0] == "dump": print(json.dumps(h.dump(), indent=1)[:4000])
        elif p[0] == "shot": print(h.screenshot())
        elif p[0] == "tap": print(h.tap(p[1], p[2]))
        elif p[0] == "swipe": print(h.swipe(p[1], p[2], p[3], p[4]))
        elif p[0] == "type": print(h.type(" ".join(p[1:])))
        elif p[0] == "find_tap": print(h.find_tap(" ".join(p[1:])))
        elif p[0] == "key": print(h.key(p[1]))
        elif p[0] == "launch": print(h.launch(p[1]))
        elif p[0] == "latency": print(h.latency())
        return
    if args.cli:
        cli(h); return
    try:
        gui(h)
    except Exception:
        cli(h)

if __name__ == "__main__":
    main()
