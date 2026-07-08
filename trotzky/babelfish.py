"""Babelfish — the translation proxy at the heart of Trotzky.

Claude Code speaks the Anthropic Messages API (POST /v1/messages, SSE events).
QuiteQue speaks the OpenAI Chat Completions API (POST /v1/chat/completions,
chat.completion.chunk stream). Babelfish sits in between and translates both
directions on the fly, including tool calls. Claude Code never notices.

Trotzky stays deliberately dumb: no token counting, no routing, no compression.
Suffixes like ":cc" (Claw Compactor) and ":forge" (Forge) are part of the model
string and passed through untouched — the backend does the heavy lifting.
"""

import json
import os
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from trotzky import config as cfgmod
from trotzky import ui


# ── Anthropic → OpenAI ────────────────────────────────────────────────────────

def content_to_str(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    return str(content)


def messages_ant_to_oai(messages, system=None) -> list:
    """Map Anthropic messages/system (incl. tool_use/tool_result blocks) to OpenAI messages."""
    result = []
    if system:
        if isinstance(system, list):
            system = "\n".join(b.get("text", "") for b in system if b.get("type") == "text")
        result.append({"role": "system", "content": system})

    for msg in messages:
        role = msg["role"]
        content = msg["content"]

        if isinstance(content, str):
            result.append({"role": role, "content": content})
            continue

        text_blocks = [b for b in content if b.get("type") == "text"]
        tool_use_blocks = [b for b in content if b.get("type") == "tool_use"]
        tool_result_blocks = [b for b in content if b.get("type") == "tool_result"]

        if role == "assistant":
            if tool_use_blocks:
                tool_calls = [{
                    "id": tu["id"],
                    "type": "function",
                    "function": {
                        "name": tu["name"],
                        "arguments": json.dumps(tu.get("input", {})),
                    },
                } for tu in tool_use_blocks]
                out = {"role": "assistant", "tool_calls": tool_calls}
                if text_blocks:
                    out["content"] = content_to_str(text_blocks)
                result.append(out)
            else:
                result.append({"role": "assistant", "content": content_to_str(content)})

        elif role == "user":
            if tool_result_blocks:
                for tr in tool_result_blocks:
                    tr_content = tr.get("content", "")
                    if isinstance(tr_content, list):
                        tr_content = content_to_str(tr_content)
                    result.append({
                        "role": "tool",
                        "tool_call_id": tr["tool_use_id"],
                        "content": tr_content or "",
                    })
                if text_blocks:
                    result.append({"role": "user", "content": content_to_str(text_blocks)})
            else:
                result.append({"role": "user", "content": content_to_str(content)})

    return result


def tools_ant_to_oai(tools):
    if not tools:
        return None
    return [{
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t.get("description", ""),
            "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
        },
    } for t in tools]


# ── OpenAI → Anthropic (non-streaming) ────────────────────────────────────────

def oai_resp_to_ant(oai_resp: dict, model_name: str) -> dict:
    choice = oai_resp.get("choices", [{}])[0]
    message = choice.get("message", {})
    content = []

    text = message.get("content") or message.get("reasoning_content") or ""
    if text:
        content.append({"type": "text", "text": text})

    for tc in message.get("tool_calls") or []:
        try:
            inp = json.loads(tc["function"]["arguments"])
        except (json.JSONDecodeError, KeyError, TypeError):
            inp = {}
        content.append({
            "type": "tool_use",
            "id": tc.get("id", "call_" + uuid.uuid4().hex[:8]),
            "name": tc["function"]["name"],
            "input": inp,
        })

    usage = oai_resp.get("usage") or {}
    has_tool_calls = bool(message.get("tool_calls"))
    stop_reason = "tool_use" if (choice.get("finish_reason") == "tool_calls" or has_tool_calls) else "end_turn"

    return {
        "id": "msg_" + uuid.uuid4().hex[:24],
        "type": "message",
        "role": "assistant",
        "content": content,
        "model": model_name,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
        },
    }


# ── OpenAI → Anthropic (streaming) ────────────────────────────────────────────

