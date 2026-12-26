import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess

import pexpect
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "outlog"
loader = importlib.machinery.SourceFileLoader("outlog", str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
outlog = importlib.util.module_from_spec(spec)
loader.exec_module(outlog)


@pytest.mark.parametrize("chunk_size", [1, 2, 17, 65536])
def test_stream_markers_and_binary_output(tmp_path, chunk_size):
    (tmp_path / "commands").mkdir()
    displayed = bytearray()
    recorder = outlog.Recorder(tmp_path, "abc", displayed.extend)
    payload = b"prompt> \x1b]outlog;abc;start;1\x07\x00hello\r\n\xff\x1b]outlog;abc;end;1;3\x07prompt> "
    for offset in range(0, len(payload), chunk_size):
        recorder.feed(payload[offset:offset + chunk_size])
    recorder.close()
    assert bytes(displayed) == b"prompt> \x00hello\r\n\xffprompt> "
    assert (tmp_path / "commands/1.raw").read_bytes() == b"\x00hello\r\n\xff"
    assert json.loads((tmp_path / "commands/1.json").read_text())["status"] == 3


def test_export_boundary_and_raw():
    data = b"a" * 65534 + b"\x1b[31mred\x1b[0m\r\n"
    output = io.BytesIO()
    outlog.export(io.BytesIO(data), output)
    assert output.getvalue() == b"a" * 65534 + b"red\n"
    output = io.BytesIO()
    outlog.export(io.BytesIO(data), output, raw=True)
    assert output.getvalue() == data


def test_real_interactive_zsh(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / ".zshrc").write_text("PROMPT='OUTLOG_TEST> '\nunsetopt zle\n")
    env = dict(os.environ, ZDOTDIR=str(config), TERM="xterm", TMPDIR=str(tmp_path))
    env.pop("OUTLOG_SESSION_DIR", None)
    child = pexpect.spawn(str(SCRIPT), ["start"], env=env, encoding="utf-8", timeout=20)
    child.expect_exact("OUTLOG_TEST> ")

    def command(text):
        child.sendline(text)
        child.expect_exact("OUTLOG_TEST> ")

    command("printf 'alpha\\n'; printf 'problem\\n' >&2; (exit 7)")
    command("outlog list")
    assert "exit=7" in child.before
    command(f"outlog save {tmp_path}/first.txt")
    assert (tmp_path / "first.txt").read_text() == "alpha\nproblem\n"
    # Refuse to overwrite an existing export.
    command(f"outlog save {tmp_path}/first.txt")
    assert "File exists" in child.before
    command("python3 -c \"import sys; sys.stdout.write('x' * 200000)\"")
    command(f"outlog save {tmp_path}/large.txt")
    assert (tmp_path / "large.txt").stat().st_size == 200000
    command("printf '\\033[31mred\\033[0m\\n'")
    command(f"outlog save {tmp_path}/color.txt")
    assert (tmp_path / "color.txt").read_bytes() == b"red\n"
    child.sendline("python3 -c \"import time; print('SLEEP_READY', flush=True); time.sleep(30)\"")
    child.expect_exact("SLEEP_READY\r\n")
    child.sendcontrol("c")
    child.expect_exact("OUTLOG_TEST> ")
    command("outlog list")
    assert "exit=130" in child.before
    command(f"outlog save --all {tmp_path}/all.txt")
    assert b"alpha" in (tmp_path / "all.txt").read_bytes()
    command("outlog show --all > /dev/null")
    child.sendline("exit 0")
    child.expect(pexpect.EOF)
    child.close()
    assert child.exitstatus == 0
    # Export an earlier command after leaving the recording shell.
    result = subprocess.run([str(SCRIPT), "save", "--id", "1", str(tmp_path / "after.txt")],
                            env=env, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "after.txt").read_bytes() == b"alpha\nproblem\n"
    session = next((tmp_path / f"outlog-{os.getuid()}").glob("session-*"))
    assert session.stat().st_mode & 0o777 == 0o700
    assert (session / "commands/1.raw").stat().st_mode & 0o777 == 0o600


def test_install_idempotent_and_preserves_original(tmp_path):
    rc = tmp_path / ".zshrc"
    rc.write_text("# existing configuration\n")
    env = dict(os.environ, ZDOTDIR=str(tmp_path))
    for _ in range(2):
        subprocess.run([str(SCRIPT), "install"], env=env, check=True, capture_output=True)
    assert rc.read_text().count("# >>> outlog automatic recording >>>") == 1
    backup, = tmp_path.glob(".zshrc.outlog-backup-*")
    assert backup.read_text() == "# existing configuration\n"
