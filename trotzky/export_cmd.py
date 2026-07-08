"""`trotzky export` — bridge a Claude Code session over to OpenCode.

Claude Code stores sessions as JSONL under ~/.claude/projects/<path-hash>/.
That format is internal and undocumented; we parse defensively, extract the
plain conversation, and write two artifacts:

  messages.json  — OpenAI-style [{role, content}, …] (what opencode speaks natively)
  transcript.md  — human-readable markdown transcript

Optionally launches opencode with a handoff prompt pointing at the transcript.
OpenCode's own on-disk session store changes between versions, so we hand over
context via prompt instead of forging its internal files.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from trotzky import config as cfgmod
from trotzky import ui


def _claude_projects_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))) / "projects"


def _project_dir_for(cwd: str) -> Path:
    return _claude_projects_dir() / cwd.replace("/", "-")


def _text_from_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and isinstance(b.get("text"), str):
                out.append(b["text"])
            elif b.get("type") == "tool_use":
                out.append(f"[Tool: {b.get('name', '?')}({json.dumps(b.get('input', {}))[:300]})]")
            elif b.get("type") == "tool_result":
                out.append(f"[Tool result: {str(b.get('content', ''))[:500]}]")
        return "\n".join(out)
    return str(content)


def load_session(path: Path) -> list:
    """Parse a Claude Code session JSONL into [{role, content}, …]."""
    msgs = []
    seen = set()
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = d.get("message")
        if not isinstance(msg, dict) or d.get("isMeta") or d.get("isSidechain"):
            continue
        role = msg.get("role")
        if role not in ("user", "assistant"):
            continue
        u = d.get("uuid")
        if u:
            if u in seen:
                continue
            seen.add(u)
        text = _text_from_content(msg.get("content"))
        if text.strip():
            msgs.append({"role": role, "content": text})
    return msgs


def run(args) -> int:
    ui.banner()
    cwd = os.environ.get("PWD", str(Path.cwd()))

    if getattr(args, "session", None):
        session_path = Path(args.session)
    else:
        project_dir = _project_dir_for(cwd)
        candidates = sorted(project_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            ui.err(f"no Claude Code sessions found in {project_dir}")
            ui.info("run trotzky/claude from your project directory, or pass --session <file>")
            return 1
        session_path = candidates[0]

    ui.info(f"session  {session_path}")
    msgs = load_session(session_path)
    if not msgs:
        ui.err("session contains no extractable messages (format change? empty session?)")
        return 1
    ui.ok(f"extracted {len(msgs)} messages")

    session_id = session_path.stem
    out_dir = cfgmod.EXPORT_DIR / session_id
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "messages.json").write_text(json.dumps(msgs, indent=2, ensure_ascii=False) + "\n")
    transcript = out_dir / "transcript.md"
    with open(transcript, "w") as f:
        f.write(f"# Claude Code session {session_id}\n\nProject: `{cwd}`\n\n")
        for m in msgs:
            f.write(f"## {'User' if m['role'] == 'user' else 'Assistant'}\n\n{m['content']}\n\n")

    ui.ok(f"messages.json  {out_dir / 'messages.json'}")
    ui.ok(f"transcript.md  {transcript}")

    if not getattr(args, "run", False):
        ui.info(f"launch manually: opencode run \"Resume from the session transcript at {transcript}\"")
        return 0

    if not shutil.which("opencode"):
        ui.err("opencode not installed — run `trotzky init`")
        return 1
    handoff = (
        "You are taking over an existing Claude Code session. "
        f"Read the full transcript at {transcript} before doing anything, "
        "then continue the work from where it left off."
    )
    ui.ok("handing the session over to opencode …\n")
    return subprocess.run(["opencode", "run", handoff], cwd=cwd).returncode