class StreamTranslator:
    """Translates OpenAI chat.completion.chunk deltas into Anthropic SSE events."""

    def __init__(self, model_name: str):
        self.model = model_name
        self.msg_id = "msg_" + uuid.uuid4().hex[:24]
        self.text_started = False
        self.text_index = 0
        self.tool_buffers = {}  # oai tool index → {id, name, args, bidx}
        self.output_tokens = 0
        self.finished = False

    def _evt(self, name: str, data: dict) -> str:
        return f"event: {name}\ndata: {json.dumps(data)}\n\n"

    def start(self) -> str:
        return (
            self._evt("message_start", {
                "type": "message_start",
                "message": {
                    "id": self.msg_id, "type": "message", "role": "assistant",
                    "content": [], "model": self.model,
                    "stop_reason": None, "stop_sequence": None,
                    "usage": {"input_tokens": 0, "output_tokens": 0},
                },
            })
            + self._evt("ping", {"type": "ping"})
        )

    def chunk(self, data: dict) -> str:
        out = []
        choices = data.get("choices", [])

        if data.get("usage"):
            self.output_tokens = data["usage"].get("completion_tokens", self.output_tokens)

        if not choices:
            return ""

        choice = choices[0]
        delta = choice.get("delta", {})
        finish_reason = choice.get("finish_reason")

        # Text — some models (DeepSeek reasoning variants) emit via reasoning_content
        text = delta.get("content") or delta.get("reasoning_content") or ""
        if text:
            if not self.text_started:
                self.text_started = True
                out.append(self._evt("content_block_start", {
                    "type": "content_block_start", "index": self.text_index,
                    "content_block": {"type": "text", "text": ""},
                }))
            out.append(self._evt("content_block_delta", {
                "type": "content_block_delta", "index": self.text_index,
                "delta": {"type": "text_delta", "text": text},
            }))

        # Tool calls
        for tc in delta.get("tool_calls") or []:
            oai_idx = tc.get("index", 0)
            block_idx = (1 if self.text_started else 0) + oai_idx

            if oai_idx not in self.tool_buffers:
                tid = tc.get("id") or ("call_" + uuid.uuid4().hex[:8])
                tname = (tc.get("function") or {}).get("name") or ""
                self.tool_buffers[oai_idx] = {"id": tid, "name": tname, "args": "", "bidx": block_idx}
                out.append(self._evt("content_block_start", {
                    "type": "content_block_start", "index": block_idx,
                    "content_block": {"type": "tool_use", "id": tid, "name": tname, "input": {}},
                }))

            buf = self.tool_buffers[oai_idx]
            if tc.get("id"):
                buf["id"] = tc["id"]
            func = tc.get("function") or {}
            if func.get("name"):
                buf["name"] = func["name"]
            args_delta = func.get("arguments") or ""
            if args_delta:
                buf["args"] += args_delta
                out.append(self._evt("content_block_delta", {
                    "type": "content_block_delta", "index": buf["bidx"],
                    "delta": {"type": "input_json_delta", "partial_json": args_delta},
                }))

        if finish_reason in ("stop", "tool_calls", "length"):
            out.append(self.finish(finish_reason))

        return "".join(out)

    def finish(self, finish_reason: str = "stop") -> str:
        """Close all open blocks and emit message_delta/message_stop. Idempotent."""
        if self.finished:
            return ""
        self.finished = True
        out = []
        # Empty response fallback — model returned nothing (content filter / refusal)
        if not self.text_started and not self.tool_buffers:
            self.text_started = True
            out.append(self._evt("content_block_start", {
                "type": "content_block_start", "index": self.text_index,
                "content_block": {"type": "text", "text": ""},
            }))
            out.append(self._evt("content_block_delta", {
                "type": "content_block_delta", "index": self.text_index,
                "delta": {"type": "text_delta",
                          "text": "[Backend returned an empty response — possibly a content "
                                  "filter or refusal. Try rephrasing the request.]"},
            }))
        if self.text_started:
            out.append(self._evt("content_block_stop", {
                "type": "content_block_stop", "index": self.text_index,
            }))
        for buf in self.tool_buffers.values():
            out.append(self._evt("content_block_stop", {
                "type": "content_block_stop", "index": buf["bidx"],
            }))
        stop_reason = "tool_use" if (finish_reason == "tool_calls" or self.tool_buffers) else "end_turn"
        out.append(self._evt("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": self.output_tokens},
        }))
        out.append(self._evt("message_stop", {"type": "message_stop"}))
        return "".join(out)


# ── HTTP handler ──────────────────────────────────────────────────────────────

def resolve_model(cfg: dict, requested: str) -> str:
    """Pick the backend model string. Env beats request beats config.

    Claude Code sends its own model names ("claude-…") — those get replaced by
    the configured model. Anything else (e.g. "120:forge:cc" injected via
    ANTHROPIC_MODEL) is passed through to the backend untouched.
    """
    env = os.environ.get("TROTZKY_MODEL")
    if env:
        return env
    if requested and not requested.startswith("claude"):
        return requested
    return cfg.get("model") or "auto"


