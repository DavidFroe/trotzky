"""Unit tests for the Babelfish translation layer (stdlib unittest, no deps).

Run:  python3 -m unittest discover -s tests -v
"""

import json
import re
import unittest

from trotzky.babelfish import (
    StreamTranslator,
    messages_ant_to_oai,
    oai_resp_to_ant,
    resolve_model,
    tools_ant_to_oai,
)


def parse_sse(raw: str):
    """Parse concatenated SSE text into [(event, data-dict), …]."""
    events = []
    for block in re.split(r"\n\n+", raw.strip()):
        lines = block.split("\n")
        name = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))
        events.append((name, data))
    return events


class TestAntToOai(unittest.TestCase):
    def test_system_and_plain_text(self):
        out = messages_ant_to_oai(
            [{"role": "user", "content": "hi"}],
            system=[{"type": "text", "text": "be brief"}],
        )
        self.assertEqual(out[0], {"role": "system", "content": "be brief"})
        self.assertEqual(out[1], {"role": "user", "content": "hi"})

    def test_tool_use_roundtrip_shape(self):
        msgs = [
            {"role": "assistant", "content": [
                {"type": "text", "text": "running ls"},
                {"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {"command": "ls"}},
            ]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_1", "content": "file.txt"},
            ]},
        ]
        out = messages_ant_to_oai(msgs)
        self.assertEqual(out[0]["tool_calls"][0]["function"]["name"], "Bash")
        self.assertEqual(json.loads(out[0]["tool_calls"][0]["function"]["arguments"]), {"command": "ls"})
        self.assertEqual(out[1], {"role": "tool", "tool_call_id": "toolu_1", "content": "file.txt"})

    def test_tools_schema_mapping(self):
        out = tools_ant_to_oai([{"name": "Read", "description": "read a file",
                                 "input_schema": {"type": "object", "properties": {"p": {"type": "string"}}}}])
        self.assertEqual(out[0]["type"], "function")
        self.assertEqual(out[0]["function"]["name"], "Read")
        self.assertIn("p", out[0]["function"]["parameters"]["properties"])


class TestOaiToAnt(unittest.TestCase):
    def test_text_response(self):
        ant = oai_resp_to_ant({
            "choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2},
        }, "claude-x")
        self.assertEqual(ant["content"], [{"type": "text", "text": "hello"}])
        self.assertEqual(ant["stop_reason"], "end_turn")
        self.assertEqual(ant["usage"], {"input_tokens": 10, "output_tokens": 2})

    def test_tool_call_response(self):
        ant = oai_resp_to_ant({
            "choices": [{"message": {"content": None, "tool_calls": [
                {"id": "call_1", "function": {"name": "Bash", "arguments": '{"command":"ls"}'}},
            ]}, "finish_reason": "tool_calls"}],
        }, "claude-x")
        self.assertEqual(ant["stop_reason"], "tool_use")
        block = ant["content"][0]
        self.assertEqual((block["type"], block["name"], block["input"]), ("tool_use", "Bash", {"command": "ls"}))


class TestStreamTranslator(unittest.TestCase):
    def test_text_stream(self):
        tr = StreamTranslator("claude-x")
        raw = tr.start()
        raw += tr.chunk({"choices": [{"delta": {"content": "hel"}}]})
        raw += tr.chunk({"choices": [{"delta": {"content": "lo"}}]})
        raw += tr.chunk({"choices": [{"delta": {}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 2}})
        names = [n for n, _ in parse_sse(raw)]
        self.assertEqual(names, ["message_start", "ping", "content_block_start",
                                 "content_block_delta", "content_block_delta",
                                 "content_block_stop", "message_delta", "message_stop"])
        delta = [d for n, d in parse_sse(raw) if n == "message_delta"][0]
        self.assertEqual(delta["delta"]["stop_reason"], "end_turn")
        self.assertEqual(delta["usage"]["output_tokens"], 2)

    def test_tool_call_stream(self):
        tr = StreamTranslator("claude-x")
        raw = tr.start()
        raw += tr.chunk({"choices": [{"delta": {"tool_calls": [
            {"index": 0, "id": "call_1", "function": {"name": "Bash", "arguments": '{"comm'}}]}}]})
        raw += tr.chunk({"choices": [{"delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": 'and":"ls"}'}}]}}]})
        raw += tr.chunk({"choices": [{"delta": {}, "finish_reason": "tool_calls"}]})
        events = parse_sse(raw)
        starts = [d for n, d in events if n == "content_block_start"]
        self.assertEqual(starts[0]["content_block"]["type"], "tool_use")
        self.assertEqual(starts[0]["content_block"]["name"], "Bash")
        partial = "".join(d["delta"]["partial_json"] for n, d in events
                          if n == "content_block_delta" and d["delta"]["type"] == "input_json_delta")
        self.assertEqual(json.loads(partial), {"command": "ls"})
        delta = [d for n, d in events if n == "message_delta"][0]
        self.assertEqual(delta["delta"]["stop_reason"], "tool_use")

    def test_empty_response_fallback(self):
        tr = StreamTranslator("claude-x")
        raw = tr.start() + tr.chunk({"choices": [{"delta": {}, "finish_reason": "stop"}]})
        texts = [d["delta"]["text"] for n, d in parse_sse(raw)
                 if n == "content_block_delta" and d["delta"].get("type") == "text_delta"]
        self.assertTrue(texts and "empty response" in texts[0])

    def test_finish_is_idempotent(self):
        tr = StreamTranslator("claude-x")
        tr.chunk({"choices": [{"delta": {"content": "x"}, "finish_reason": "stop"}]})
        self.assertEqual(tr.finish(), "")  # stream already closed by finish_reason


class TestResolveModel(unittest.TestCase):
    def test_claude_name_is_replaced(self):
        self.assertEqual(resolve_model({"model": "120:forge:cc"}, "claude-sonnet-4-6"), "120:forge:cc")

    def test_backend_name_passes_through(self):
        self.assertEqual(resolve_model({"model": "auto"}, "120:cc"), "120:cc")


if __name__ == "__main__":
    unittest.main()
