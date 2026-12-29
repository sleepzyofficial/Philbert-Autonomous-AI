"""Web-based user interface for Project Philbert.

Serves a browser chat interface on localhost so you can communicate with
Philbert without using the command line. Runs on top of the existing
Philbert orchestrator and keeps it alive across requests.
"""

from __future__ import annotations

import html
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from .philbert import Philbert

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Philbert</title>
<style>
  * { box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; background: #f5f7fa; color: #1f2937; }
  .container { max-width: 700px; margin: 0 auto; padding: 24px; }
  header { display: flex; align-items: center; gap: 12px; margin-bottom: 24px; }
  h1 { font-size: 1.5rem; margin: 0; letter-spacing: -0.5px; }
  .badge { font-size: 0.75rem; padding: 2px 8px; border-radius: 10px; background: #e5e7eb; color: #374151; }
  .card { background: white; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); padding: 20px; margin-bottom: 16px; border: 1px solid #e5e7eb; }
  .row { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin-bottom: 12px; }
  .status-item { display: flex; flex-direction: column; gap: 4px; }
  .status-label { font-size: 0.75rem; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; }
  .status-value { font-size: 0.95rem; font-weight: 600; }
  .status-value.on { color: #059669; } .status-value.off { color: #dc2626; }
  .actions { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
  button { padding: 8px 14px; border-radius: 8px; border: 1px solid #d1d5db; background: white; color: #1f2937; font-size: 0.9rem; cursor: pointer; }
  button:hover { background: #f3f4f6; }
  button.primary { background: #2563eb; color: white; border-color: #2563eb; }
  button.primary:hover { background: #1d4ed8; }
  button.danger { background: #dc2626; color: white; border-color: #dc2626; }
  button.danger:hover { background: #b91c1c; }
  button:disabled { opacity: 0.5; cursor: not-allowed; }
  label { font-size: 0.8rem; color: #6b7280; }
  input[type="text"], input[type="number"], textarea { width: 100%; padding: 8px 10px; border: 1px solid #d1d5db; border-radius: 8px; font-size: 0.95rem; margin-top: 4px; }
  input:focus, textarea:focus { outline: none; border-color: #2563eb; }
  .log { background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: 12px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.85rem; height: 260px; overflow-y: auto; border: 1px solid #1e293b; }
  .log-entry { margin-bottom: 8px; padding-bottom: 8px; border-bottom: 1px solid #1e293b; }
  .log-entry:last-child { border-bottom: none; margin-bottom: 0; }
  .log-ts { color: #64748b; font-size: 0.75rem; }
  .log-msg { margin-top: 2px; }
  .notify { color: #38bdf8; }
  .reply { color: #fbbf24; font-weight: 500; }
  .goal { color: #a78bfa; }
  .err { color: #f87171; }
  .ok { color: #4ade80; }
  .empty { color: #64748b; font-style: italic; }
  .hint { font-size: 0.8rem; color: #6b7280; margin-top: 4px; }
</style>
</head>
<body>
<div class="container">
  <header>
    <div class="badge">Project Philbert</div>
    <h1>Philbert</h1>
    <span id="statusBadge" class="badge">stopped</span>
  </header>

  <div class="card">
    <div class="row" id="statusGrid">
      <div class="status-item"><div class="status-label">system</div><div class="status-value off" id="sysStatus">off</div></div>
      <div class="status-item"><div class="status-label">reasoning</div><div class="status-value off" id="reasoningStatus">off</div></div>
      <div class="status-item"><div class="status-label">executor</div><div class="status-value off" id="executorStatus">off</div></div>
      <div class="status-item"><div class="status-label">resources</div><div class="status-value off" id="resourceStatus">off</div></div>
    </div>
    <div class="actions">
      <button class="primary" id="btnStart">Start</button>
      <button class="danger" id="btnStop">Stop</button>
      <button id="btnRefresh">Refresh</button>
    </div>
  </div>

  <div class="card">
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:12px;">
      <label style="margin:0;">Send a message</label>
      <input type="text" id="msgInput" placeholder="Type a message to Philbert">
      <button class="primary" id="btnSend">Send</button>
    </div>
    <div class="hint">Sent messages appear in Philbert's notification log.</div>
  </div>

  <div class="card">
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:12px;">
      <label style="margin:0;">Add a goal</label>
      <input type="text" id="goalInput" placeholder="Goal title">
      <input type="number" id="goalPriority" placeholder="0.5" step="0.1" min="0" max="1" style="width:70px;">
      <button class="primary" id="btnGoal">Add Goal</button>
    </div>
    <div class="hint">Goals go into Philbert's queue and are processed by the reasoning loop.</div>
  </div>

  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <strong>Notifications</strong>
      <span id="notifyCount" class="badge">0</span>
    </div>
    <div class="log" id="log">No notifications yet.</div>
  </div>
</div>

<script>
const els = {
  sysStatus: document.getElementById('sysStatus'),
  reasoningStatus: document.getElementById('reasoningStatus'),
  executorStatus: document.getElementById('executorStatus'),
  resourceStatus: document.getElementById('resourceStatus'),
  statusBadge: document.getElementById('statusBadge'),
  btnStart: document.getElementById('btnStart'),
  btnStop: document.getElementById('btnStop'),
  btnRefresh: document.getElementById('btnRefresh'),
  btnSend: document.getElementById('btnSend'),
  msgInput: document.getElementById('msgInput'),
  btnGoal: document.getElementById('btnGoal'),
  goalInput: document.getElementById('goalInput'),
  goalPriority: document.getElementById('goalPriority'),
  log: document.getElementById('log'),
  notifyCount: document.getElementById('notifyCount'),
};

function setStatus(el, on) {
  el.textContent = on ? 'on' : 'off';
  el.className = 'status-value ' + (on ? 'on' : 'off');
}

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: 'same-origin', ...opts });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.json();
}

async function refresh() {
  try {
    const st = await api('/api/status');
    const on = st.running;
    els.statusBadge.textContent = on ? 'running' : 'stopped';
    els.statusBadge.className = 'badge ' + (on ? '' : '');
    setStatus(els.sysStatus, st.running);
    setStatus(els.reasoningStatus, st.reasoning);
    setStatus(els.executorStatus, st.executor);
    setStatus(els.resourceStatus, st.resource_monitor);
    els.btnStart.disabled = on;
    els.btnStop.disabled = !on;
  } catch (e) {
    console.error('status error', e);
  }
  try {
    const notifs = await api('/api/notifications');
    els.notifyCount.textContent = notifs.length;
    if (notifs.length === 0) {
      els.log.innerHTML = '<div class="log-entry empty">No notifications yet.</div>';
    } else {
      els.log.innerHTML = notifs.map(n => {
        const cls = n.startsWith('Philbert:') ? 'reply' : (n.includes('started') ? 'notify' : (n.includes('goal') ? 'goal' : ''));
        const escaped = n.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
        return '<div class="log-entry ' + cls + '"><div class="log-ts">' + new Date().toLocaleTimeString() + '</div><div class="log-msg">' + escaped + '</div></div>';
      }).join('');
    }
  } catch (e) {
    console.error('notify error', e);
  }
}

els.btnStart.onclick = () => api('/api/start', { method: 'POST' }).then(refresh);
els.btnStop.onclick = () => api('/api/stop', { method: 'POST' }).then(refresh);
els.btnRefresh.onclick = refresh;
els.msgInput.onkeypress = (e) => { if (e.key === 'Enter') els.btnSend.click(); };
els.btnSend.onclick = async () => {
  const m = els.msgInput.value.trim();
  if (!m) return;
  try {
    await api('/api/send', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({message: m}) });
    els.msgInput.value = '';
    setTimeout(refresh, 600);
  } catch (e) { alert('Send failed: ' + e); }
};
els.goalInput.onkeypress = (e) => { if (e.key === 'Enter') els.btnGoal.click(); };
els.btnGoal.onclick = async () => {
  const title = els.goalInput.value.trim();
  if (!title) return;
  const priority = parseFloat(els.goalPriority.value) || 0.5;
  try {
    await api('/api/goal', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({title: title, priority: priority}) });
    els.goalInput.value = '';
    setTimeout(refresh, 600);
  } catch (e) { alert('Goal failed: ' + e); }
};

refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>
"""


class _Handler(BaseHTTPRequestHandler):
    """HTTP request handler that forwards to the Philbert instance."""

    ui: "PhilbertUI"  # set by the server factory

    def log_message(self, fmt, *args):  # silence default stderr logging
        pass

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length else b""

    def do_GET(self):
        if self.path == "/":
            body = self.ui.html.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/status":
            p = self.ui.philbert
            self._send_json({
                "running": p.running,
                "reasoning": p.reasoning.is_running(),
                "executor": p.executor.is_running(),
                "resource_monitor": p.resource_monitor.is_running(),
                "recent_notifications": len(p.communication.recent()),
            })
        elif self.path == "/api/notifications":
            self._send_json(self.ui.philbert.communication.recent(limit=100))
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        try:
            data = json.loads(self._read_body() or b"{}")
        except Exception:
            data = {}
        p = self.ui.philbert

        if self.path == "/api/start":
            p.start()
            self._send_json({"ok": True, "running": p.running})
        elif self.path == "/api/stop":
            p.stop()
            self._send_json({"ok": True, "running": p.running})
        elif self.path == "/api/send":
            msg = data.get("message", "")
            p.communication.notify(f"You: {msg}")
            p.communication.respond(msg)
            self._send_json({"ok": True})
        elif self.path == "/api/goal":
            p.goal_manager.add_goal(data.get("title", "untitled"), priority=float(data.get("priority", 0.5)))
            self._send_json({"ok": True})
        else:
            self._send_json({"error": "not found"}, 404)


class PhilbertUI:
    """Starts Philbert and serves the web UI."""

    def __init__(self, philbert: Optional[Philbert] = None, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT):
        self.philbert = philbert or Philbert()
        self.host = host
        self.port = port
        self.html = HTML
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        # Keep Philbert alive so it can receive messages and process goals.
        self.philbert.start()

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self) -> None:
        if self._server is not None:
            return
        _Handler.ui = self
        self._server = ThreadingHTTPServer((self.host, self.port), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, name="philbert-ui", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        self.philbert.stop()

    def run_forever(self) -> None:
        self.start()
        try:
            while True:
                threading.Event().wait(3600)
        except KeyboardInterrupt:
            self.stop()


def main() -> None:
    ui = PhilbertUI()
    print(f"Philbert UI running at {ui.url}")
    ui.run_forever()


if __name__ == "__main__":
    main()
