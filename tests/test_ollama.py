"""The assistant with a local Ollama: tested against a fake Ollama server speaking the same API."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from predictlabel.advisor import advisor, llm

RECEIVED = []


class FakeOllama(BaseHTTPRequestHandler):
    models = ["nomic-embed-text:latest", "llama3.2:3b", "qwen2.5:7b"]

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/api/tags":
            body = json.dumps({"models": [{"name": m} for m in self.models]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        RECEIVED.append(req)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for word in ["Pour ", "corriger ", "le ", "contraste [1]."]:
            self.wfile.write((json.dumps({"message": {"content": word}, "done": False}) + "\n").encode())
            self.wfile.flush()
        self.wfile.write((json.dumps({"message": {"content": ""}, "done": True}) + "\n").encode())


@pytest.fixture
def ollama(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("PL_OLLAMA_URL", f"http://127.0.0.1:{server.server_address[1]}")
    monkeypatch.setenv("PL_LLM_PROVIDER", "auto")
    monkeypatch.delenv("PL_LLM_MODEL", raising=False)
    llm._cache["checked"] = 0.0
    RECEIVED.clear()
    yield server
    server.shutdown()
    llm._cache["checked"] = 0.0


def test_installed_chat_model_is_picked_automatically(ollama):
    assert llm.active_backend() == "ollama"
    assert llm.pick_ollama_model() == "qwen2.5:7b"  # preferred family, embedding model skipped


def test_configured_model_wins_when_installed(ollama, monkeypatch):
    monkeypatch.setenv("PL_LLM_MODEL", "llama3.2")
    assert llm.pick_ollama_model() == "llama3.2:3b"


def test_answer_is_streamed_with_sources_and_history(ollama):
    history = [{"role": "user", "content": "Bonjour"}, {"role": "assistant", "content": "Bonjour, que puis-je faire ?"}]
    events = list(advisor.chat_stream("Comment corriger le contraste ?", history))
    assert events[0]["type"] == "meta" and events[0]["mode"] == "llm:ollama" and events[0]["model"] == "qwen2.5:7b"
    assert events[0]["sources"][0]["criteria"] == ["1.4.3"]
    tokens = [e["text"] for e in events if e["type"] == "token"]
    assert len(tokens) == 4 and "".join(tokens) == "Pour corriger le contraste [1]."
    assert events[-1]["type"] == "done"
    sent = RECEIVED[-1]["messages"]
    assert sent[0]["role"] == "system"
    assert [m["role"] for m in sent[1:]] == ["user", "assistant", "user"]  # the conversation is kept
    assert "Sources" in sent[-1]["content"] and "1.4.3" in sent[-1]["content"]


def test_without_ollama_the_assistant_still_answers(monkeypatch):
    monkeypatch.setenv("PL_OLLAMA_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("PL_LLM_PROVIDER", "auto")
    llm._cache["checked"] = 0.0
    events = list(advisor.chat_stream("Comment corriger le contraste ?"))
    assert events[0]["mode"] == "extractive"
    assert "1.4.3" in "".join(e.get("text", "") for e in events)
    llm._cache["checked"] = 0.0


def test_chat_endpoint_streams_ndjson(ollama, tmp_path):
    from predictlabel.serving.api import create_app
    from predictlabel.serving.history import History

    class Stub:
        version = "stub"

    with TestClient(create_app(Stub(), history=History(tmp_path / "h.sqlite"))) as client:
        r = client.post("/advisor/chat", json={"question": "contraste ?", "history": []})
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
        events = [json.loads(line) for line in r.text.splitlines() if line]
        assert events[0]["type"] == "meta" and events[-1]["type"] == "done"
        assert client.get("/advisor/status").json()["model"] == "qwen2.5:7b"
        guide = client.get("/guide/criteria").json()
        assert len(guide) == 50 and sum(g["measured"] for g in guide) >= 15
        assert all(g["what"] and g["why"] and g["hint"] for g in guide)
