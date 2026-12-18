"""OgmaLab – passerelle MCP (Model Context Protocol) pour les assistants IA (Claude Desktop, etc.).

Ce petit programme est lancé par l'application de l'assistant (transport « stdio ») et relaie ses demandes vers
OgmaLab ouvert sur le même ordinateur (serveur local http://127.0.0.1:8000). Il n'a accès à rien par lui-même :
OgmaLab décide, projet par projet, si l'accès est activé et quelles catégories de données sont partagées.

Configuration (fournie par OgmaLab, Fichier › Assistant IA externe (MCP)) :
    OGMALAB_MCP_TOKEN   jeton d'accès affiché par OgmaLab (obligatoire)
    OGMALAB_URL         adresse du serveur local (par défaut http://127.0.0.1:8000)

Bibliothèque standard uniquement, pour pouvoir être livré comme petit exécutable indépendant.
"""
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

VERSION = "1.0.0"
PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
BASE = os.environ.get("OGMALAB_URL", "http://127.0.0.1:8000").rstrip("/")
TOKEN = os.environ.get("OGMALAB_MCP_TOKEN", "")
POLL_SECONDS = 5

NOT_RUNNING = ("OgmaLab n'est pas ouvert, ou l'accès des assistants IA n'est pas activé pour le projet ouvert "
               "(OgmaLab : Fichier › Assistant IA externe (MCP)). / OgmaLab is not open, or AI assistant access is "
               "not turned on for the open project (OgmaLab: File › External AI assistant (MCP)).")
FALLBACK_INSTRUCTIONS = ("Outils d'accès au projet OgmaLab ouvert sur l'ordinateur de l'utilisateur. / Tools to "
                         "access the OgmaLab project open on the user's computer.")
STATUS_TOOL = {
    "name": "ogmalab_status",
    "description": "Indique si OgmaLab est ouvert et si l'accès est activé. / Tells whether OgmaLab is open and "
                   "access is turned on.",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # jamais de proxy pour 127.0.0.1
_out_lock = threading.Lock()


def log(msg):
    print(f"[ogmalab-mcp] {msg}", file=sys.stderr, flush=True)


def send(obj):
    data = json.dumps(obj, ensure_ascii=False)
    with _out_lock:
        sys.stdout.write(data + "\n")
        sys.stdout.flush()


def http(method, path, payload=None, timeout=120):
    """Appel au serveur local d'OgmaLab ; renvoie (statut, corps JSON) ou (None, message) s'il est injoignable."""
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method,
                                 headers={"Content-Type": "application/json", "X-OgmaLab-Token": TOKEN})
    try:
        with _opener.open(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8") or "{}")
        except ValueError:
            return exc.code, {"message": str(exc)}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return None, {"message": str(exc)}


def fetch_tools():
    status, body = http("GET", "/api/mcp/tools", timeout=10)
    if status == 200:
        return body.get("tools", []), body.get("instructions", FALLBACK_INSTRUCTIONS), None
    return [STATUS_TOOL], FALLBACK_INSTRUCTIONS, (body.get("message") or NOT_RUNNING)


def call_tool(name, arguments):
    if name == "ogmalab_status":
        status, body = http("GET", "/api/mcp/tools", timeout=10)
        if status == 200:
            return (f"OgmaLab est ouvert (projet {body.get('project')}) : "
                    f"{len(body.get('tools', []))} outils disponibles. / OgmaLab is open."), False
        return body.get("message") or NOT_RUNNING, True
    status, body = http("POST", "/api/mcp/call", {"name": name, "arguments": arguments or {}})
    if status is None:
        return NOT_RUNNING, True
    if status != 200:
        return body.get("message") or f"HTTP {status}", True
    return body.get("content", ""), bool(body.get("isError"))


class Watcher(threading.Thread):
    """Prévient l'assistant quand la liste d'outils change (OgmaLab ouvert/fermé, permissions modifiées)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.last = None
        self.active = threading.Event()

    def digest(self):
        tools, _i, _e = fetch_tools()
        return hashlib.sha256(json.dumps(tools, sort_keys=True).encode("utf-8")).hexdigest()

    def run(self):
        while True:
            time.sleep(POLL_SECONDS)
            if not self.active.is_set():
                continue
            d = self.digest()
            if self.last is not None and d != self.last:
                send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})
            self.last = d


def handle(msg, watcher):
    method, mid = msg.get("method"), msg.get("id")
    params = msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        _tools, instructions, _err = fetch_tools()
        return {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                "capabilities": {"tools": {"listChanged": True}},
                "serverInfo": {"name": "ogmalab", "title": "OgmaLab", "version": VERSION},
                "instructions": instructions}
    if method == "notifications/initialized":
        watcher.active.set()
        return None
    if method == "ping":
        return {}
    if method == "tools/list":
        tools, _i, err = fetch_tools()
        watcher.last = hashlib.sha256(json.dumps(tools, sort_keys=True).encode("utf-8")).hexdigest()
        if err:
            log(err)
        return {"tools": tools}
    if method == "tools/call":
        text, is_error = call_tool(params.get("name", ""), params.get("arguments"))
        return {"content": [{"type": "text", "text": text}], "isError": is_error}
    if method in ("resources/list", "prompts/list"):
        return {method.split("/")[0]: []}
    if mid is None:                      # notification inconnue : rien à répondre
        return None
    raise LookupError(method)


def main():
    if not TOKEN:
        log("OGMALAB_MCP_TOKEN manquant : copiez la configuration affichée par OgmaLab. / OGMALAB_MCP_TOKEN missing.")
    watcher = Watcher()
    watcher.start()
    stdin = sys.stdin.buffer
    for raw in stdin:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        batch = msg if isinstance(msg, list) else [msg]
        for m in batch:
            mid = m.get("id")
            try:
                result = handle(m, watcher)
            except LookupError:
                if mid is not None:
                    send({"jsonrpc": "2.0", "id": mid,
                          "error": {"code": -32601, "message": f"Method not found: {m.get('method')}"}})
                continue
            if mid is not None and result is not None:
                send({"jsonrpc": "2.0", "id": mid, "result": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())
