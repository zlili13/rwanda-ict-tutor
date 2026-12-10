"""Serveur minimal : sert la page web (dossier web/) et l'API POST /api/ask.

Aucune installation en plus : bibliothèque standard seulement.
Lancer depuis la racine du projet :  python backend\\server.py   puis ouvrir http://localhost:8000
Variables d'environnement : PORT (défaut 8000), HOST (défaut 127.0.0.1 ; 0.0.0.0 pour un hébergeur),
plus celles de .env (clé du modèle).
"""
import inspect, json, mimetypes, os, sys, threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
WEB = BACKEND.parent / "web"
sys.path.insert(0, str(BACKEND))

from llm_providers import LLMError, get_provider, load_env  # noqa: E402
from rag import Retriever, load_chunks                      # noqa: E402
from tutor import Tutor                                     # noqa: E402

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")

MAX_QUESTION = 500      # caractères
MAX_HISTORY = 10        # messages gardés
LANGS = {"en", "rw", "en_rw"}

load_env()
_tutor = Tutor(Retriever(load_chunks()), get_provider())
_params = set(inspect.signature(_tutor.ask).parameters)
_lock = threading.Semaphore(4)  # au plus 4 appels modèle en parallèle


def clean_history(raw):
    out = []
    for m in (raw or [])[-MAX_HISTORY:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            out.append({"role": m["role"], "content": m["content"][:2000]})
    return out


def run_ask(body):
    question = str(body.get("question", "")).strip()
    if not question:
        return 400, {"error": "empty_question"}
    if len(question) > MAX_QUESTION:
        return 400, {"error": "question_too_long", "max": MAX_QUESTION}
    lang = body.get("lang", "en")
    lang = lang if lang in LANGS else "en"
    try:
        hint = max(1, min(4, int(body.get("hint_level", 1))))
    except (TypeError, ValueError):
        hint = 1
    kwargs = {"language": lang, "hint_level": hint, "history": clean_history(body.get("history"))}
    kwargs = {k: v for k, v in kwargs.items() if k in _params}  # ne passe que ce que ask() accepte
    with _lock:
        reply = _tutor.ask(question, **kwargs)
    return 200, asdict(reply)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, ctype="application/json; charset=utf-8"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store" if ctype.startswith("application/json") else "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self._send(200, {"ok": True})
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        f = (WEB / name).resolve()
        if WEB.resolve() not in f.parents or not f.is_file():
            return self._send(404, {"error": "not_found"})
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith(("javascript", "json")):
            ctype += "; charset=utf-8"
        self._send(200, f.read_bytes(), ctype)

    def do_POST(self):
        if self.path.split("?")[0] != "/api/ask":
            return self._send(404, {"error": "not_found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 50_000:
                return self._send(413, {"error": "too_large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            code, payload = run_ask(body)
        except json.JSONDecodeError:
            code, payload = 400, {"error": "bad_json"}
        except LLMError as e:
            code, payload = 503, {"error": "model_unavailable", "detail": str(e)}
        except Exception as e:  # noqa: BLE001 - ne jamais faire tomber le serveur
            print("ERREUR serveur :", repr(e), file=sys.stderr)
            code, payload = 500, {"error": "server_error"}
        self._send(code, payload)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))
    print(f"Tuteur prêt : http://{host if host != '0.0.0.0' else 'localhost'}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
