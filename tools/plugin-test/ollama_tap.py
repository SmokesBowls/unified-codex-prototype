# Logging pass-through proxy in front of Ollama: records what each plugin sends. Usage: ollama_tap.py PORT LOGFILE
import http.client, http.server, json, sys, time, threading
PORT, LOG = int(sys.argv[1]), sys.argv[2]
UPSTREAM = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--upstream=")), "11434"))
FIX_HEADERS = "--allow-openrouter-headers" in sys.argv
lock = threading.Lock()
def summary(path, body):
    try: d = json.loads(body)
    except Exception: return {"raw_bytes": len(body)}
    msgs = d.get("messages") or []
    chars = sum(len(m.get("content") or "") if isinstance(m.get("content"), str) else len(json.dumps(m.get("content"))) for m in msgs) + len(d.get("prompt") or "") + len(d.get("system") or "")
    return {"model": d.get("model"), "options": d.get("options"), "temperature": d.get("temperature"), "max_tokens": d.get("max_tokens") or d.get("num_predict"),
            "stream": d.get("stream"), "think": d.get("think"), "n_messages": len(msgs), "input_chars": chars, "tools": len(d.get("tools") or []),
            "keys": sorted(d.keys())}
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def handle_any(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else b""
        t = time.time(); c = http.client.HTTPConnection("127.0.0.1", UPSTREAM, timeout=900)
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection")}
        c.request(self.command, self.path, body, hdr); r = c.getresponse()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() == "access-control-allow-headers" and FIX_HEADERS: v += ",HTTP-Referer,X-Title"  # shim: Ollama rejects these OpenRouter headers
            if k.lower() not in ("transfer-encoding", "content-length", "connection"): self.send_header(k, v)
        if r.status in (204, 304) or self.command == "HEAD":  # no body allowed
            r.read(); self.send_header("Content-Length", "0"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True; return
        self.send_header("Transfer-Encoding", "chunked"); self.send_header("Connection", "close"); self.end_headers()
        out = bytearray()
        while True:
            chunk = r.read1(65536)
            if not chunk: break
            out += chunk; self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk)); self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n"); self.close_connection = True
        rec = {"t": round(t, 1), "method": self.command, "path": self.path, "status": r.status, "seconds": round(time.time() - t, 1), "agent": self.headers.get("User-Agent", "")[:60]}
        if body: rec["request"] = summary(self.path, body)
        try:  # prompt_eval_count reveals whether input was cut to the context
            last = [l for l in bytes(out).decode("utf-8", "replace").strip().splitlines() if l.strip()][-1]
            j = json.loads(last[6:] if last.startswith("data: ") else last)
            u = j.get("usage") or {}
            rec["prompt_eval_count"] = j.get("prompt_eval_count", u.get("prompt_tokens")); rec["eval_count"] = j.get("eval_count", u.get("completion_tokens"))
        except Exception: pass
        if self.path.startswith(("/api/chat", "/api/generate", "/v1/chat")):
            with open(LOG + ".bodies", "ab") as f: f.write(json.dumps({"t": rec["t"], "path": self.path}).encode() + b"\n" + body + b"\n")
        with lock, open(LOG, "a") as f: f.write(json.dumps(rec) + "\n")
    do_GET = do_POST = do_DELETE = do_PUT = do_OPTIONS = do_HEAD = handle_any
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