class BabelfishHandler(BaseHTTPRequestHandler):
    cfg: dict = {}
    quiet: bool = True
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if not self.quiet:
            super().log_message(fmt, *args)

    def _base_path(self) -> str:
        return self.path.split("?")[0]

    def do_HEAD(self):
        # Claude Code sends HEAD / as a health check
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if "/health" in self.path:
            self._json(200, {
                "status": "ok",
                "proxy": "trotzky-babelfish",
                "model": self.cfg.get("model"),
                "backend": self.cfg.get("backend_url"),
            })
        else:
            self._json(200, {"status": "ok"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            req = json.loads(self.rfile.read(n))
        except json.JSONDecodeError:
            self._error(400, "invalid_request_error", "Bad JSON")
            return

        path = self._base_path()
        if path.endswith("/messages/count_tokens"):
            # Rough estimate is enough — token accounting is the backend's business
            size = len(json.dumps(req.get("messages", []))) + len(json.dumps(req.get("system", "")))
            self._json(200, {"input_tokens": max(1, size // 4)})
            return
        if not path.endswith("/messages"):
            self._error(404, "not_found_error", f"Unknown endpoint: {path}")
            return
        self._handle(req)

    # -- core translation --

    def _handle(self, req: dict):
        claude_model = req.get("model", "claude")
        backend_model = resolve_model(self.cfg, claude_model)
        stream = bool(req.get("stream", False))

        oai_payload = {
            "model": backend_model,
            "messages": messages_ant_to_oai(req.get("messages", []), req.get("system")),
            "stream": stream,
            "temperature": req.get("temperature", 0.3),
        }
        if req.get("max_tokens"):
            oai_payload["max_tokens"] = req["max_tokens"]
        tools = tools_ant_to_oai(req.get("tools"))
        if tools:
            oai_payload["tools"] = tools
        if stream:
            oai_payload["stream_options"] = {"include_usage": True}

        url = self.cfg["backend_url"].rstrip("/") + "/chat/completions"
        if not url.split("//", 1)[-1].split("/", 1)[-1].startswith("v1"):
            url = self.cfg["backend_url"].rstrip("/") + "/v1/chat/completions"

        upstream = urllib.request.Request(
            url,
            data=json.dumps(oai_payload).encode(),
            headers=cfgmod.auth_headers(self.cfg),
            method="POST",
        )
        try:
            resp = urllib.request.urlopen(upstream, timeout=int(self.cfg.get("timeout", 600)))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:500]
            self._error(e.code if 400 <= e.code < 600 else 502, "api_error",
                        f"Backend rejected request ({e.code}): {detail}")
            return
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            self._error(502, "api_error", f"Backend unreachable: {e}")
            return

        if stream:
            self._stream(resp, claude_model)
        else:
            self._single(resp, claude_model)

    def _single(self, resp, model_name: str):
        try:
            body = json.dumps(oai_resp_to_ant(json.loads(resp.read()), model_name)).encode()
        except Exception as e:
            self._error(502, "api_error", f"Bad backend response: {e}")
            return
        self._json_raw(200, body)

    def _stream(self, resp, model_name: str):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        tr = StreamTranslator(model_name)
        try:
            self.wfile.write(tr.start().encode())
            self.wfile.flush()
            for raw in resp:
                line = raw.strip()
                if not line.startswith(b"data: "):
                    continue
                data = line[6:]
                if data == b"[DONE]":
                    break
                try:
                    out = tr.chunk(json.loads(data))
                except (json.JSONDecodeError, KeyError):
                    continue
                if out:
                    self.wfile.write(out.encode())
                    self.wfile.flush()
            # Backend ended the stream without a finish_reason → close cleanly anyway
            tail = tr.finish()
            if tail:
                self.wfile.write(tail.encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- plumbing --

    def _json(self, code: int, obj: dict):
        self._json_raw(code, json.dumps(obj).encode())

    def _json_raw(self, code: int, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code: int, err_type: str, message: str):
        # Anthropic-style error envelope so Claude Code shows something readable
        self._json(code, {"type": "error", "error": {"type": err_type, "message": message}})


# ── Server entry point ────────────────────────────────────────────────────────

def serve(cfg: dict, port: int = 0, quiet: bool = False) -> None:
    port = port or int(cfg.get("proxy_port", 8080))
    handler = type("Handler", (BabelfishHandler,), {"cfg": cfg, "quiet": True})
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    if not quiet:
        ui.banner()
        ui.ok(f"BABELFISH online   {ui.c(f'http://127.0.0.1:{port}', ui.C.BOLD)}  (anthropic /v1/messages)")
        ui.info(f"target backend     {cfg['backend_url']}  (openai /v1/chat/completions)")
        ui.info(f"active model       {ui.c(str(cfg.get('model')), ui.C.CYAN, ui.C.BOLD)}")
        ui.info("ctrl+c to kill the fish")
    print(f"babelfish :{port} → {cfg['backend_url']} model={cfg.get('model')}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
