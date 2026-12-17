#!/usr/bin/env python3
"""AgentB Hands HTTPS relay v2 (stdlib only).

Deploy on Render/Railway/Fly free tier. The platform terminates HTTPS with a
publicly trusted certificate, so a controller AI can call this relay through
a secure connector with a fixed API key header. The phone polls OUTBOUND
(no inbound port, no PC, no Tailscale needed for this route).

Env vars (set in the hosting dashboard, never in chat):
  RELAY_API_KEY      long key the controller sends as header X-API-Key
  RELAY_DEVICE_TOKEN long token the phone sends as header X-Device-Token
  PORT               provided by the platform (default 8787)

Endpoints:
  GET  /health        -> {"ok":true,"phone_seen_s":...}
  POST /cmd           header X-API-Key, body {"action":"ping",...}
                      queues the command, waits up to 30s for phone result
  POST /phone/poll    header X-Device-Token, body {"device_id":"..."}
                      long-polls up to 25s, returns {"cmd":{...,"_id":..}}
                      or {"cmd":null}
  POST /phone/result  header X-Device-Token,
                      body {"id":"...","result":{...}}

The relay executes nothing itself; it only queues JSON between the
controller and the phone. Action allowlist lives in the Android app.
"""
import hmac
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_KEY = os.environ.get("RELAY_API_KEY", "")
DEVICE_TOKEN = os.environ.get("RELAY_DEVICE_TOKEN", "")
PORT = int(os.environ.get("PORT", "8787"))

cond = threading.Condition()
queue = []          # list of (cmd_id, command_dict)
results = {}        # cmd_id -> result_dict
phone_last_seen = 0.0


def authed(given, expected):
    return bool(expected) and bool(given) and hmac.compare_digest(given, expected)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n < 0 or n > 262144:
            return None
        raw = self.rfile.read(n) if n else b"{}"
        try:
            return json.loads(raw or b"{}")
        except Exception:
            return None

    def do_GET(self):
        if self.path.rstrip("/") in ("/health", ""):
            seen = int(time.time() - phone_last_seen) if phone_last_seen else None
            self._send(200, {"ok": True, "phone_seen_s": seen})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        global phone_last_seen
        path = self.path.rstrip("/")
        body = self._body()
        if body is None:
            return self._send(400, {"ok": False, "error": "bad json"})

        if path == "/cmd":
            if not authed(self.headers.get("X-API-Key", ""), API_KEY):
                return self._send(401, {"ok": False, "error": "bad api key"})
            if not isinstance(body, dict) or not body.get("action"):
                return self._send(400, {"ok": False, "error": "action required"})
            cmd_id = uuid.uuid4().hex
            with cond:
                queue.append((cmd_id, body))
                cond.notify_all()
                deadline = time.time() + 30
                while cmd_id not in results and time.time() < deadline:
                    cond.wait(timeout=max(0.1, deadline - time.time()))
                result = results.pop(cmd_id, None)
            if result is None:
                return self._send(504, {"ok": False,
                                        "error": "phone timeout (app Server ON hai? relay URL sahi hai?)"})
            return self._send(200, result)

        if path in ("/phone/poll", "/phone/result"):
            if not authed(self.headers.get("X-Device-Token", ""), DEVICE_TOKEN):
                return self._send(401, {"ok": False, "error": "bad device token"})
            phone_last_seen = time.time()
            if path == "/phone/result":
                with cond:
                    results[str(body.get("id", ""))] = body.get("result") or {}
                    cond.notify_all()
                return self._send(200, {"ok": True})
            # long-poll for next command
            with cond:
                deadline = time.time() + 25
                while not queue and time.time() < deadline:
                    cond.wait(timeout=max(0.1, deadline - time.time()))
                if queue:
                    cmd_id, cmd = queue.pop(0)
                    out = dict(cmd)
                    out["_id"] = cmd_id
                    return self._send(200, {"ok": True, "cmd": out})
            return self._send(200, {"ok": True, "cmd": None})

        return self._send(404, {"ok": False, "error": "not found"})


if __name__ == "__main__":
    if not API_KEY or not DEVICE_TOKEN:
        print("WARNING: RELAY_API_KEY / RELAY_DEVICE_TOKEN env not set; "
              "all authed endpoints will 401 until set.")
    print(f"relay_https listening on 0.0.0.0:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
