#!/usr/bin/env python3
"""
External read-only agent bridge for Council (Codex / ChatGPT via codex exec or Paseo CLI).

Used when a Council role resolves to an external model (e.g. `codex/gpt-6.3-astra (ultra)`)
outside a Paseo MCP session. Inside a Paseo MCP session, prefer native `create_agent` /
`send_agent_prompt` directly.

Default backend (`auto`):
  1. `codex` CLI (`codex exec -s read-only --ephemeral`) when binary & auth are available
     (enforces read-only sandbox at OS level and avoids daemon/SQLite lock dependency).
  2. `paseo` CLI (`paseo run`) when `codex` is unavailable and local Paseo daemon is reachable.

Never silently downgrades to another model family: returns non-zero exit + structured JSON
error so the Council coordinator can notify the user transparently.
"""

import argparse
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple


READ_ONLY_FOOTER = (
    "\n\n---\n"
    "HARD CONSTRAINTS:\n"
    "1. This is read-only analysis only. Do NOT edit, create, or delete any files.\n"
    "2. Do NOT run destructive or state-mutating commands.\n"
    "3. Respect workspace privacy rules; never read protected secrets or private chat logs.\n"
)

def _extra_bin_dirs() -> List[str]:
    home = Path.home()
    dirs = [
        str(home / ".local" / "bin"),
        str(home / ".npm-global" / "bin"),
        str(home / ".volta" / "bin"),
        str(home / ".bun" / "bin"),
        str(home / ".fnm" / "current" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ]
    dirs.extend(sorted(glob.glob(str(home / ".nvm" / "versions" / "node" / "*" / "bin")), reverse=True))
    dirs.extend(sorted(glob.glob("/opt/node*/bin")))
    return dirs


def build_env(codex_home_override: Optional[str] = None) -> Tuple[Dict[str, str], Optional[str]]:
    """Build subprocess env with Linux toolchain PATH and auto-discovered CODEX_HOME."""
    env = os.environ.copy()
    existing_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    prepend = [d for d in _extra_bin_dirs() if os.path.isdir(d) and d not in existing_parts]
    if prepend:
        env["PATH"] = os.pathsep.join(prepend + existing_parts)

    resolved_codex_home = codex_home_override or env.get("CODEX_HOME")
    if not resolved_codex_home:
        default_home = Path.home() / ".codex"
        if (default_home / "auth.json").is_file():
            resolved_codex_home = str(default_home)
        else:
            # WSL2 read-only credential reuse: check /mnt/c/Users/*/.codex/auth.json
            candidates = []
            for auth_path in glob.glob("/mnt/c/Users/*/.codex/auth.json"):
                p = Path(auth_path)
                if p.is_file():
                    try:
                        mtime = p.stat().st_mtime
                    except OSError:
                        mtime = 0.0
                    candidates.append((mtime, str(p.parent)))
            if candidates:
                candidates.sort(key=lambda item: item[0], reverse=True)
                resolved_codex_home = candidates[0][1]

    if resolved_codex_home:
        env["CODEX_HOME"] = resolved_codex_home

    return env, resolved_codex_home


def find_bin(name: str, env: Dict[str, str]) -> Optional[str]:
    return shutil.which(name, path=env.get("PATH"))


def is_paseo_daemon_reachable(env: Dict[str, str], timeout_s: float = 0.5) -> bool:
    host_port = env.get("PASEO_HOST", "127.0.0.1:6767")
    if "://" in host_port:
        host_port = host_port.split("://", 1)[1]
    if "/" in host_port:
        host_port = host_port.split("/", 1)[0]
    if ":" not in host_port:
        return False
    host, port_str = host_port.rsplit(":", 1)
    try:
        port = int(port_str)
    except ValueError:
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return True
    except OSError:
        return False


def has_codex_auth(env: Dict[str, str], codex_home: Optional[str]) -> bool:
    if env.get("OPENAI_API_KEY"):
        return True
    if codex_home and (Path(codex_home) / "auth.json").is_file():
        return True
    return False


def select_backend(requested: str, env: Dict[str, str], codex_home: Optional[str]) -> Tuple[Optional[str], Dict[str, object]]:
    codex_bin = find_bin("codex", env)
    paseo_bin = find_bin("paseo", env)
    codex_auth = has_codex_auth(env, codex_home)
    paseo_up = bool(paseo_bin) and is_paseo_daemon_reachable(env)

    diag = {
        "codex_bin": codex_bin,
        "codex_home": codex_home,
        "codex_auth_detected": codex_auth,
        "paseo_bin": paseo_bin,
        "paseo_daemon_reachable": paseo_up,
    }

    if requested == "codex":
        return ("codex" if codex_bin and codex_auth else None), diag
    if requested == "paseo":
        return ("paseo" if paseo_up else None), diag

    # auto: prefer native codex exec (OS read-only sandbox, ephemeral, no daemon needed)
    if codex_bin and codex_auth:
        return "codex", diag
    if paseo_up:
        return "paseo", diag
    return None, diag


def run_codex(
    codex_bin: str,
    model: str,
    effort: str,
    cwd: str,
    prompt_text: str,
    output_file: Path,
    timeout_s: int,
    env: Dict[str, str],
) -> Tuple[int, str, str]:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    cmd: List[str] = [
        codex_bin,
        "exec",
        "-m",
        model,
        "-c",
        f'model_reasoning_effort="{effort}"',
        "-s",
        "read-only",
        "--ephemeral",
        "--skip-git-repo-check",
        "-C",
        cwd,
        "-o",
        str(output_file),
        "-",
    ]
    proc = subprocess.run(
        cmd,
        input=prompt_text,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=timeout_s,
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_paseo(
    paseo_bin: str,
    provider: str,
    model: str,
    effort: str,
    cwd: str,
    role: str,
    prompt_text: str,
    output_file: Path,
    timeout_s: int,
    env: Dict[str, str],
    session_id: Optional[str] = None,
) -> Tuple[int, str, str, Optional[str]]:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if session_id:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as tf:
            tf.write(prompt_text)
            prompt_tmp = tf.name
        try:
            cmd = [
                paseo_bin,
                "send",
                session_id,
                "--prompt-file",
                prompt_tmp,
                "--json",
            ]
            proc = subprocess.run(
                cmd,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=timeout_s,
                env=env,
            )
        finally:
            try:
                os.unlink(prompt_tmp)
            except OSError:
                pass
    else:
        cmd = [
            paseo_bin,
            "run",
            "--provider",
            f"{provider}/{model}",
            "--thinking",
            effort,
            "--title",
            f"[Council] {role}",
            "--cwd",
            cwd,
            "--wait-timeout",
            f"{timeout_s}s",
            "--json",
            prompt_text,
        ]
        proc = subprocess.run(
            cmd,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=timeout_s + 15,
            env=env,
        )

    returned_id = session_id
    content = proc.stdout.strip()
    if proc.returncode == 0 and content:
        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                returned_id = parsed.get("agentId") or parsed.get("id") or returned_id
                extracted = (
                    parsed.get("lastMessage")
                    or parsed.get("output")
                    or parsed.get("text")
                    or parsed.get("message")
                )
                if isinstance(extracted, str) and extracted.strip():
                    content = extracted.strip()
        except json.JSONDecodeError:
            pass
        output_file.write_text(content + "\n", encoding="utf-8")

    return proc.returncode, proc.stdout, proc.stderr, returned_id


def read_prompt(args: argparse.Namespace) -> str:
    if args.prompt_file:
        text = Path(args.prompt_file).read_text(encoding="utf-8")
    elif args.prompt is not None:
        text = args.prompt
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        raise ValueError("Provide --prompt-file, --prompt, or pipe prompt on stdin")

    text = text.strip()
    if not text:
        raise ValueError("Prompt is empty")
    if "Do NOT edit, create, or delete any files" not in text:
        text = text + READ_ONLY_FOOTER
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description="Council external read-only agent bridge (Codex / Paseo)")
    parser.add_argument("--provider", default="codex", help="External provider prefix (default: codex)")
    parser.add_argument("--model", default="gpt-6.3-astra", help="Model slug (default: gpt-6.3-astra)")
    parser.add_argument("--effort", default="ultra", help="Reasoning effort (default: ultra)")
    parser.add_argument("--role", default="外部跨家族评审", help="Role title for labeling")
    parser.add_argument("--cwd", default=os.getcwd(), help="Working directory for read-only repo inspection")
    parser.add_argument("--backend", choices=["auto", "codex", "paseo"], default="auto")
    parser.add_argument("--codex-home", default=None, help="Optional explicit CODEX_HOME override")
    parser.add_argument("--session-id", default=None, help="Optional Paseo agentId for follow-up turn")
    parser.add_argument("--prompt", default=None, help="Inline prompt string")
    parser.add_argument("--prompt-file", default=None, help="UTF-8 prompt file path")
    parser.add_argument("--output-file", default=None, help="Path to write final assistant Markdown response")
    parser.add_argument("--timeout", type=int, default=360, help="Timeout in seconds (default: 360)")
    parser.add_argument("--check", action="store_true", help="Probe available backend/auth without calling model")
    args = parser.parse_args()

    effort = args.effort.strip().lower()
    env, resolved_codex_home = build_env(args.codex_home)
    backend, diag = select_backend(args.backend, env, resolved_codex_home)

    if args.check:
        result = {
            "ok": backend is not None,
            "selected_backend": backend,
            "target": f"{args.provider}/{args.model} ({effort})",
            "diagnostics": diag,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if backend is not None else 2

    if backend is None:
        err = {
            "ok": False,
            "error": (
                f"No usable external backend for {args.provider}/{args.model} ({effort}). "
                "Do NOT silently downgrade to Gemini; report this failure to the user."
            ),
            "diagnostics": diag,
        }
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2

    try:
        prompt_text = read_prompt(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2

    if args.output_file:
        output_path = Path(args.output_file)
    else:
        fd, tmp_name = tempfile.mkstemp(prefix="council-gpt-", suffix=".md")
        os.close(fd)
        output_path = Path(tmp_name)

    started = time.monotonic()
    returned_session_id = args.session_id
    try:
        if backend == "codex":
            # The local ChatGPT catalog lists Astra under its provider-qualified ID.
            codex_model = args.model
            if args.provider == "codex" and args.model == "gpt-6.3-astra":
                codex_model = "codex/gpt-6.3-astra"
            rc, stdout, stderr = run_codex(
                codex_bin=str(diag["codex_bin"]),
                model=codex_model,
                effort=effort,
                cwd=args.cwd,
                prompt_text=prompt_text,
                output_file=output_path,
                timeout_s=args.timeout,
                env=env,
            )
        else:
            rc, stdout, stderr, returned_session_id = run_paseo(
                paseo_bin=str(diag["paseo_bin"]),
                provider=args.provider,
                model=args.model,
                effort=effort,
                cwd=args.cwd,
                role=args.role,
                prompt_text=prompt_text,
                output_file=output_path,
                timeout_s=args.timeout,
                env=env,
                session_id=args.session_id,
            )
    except subprocess.TimeoutExpired:
        elapsed = round(time.monotonic() - started, 2)
        print(
            json.dumps(
                {
                    "ok": False,
                    "backend": backend,
                    "target": f"{args.provider}/{args.model} ({effort})",
                    "elapsed_seconds": elapsed,
                    "error": f"External agent timed out after {args.timeout}s",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 124

    elapsed = round(time.monotonic() - started, 2)
    content = ""
    if output_path.is_file():
        content = output_path.read_text(encoding="utf-8").strip()

    ok = rc == 0 and bool(content)
    result = {
        "ok": ok,
        "backend": backend,
        "target": f"{args.provider}/{args.model} ({effort})",
        "role": args.role,
        "session_id": returned_session_id,
        "output_file": str(output_path),
        "elapsed_seconds": elapsed,
        "exit_code": rc,
        "content": content,
    }
    if not ok:
        result["stderr_tail"] = stderr[-1500:] if stderr else ""
        result["stdout_tail"] = stdout[-1500:] if stdout else ""

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if ok else (rc or 1)


if __name__ == "__main__":
    sys.exit(main())
