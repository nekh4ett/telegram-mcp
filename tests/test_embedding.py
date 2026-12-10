"""Embedded mode: a host lends a client per call; nothing is read from the environment or disk at import."""

import asyncio
import os
import subprocess
import sys

SCRIPT = r"""
import asyncio, os, sys
from telegram_mcp import runtime
import telegram_mcp.tools
from telegram_mcp.tools import messages

assert runtime.EMBEDDED and runtime.clients == {}
assert runtime.load_aliases() == {}
seen = []

class Client:
    pass

lent = Client()
runtime.set_embedding(runtime.Embedding(
    client_for=lambda account: lent if account == "u1" else (_ for _ in ()).throw(ValueError("not lent")),
    chat_policy=lambda: ({777000}, None),
    on_error=lambda name, error: seen.append((name, type(error).__name__)),
))
assert runtime.get_client("u1") is lent
try:
    runtime.get_client("u2")
    raise SystemExit("another account was lent")
except ValueError:
    pass
assert messages.get_blocked_chat_ids() == {777000} and runtime.get_effective_allowed_chat_ids() is None
runtime.log_and_format_error("get_messages", KeyError("x"))
assert seen == [("get_messages", "KeyError")]
assert not runtime._get_floodgate_enabled()

class Dead:
    def is_connected(self):
        raise SystemExit("an embedded client was probed")

asyncio.run(runtime.ensure_connected(Dead()))

class Forum:
    id, forum = 5, True

class Topics:
    def __init__(self):
        self.asked = 0

    async def __call__(self, request):
        self.asked += 1
        return type("R", (), {"topics": [type("T", (), {"id": 7, "title": "news"})()]})()

topics = Topics()
for _ in range(2):
    assert asyncio.run(messages.topic_titles(topics, Forum(), [7])) == {"7": "news"}
assert topics.asked == 2 and messages._topic_titles == {}
tools = asyncio.run(runtime.mcp.list_tools())
assert len(tools) > 100
print("ok")
"""


def test_embedded_mode_reads_nothing_and_takes_the_host_s_client(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("TELEGRAM_")}
    env["TELEGRAM_MCP_EMBEDDED"] = "1"
    done = subprocess.run([sys.executable, "-c", SCRIPT], env=env, cwd=tmp_path, capture_output=True, text=True,
                          timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().endswith("ok")
    assert not any(tmp_path.iterdir())  # no log file, no cache, no aliases in the working directory
