import io, json, os, sys, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import pytest
import llm_providers as lp

KEY = "SECRET-KEY-123"


class FakeResp:
    def __init__(self, obj): self.b = json.dumps(obj).encode()
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False


def capture(monkeypatch, obj=None, error=None):
    seen = {}
    def fake_urlopen(req, timeout=None):
        seen["url"], seen["headers"] = req.full_url, {k.lower(): v for k, v in req.header_items()}
        seen["body"] = json.loads(req.data) if req.data else None
        if error:
            raise error
        return FakeResp(obj)
    monkeypatch.setattr(lp.urllib.request, "urlopen", fake_urlopen)
    return seen


def test_load_env_parses_and_does_not_override(tmp_path):
    f = tmp_path / ".env"
    f.write_text('# c\nGEMINI_API_KEY="abc"\nLLM_PROVIDER=gemini\nEXISTING=new\n', encoding="utf-8")
    env = {"EXISTING": "old"}
    lp.load_env(str(f), env)
    assert env == {"EXISTING": "old", "GEMINI_API_KEY": "abc", "LLM_PROVIDER": "gemini"}


def test_load_env_reads_utf16_file_made_by_powershell(tmp_path):
    f = tmp_path / ".env"
    f.write_bytes("GEMINI_API_KEY=abc\r\nGEMINI_MODEL=m1\r\n".encode("utf-16"))
    env = {}
    lp.load_env(str(f), env)
    assert env == {"GEMINI_API_KEY": "abc", "GEMINI_MODEL": "m1"}


def test_check_env_never_prints_values(tmp_path):
    f = tmp_path / ".env"
    f.write_text("GEMINI_API_KEY=SUPERSECRET\n", encoding="utf-8")
    out = "\n".join(lp.check_env(str(f), {}))
    assert "SUPERSECRET" not in out and "présent (11 caractères)" in out and "GEMINI_MODEL" in out


def test_list_models_needs_only_the_key_and_generate_needs_model(monkeypatch):
    capture(monkeypatch, {"models": []})
    assert lp.GeminiProvider(KEY, None).list_models() == []
    with pytest.raises(lp.LLMError, match="GEMINI_MODEL"):
        lp.GeminiProvider(KEY, None).generate("s", [{"role": "user", "content": "q"}])


def test_gemini_request_shape_and_key_in_header_only(monkeypatch):
    seen = capture(monkeypatch, {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]})
    out = lp.GeminiProvider(KEY, "some-model").generate("SYS", [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "yo"}])
    assert out == "Hello"
    assert KEY not in seen["url"] and seen["headers"]["x-goog-api-key"] == KEY
    assert seen["url"].endswith("/models/some-model:generateContent")
    assert seen["body"]["system_instruction"]["parts"][0]["text"] == "SYS"
    assert [c["role"] for c in seen["body"]["contents"]] == ["user", "model"]


def test_gemini_429_message_has_no_key(monkeypatch):
    body = io.BytesIO(json.dumps({"error": {"message": f"quota for {KEY}"}}).encode())
    capture(monkeypatch, error=urllib.error.HTTPError("u", 429, "x", {}, body))
    with pytest.raises(lp.LLMError) as e:
        lp.GeminiProvider(KEY, "m").generate("s", [{"role": "user", "content": "q"}])
    assert "Quota" in str(e.value) and KEY not in str(e.value)


def test_gemini_blocked_and_empty(monkeypatch):
    capture(monkeypatch, {"promptFeedback": {"blockReason": "SAFETY"}})
    with pytest.raises(lp.LLMError, match="bloquée"):
        lp.GeminiProvider(KEY, "m").generate("s", [{"role": "user", "content": "q"}])
    capture(monkeypatch, {"candidates": [{"finishReason": "MAX_TOKENS"}]})
    with pytest.raises(lp.LLMError, match="vide"):
        lp.GeminiProvider(KEY, "m").generate("s", [{"role": "user", "content": "q"}])


def test_list_models_filters_generate_content(monkeypatch):
    capture(monkeypatch, {"models": [{"name": "models/a", "supportedGenerationMethods": ["generateContent"]},
                                     {"name": "models/emb", "supportedGenerationMethods": ["embedContent"]}]})
    assert lp.GeminiProvider(KEY, "m").list_models() == ["a"]


def test_ollama_payload_and_parse(monkeypatch):
    seen = capture(monkeypatch, {"message": {"content": " salut "}})
    out = lp.OllamaProvider("qwen2.5:3b").generate("SYS", [{"role": "user", "content": "q"}])
    assert out == "salut" and seen["url"].endswith("/api/chat")
    assert seen["body"]["messages"][0] == {"role": "system", "content": "SYS"} and seen["body"]["stream"] is False


def test_chain_falls_back_to_second():
    class Bad:
        name = "bad"
        def generate(self, *a, **k): raise lp.LLMError("quota")
    chain = lp.ChainProvider([Bad(), lp.FakeProvider("local answer")])
    assert chain.generate("s", []) == "local answer" and chain.last_used == "fake"


def test_chain_reports_all_errors():
    class Bad:
        name = "bad"
        def generate(self, *a, **k): raise lp.LLMError("boom")
    with pytest.raises(lp.LLMError, match="bad: boom"):
        lp.ChainProvider([Bad()]).generate("s", [])


def test_get_provider_config_errors_and_fallback():
    with pytest.raises(lp.LLMError, match="GEMINI_MODEL"):
        lp.get_provider({"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "k"})
    with pytest.raises(lp.LLMError, match="GEMINI_API_KEY"):
        lp.get_provider({"LLM_PROVIDER": "gemini", "GEMINI_MODEL": "m"})
    with pytest.raises(lp.LLMError, match="inconnu"):
        lp.get_provider({"LLM_PROVIDER": "nope"})
    p = lp.get_provider({"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "k", "GEMINI_MODEL": "m",
                         "LLM_FALLBACK": "ollama", "OLLAMA_MODEL": "q"})
    assert p.name == "gemini+ollama"
