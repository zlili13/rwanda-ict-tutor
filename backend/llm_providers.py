"""Fournisseurs de modèles : Gemini (cloud), Ollama (local), faux modèle (tests), et repli automatique.

Aucune dépendance externe (urllib). La clé API n'est jamais mise dans l'URL ni dans les messages d'erreur.
Configuration dans .env :
    GEMINI_API_KEY=...        GEMINI_MODEL=...   (nom exact : voir  python backend/llm_providers.py --list-models)
    LLM_PROVIDER=gemini|ollama|fake     LLM_FALLBACK=ollama (optionnel)
    OLLAMA_MODEL=qwen2.5:3b   OLLAMA_HOST=http://localhost:11434
"""
import json, os, sys, urllib.error, urllib.request

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


class LLMError(RuntimeError):
    """Erreur lisible par l'utilisateur (jamais de clé dedans)."""


def load_env(path=".env", environ=None):
    """Lit un fichier .env minimal (CLE=valeur). Ne remplace pas une variable déjà définie."""
    environ = os.environ if environ is None else environ
    loaded = []
    if not os.path.exists(path):
        return loaded
    raw = open(path, "rb").read()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    for line in raw.decode(enc).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in environ:
            environ[k] = v
            loaded.append(k)
    return loaded


class FakeProvider:
    name = "fake"

    def __init__(self, reply="OK", fn=None):
        self.reply, self.fn, self.calls = reply, fn, []

    def generate(self, system, messages, max_tokens=700, temperature=0.3):
        self.calls.append({"system": system, "messages": messages})
        return self.fn(system, messages) if self.fn else self.reply


def _http_json(url, payload=None, headers=None, timeout=60, secret=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})},
                                 method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        if secret:
            msg = msg.replace(secret, "***")
        raise LLMError(_http_hint(e.code) + (f" Détail : {msg[:250]}" if msg else "")) from None
    except urllib.error.URLError as e:
        raise LLMError(f"Connexion impossible ({e.reason}). Vérifie Internet ou le serveur local.") from None
    except TimeoutError:
        raise LLMError("Le modèle a mis trop de temps à répondre.") from None


def _http_hint(code):
    return {400: "Requête refusée (400) : clé ou nom de modèle invalide ?",
            401: "Clé API refusée (401).",
            403: "Accès refusé (403) : clé sans droit, ou pays/offre non éligible.",
            404: "Modèle introuvable (404) : vérifie GEMINI_MODEL avec --list-models.",
            429: "Quota atteint (429) : attends un peu ou passe sur le modèle local.",
            }.get(code, f"Erreur du service ({code}).")


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key, model, timeout=60):
        if not api_key:
            raise LLMError("GEMINI_API_KEY est absente de .env (voir  python backend/llm_providers.py --check-env).")
        self.api_key, self.model, self.timeout = api_key, model, timeout

    def _headers(self):
        return {"x-goog-api-key": self.api_key}

    def generate(self, system, messages, max_tokens=700, temperature=0.3):
        if not self.model:
            raise LLMError("GEMINI_MODEL est absent de .env : choisis un nom avec  --list-models.")
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [{"text": m["content"]}]} for m in messages],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }
        data = _http_json(f"{GEMINI_BASE}/models/{self.model}:generateContent", payload,
                          self._headers(), self.timeout, secret=self.api_key)
        block = (data.get("promptFeedback") or {}).get("blockReason")
        if block:
            raise LLMError(f"Question bloquée par le filtre du fournisseur ({block}).")
        cands = data.get("candidates") or []
        parts = (cands[0].get("content") or {}).get("parts", []) if cands else []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise LLMError("Réponse vide du modèle" + (f" ({cands[0].get('finishReason')})." if cands else "."))
        return text

    def list_models(self):
        data = _http_json(f"{GEMINI_BASE}/models?pageSize=100", headers=self._headers(),
                          timeout=self.timeout, secret=self.api_key)
        return sorted(m["name"].split("/")[-1] for m in data.get("models", [])
                      if "generateContent" in m.get("supportedGenerationMethods", []))


class OllamaProvider:
    name = "ollama"

    def __init__(self, model, host="http://localhost:11434", timeout=180):
        if not model:
            raise LLMError("OLLAMA_MODEL est requis (ex. qwen2.5:3b).")
        self.model, self.host, self.timeout = model, host.rstrip("/"), timeout

    def generate(self, system, messages, max_tokens=700, temperature=0.3):
        payload = {"model": self.model, "stream": False,
                   "messages": [{"role": "system", "content": system}] + list(messages),
                   "options": {"temperature": temperature, "num_predict": max_tokens}}
        data = _http_json(f"{self.host}/api/chat", payload, timeout=self.timeout)
        text = (data.get("message") or {}).get("content", "").strip()
        if not text:
            raise LLMError("Réponse vide du modèle local.")
        return text


class ChainProvider:
    """Essaie les fournisseurs dans l'ordre (risque R12 : quota dépassé ou panne du cloud)."""

    def __init__(self, providers):
        self.providers, self.last_used = providers, None
        self.name = "+".join(p.name for p in providers)

    def generate(self, *a, **kw):
        errors = []
        for p in self.providers:
            try:
                out = p.generate(*a, **kw)
                self.last_used = p.name
                return out
            except LLMError as e:
                errors.append(f"{p.name}: {e}")
        raise LLMError(" | ".join(errors))


def _build(name, env):
    if name == "gemini":
        if not env.get("GEMINI_MODEL"):
            raise LLMError("GEMINI_MODEL est absent de .env : choisis un nom avec  --list-models.")
        return GeminiProvider(env.get("GEMINI_API_KEY"), env.get("GEMINI_MODEL"))
    if name == "ollama":
        return OllamaProvider(env.get("OLLAMA_MODEL"), env.get("OLLAMA_HOST", "http://localhost:11434"))
    if name == "fake":
        return FakeProvider()
    raise LLMError(f"Fournisseur inconnu : {name!r} (gemini, ollama ou fake).")


def get_provider(env=None):
    env = os.environ if env is None else env
    primary = _build(env.get("LLM_PROVIDER", "gemini").lower(), env)
    fb = env.get("LLM_FALLBACK", "").lower()
    return ChainProvider([primary, _build(fb, env)]) if fb else primary


def check_env(path=".env", environ=None):
    environ = os.environ if environ is None else environ
    lines = [f"Fichier {path} : " + ("trouvé" if os.path.exists(path) else "INTROUVABLE (lance la commande depuis la racine du projet)")]
    loaded = load_env(path, environ)
    for k in ("GEMINI_API_KEY", "GEMINI_MODEL", "LLM_PROVIDER", "LLM_FALLBACK", "OLLAMA_MODEL"):
        v = environ.get(k, "")
        lines.append(f"  {k:15} " + (f"présent ({len(v)} caractères)" if v else "absent"))
    return lines


def main():
    args = sys.argv[1:]
    if "--check-env" in args:
        print("\n".join(check_env()))
        return
    load_env()
    try:
        if "--list-models" in args:
            p = GeminiProvider(os.environ.get("GEMINI_API_KEY"), os.environ.get("GEMINI_MODEL"))
            print("Modèles utilisables avec ta clé (generateContent) :")
            print("\n".join("  " + m for m in p.list_models()))
        elif "--ping" in args:
            p = get_provider()
            print(f"[{p.name}]", p.generate("Reply in one short sentence.", [{"role": "user", "content": "Say hello to a Rwandan student."}], max_tokens=60))
        else:
            print("Usage : python backend/llm_providers.py --check-env | --list-models | --ping")
    except LLMError as e:
        print("ERREUR :", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
