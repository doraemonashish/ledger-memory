"""A tiny OpenAI-compatible chat-completions server for offline tests of the paid code
path: strict-schema requests, truncated outputs, refusals, context truncation, headers."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GOOD_READ = {"notes": [{"source": "s1:t0", "note": "works at a bakery"}],
             "answer": "The user works at a bakery in Pune.",
             "claims": [{"text": "The user works at a bakery.", "cites": ["s1:t0"]}],
             "abstain": False}


class FakeOpenAI:
    """behaviour: 'good' | 'length' (cut off when max_tokens < 1000) | 'refuse'.
    context: tokens the fake model can see (prompt_tokens is capped there)."""

    def __init__(self, behaviour: str = "good", context: int = 10**9) -> None:
        self.behaviour, self.context = behaviour, context
        self.requests: list[dict] = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(req)
                text = " ".join(m["content"] for m in req["messages"])
                ptoks = min(len(text) // 4, outer.context)
                finish, refusal = "stop", None
                if not req.get("response_format"):
                    content = "yes"
                elif outer.behaviour == "length" and req["max_tokens"] < 1000:
                    content, finish = '{"notes": [{"source": "s1:t0", "no', "length"
                elif outer.behaviour == "refuse":
                    content, refusal = None, "I can't help with that."
                else:
                    content = json.dumps(GOOD_READ)
                msg = {"role": "assistant", "content": content}
                if refusal:
                    msg["refusal"] = refusal
                body = json.dumps({
                    "id": "x", "object": "chat.completion", "created": 0, "model": req["model"],
                    "choices": [{"index": 0, "finish_reason": finish, "message": msg}],
                    "usage": {"prompt_tokens": ptoks, "completion_tokens": 20,
                              "total_tokens": ptoks + 20}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("x-ratelimit-limit-tokens", "200000")
                self.send_header("x-ratelimit-limit-requests", "500")
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
