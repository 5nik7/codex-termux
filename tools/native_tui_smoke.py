#!/usr/bin/env python3
"""Opt-in Termux TUI regression check. Supply an existing npm runtime directory.

Uses only a disposable home and fake credentials. Never sends a prompt. The
remote case exercises the runit client protocol against a private app-server
without contacting or managing any installed service. Requires strace.
"""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import secrets
import select
import signal
import socket
import subprocess
import tempfile
import termios
import time

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def owned_process(*args, **kwargs):
    """All children here have their own session and process group."""
    proc = subprocess.Popen(*args, **kwargs)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=3)


def client(root, env, args, version):
    trace = root / 'signals'
    cmd = ['strace', '-f', '-qq', '-e', 'trace=openat2', '-e', 'signal=SIGSYS',
           '-o', str(trace), 'bash', str(ROOT / 'bin/codex-termux'), '--wrapper-no-config', *args]
    master, slave = pty.openpty()

    def controlling_terminal():
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    try:
        termios.tcsetwinsize(slave, (32, 96))
        with owned_process(cmd, env=env, cwd=root, stdin=slave, stdout=slave, stderr=slave,
                           preexec_fn=controlling_terminal) as proc:
            start = time.monotonic()
            ready = None
            sent = 0
            # Only keep a bounded in-memory window to recognize the composer.
            screen = b''
            while time.monotonic() - start < 40 and proc.poll() is None:
                if select.select([master], [], [], .1)[0]:
                    data = os.read(master, 65536)
                    screen = (screen + data)[-65536:]
                    if b'\x1b[6n' in data:
                        os.write(master, b'\x1b[1;1R')
                    if ready is None and b'Ask Codex' in screen:
                        ready = time.monotonic()
                # The broken client can paint the composer before the logger dies.
                if ready is not None and sent < 3 and time.monotonic() > ready + 6 + sent * .45:
                    os.write(master, b'\x03')
                    sent += 1
            lines = trace.read_text(errors='replace')
            if 'SIGSYS' in lines or 'openat2(' in lines:
                raise RuntimeError('native client attempted openat2 or received SIGSYS')
            if not sent or proc.poll() != 0:
                raise RuntimeError(f'composer or clean exit check failed, status {proc.poll()}')
            print(f'PASS Codex {version} {" ".join(args)} reached composer, no openat2/SIGSYS, exit 0', flush=True)
    finally:
        os.close(master)
        os.close(slave)


def run(runtime, args):
    prefix = os.environ['PREFIX']
    launcher = runtime / 'node_modules/@openai/codex/bin/codex.js'
    version = json.loads((launcher.parents[1] / 'package.json').read_text())['version']
    if not re.fullmatch(r'\d+\.\d+\.\d+', version) or not launcher.is_file():
        raise ValueError('expected a stable npm runtime')
    with tempfile.TemporaryDirectory(prefix='codex-termux-tui-') as directory:
        root = Path(directory)
        home, codex = root / 'home', root / 'codex'
        remote = home / '.local/share/codex-remote'
        for path in (remote, codex, root / 'tmp', root / 'data/runtimes'):
            path.mkdir(mode=0o700, parents=True)
        ident = f'v{version}-0000000000000000'
        (root / 'data/runtimes' / ident).symlink_to(runtime, target_is_directory=True)
        (root / 'data/selection').write_text(f'1\n{ident}\n-\n')
        (codex / 'auth.json').write_text(json.dumps({'OPENAI_API_KEY': 'fake-smoke-never-real'}))
        (codex / 'config.toml').write_text('check_for_update_on_startup = false\n'
                                           f'[projects.{json.dumps(str(root))}]\ntrust_level = "trusted"\n')
        env = {'PATH': prefix + '/bin', 'PREFIX': prefix, 'HOME': str(home), 'CODEX_HOME': str(codex),
               'TMPDIR': str(root / 'tmp'), 'CODEX_TERMUX_DATA_DIR': str(root / 'data'),
               'CODEX_TERMUX_AUTO_UPDATE': 'off', 'TERM': 'xterm-256color', 'LANG': 'en_US.UTF-8',
               'SHELL': prefix + '/bin/bash', 'HTTPS_PROXY': 'http://127.0.0.1:1',
               'HTTP_PROXY': 'http://127.0.0.1:1', 'NO_PROXY': '127.0.0.1,localhost'}
        if args[0] != 'connect':
            return client(root, env, args, version)
        token = remote / 'token'
        token.write_text(secrets.token_hex(32))
        token.chmod(0o600)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env['CODEX_TERMUX_RUNIT_PORT'] = str(port)
        server = ['node', str(launcher), 'app-server', '--listen', f'ws://127.0.0.1:{port}',
                  '--ws-auth', 'capability-token', '--ws-token-file', str(token)]
        with owned_process(server, cwd=root, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
            until = time.monotonic() + 12
            while proc.poll() is None and time.monotonic() < until:
                try:
                    socket.create_connection(('127.0.0.1', port), timeout=.2).close()
                    break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('private app-server failed to start')
            client(root, env, args, version)
            if proc.poll() is not None:
                raise RuntimeError('client exit stopped the private server')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--local', action='store_true', help='also check embedded and default chatgpt launches')
    options = parser.parse_args()
    runtime = options.runtime.resolve(strict=True)
    run(runtime, ['connect', '--chatgpt'])
    if options.local:
        run(runtime, ['run', '--no-daemon'])
        run(runtime, ['chatgpt'])
