"""Patram 1.5 from its open weights behind the same kind of address as the hosted API, for this machine only.

So the scripts of Tracks 1, 2 and 3 run on the open weights without a change: they get --base-url http://127.0.0.1:8377/v1

  python kaggle/open_weights_server.py            # loads the model on the GPUs (float16)
  python kaggle/open_weights_server.py --fake     # no model: answers "null", to test the way there and back
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
NAME = "bharatgenai/Patram1.5-7B"


def unpack(messages: list) -> list:
    """OpenAI messages -> messages of the chat template, with the pictures opened."""
    from PIL import Image

    out = []
    for m in messages:
        parts = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        new = []
        for p in parts:
            if p["type"] == "image_url":
                data = base64.b64decode(p["image_url"]["url"].split(",", 1)[1])
                new.append({"type": "image", "image": Image.open(io.BytesIO(data)).convert("RGB")})
            else:
                new.append({"type": "text", "text": p["text"]})
        out.append({"role": m["role"], "content": new})
    return out


def loader(fake: bool):
    if fake:
        return lambda messages, n: ("null", 1)
    from patram_orch.reader import PatramHF

    r = PatramHF()

    def answer(messages, n):
        x = r.processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt").to(r.model.device)
        with r.torch.inference_mode():
            out = r.model.generate(**x, max_new_tokens=n, do_sample=False, eos_token_id=r.stop_ids)
        new = out[0][x["input_ids"].shape[-1]:]
        return r.processor.decode(new, skip_special_tokens=True), len(new)
    return answer


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8377)
    ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    answer, one = loader(a.fake), threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.reply(200, {"object": "list", "data": [{"id": NAME, "object": "model", "created": 0, "owned_by": "bharatgenai"}]})

        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            n = q.get("max_tokens") or 1536
            try:
                with one:  # one question at a time on the GPUs
                    text, made = answer(unpack(q["messages"]), n)
            except Exception as e:  # noqa: BLE001 - reported to the caller; 400 so that the client does not ask again
                return self.reply(400, {"error": {"message": f"{type(e).__name__}: {str(e)[:300]}"}})
            self.reply(200, {"id": "local", "object": "chat.completion", "created": int(time.time()), "model": NAME,
                             "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "length" if made >= n else "stop"}],
                             "usage": {"prompt_tokens": 0, "completion_tokens": made, "total_tokens": made}})

        def log_message(self, *_):
            pass

    print("ready", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()  # not reachable from other machines


if __name__ == "__main__":
    main()
