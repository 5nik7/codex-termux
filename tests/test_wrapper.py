#!/usr/bin/env python3
"""Disposable integration tests. No real account, package install, or live config."""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import tempfile
import termios
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / 'bin/codex-termux'
NODE = shutil.which('node')
BASH = shutil.which('bash')
ZSH = shutil.which('zsh')
FAKE = r'''#!/usr/bin/env node
const fs = require('node:fs');
const args = process.argv.slice(2);
if (args.length === 1 && ['--version', '-V'].includes(args[0])) {
  process.stdout.write('codex-cli 0.153.4\n'); process.exit(0);
}
const result = {args, cwd:process.cwd(), tty:!!process.stdin.isTTY,
  api:!!process.env.OPENAI_API_KEY, access:!!process.env.CODEX_ACCESS_TOKEN,
  proxy:process.env.HTTPS_PROXY || '', ca:process.env.SSL_CERT_FILE || ''};
if (process.env.FIXTURE_RECORD) fs.writeFileSync(process.env.FIXTURE_RECORD, JSON.stringify(result));
if (process.env.FIXTURE_AUTH_LOG) {
  fs.mkdirSync(require('node:path').dirname(process.env.FIXTURE_AUTH_LOG), {recursive:true});
  fs.appendFileSync(process.env.FIXTURE_AUTH_LOG, new Date().toISOString() +
    ' ERROR codex_rmcp_client::event_notification_transport: codex_apps: HTTP 401: {"error":{"code":"token_expired","message":"private-log-fixture"}}\n');
}
if (process.env.FIXTURE_WAIT) {
  process.on('SIGTERM', ()=>{process.exit(143)});
  process.on('SIGINT', ()=>{if(process.env.FIXTURE_INT_CONTINUE)fs.writeFileSync(process.env.FIXTURE_INT_CONTINUE,'received');else process.exit(130)});
  // Advertise readiness only after the signal handlers have been installed.
  if (process.env.FIXTURE_READY) fs.writeFileSync(process.env.FIXTURE_READY, String(process.pid));
  setTimeout(()=>process.exit(91), 8000);
} else {
  if (args.includes('--with-api-key') || args.includes('stdin-fixture')) {
    const input=fs.readFileSync(0,'utf8'); result.input_length=input.length;
  }
  console.log(JSON.stringify(result));
  if (process.env.FIXTURE_STDERR) console.error('fixture-stderr');
  process.exit(Number(process.env.FIXTURE_EXIT || 0));
}
'''


class WrapperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='codex-termux-integration-')
        self.root = Path(self.tmp.name)
        self.home = self.root / 'home space 雪'; self.home.mkdir()
        self.prefix = self.root / 'prefix'; (self.prefix / 'bin').mkdir(parents=True)
        (self.prefix / 'etc/tls').mkdir(parents=True)
        (self.prefix / 'etc/tls/cert.pem').write_text('fixture-ca')
        self.temp = self.root / 'tmp'; self.temp.mkdir()
        self.record = self.root / 'record.json'
        self.fake = self.prefix / 'bin/codex'
        self.fake.write_text(FAKE.replace('#!/usr/bin/env node', '#!' + NODE, 1))
        self.fake.chmod(0o755)
        self.env = {
            'PATH': f'{self.prefix}/bin:{Path(NODE).parent}:/usr/bin:/bin',
            'HOME': str(self.home), 'PREFIX': str(self.prefix), 'TERMUX_VERSION': 'test-fixture',
            'TMPDIR': str(self.temp), 'TERM': 'xterm-256color', 'LANG': 'C.UTF-8',
            'CODEX_TERMUX_CODEX_BIN': str(self.fake), 'CODEX_TERMUX_AUTO_UPDATE': 'off',
            'FIXTURE_RECORD': str(self.record), 'OPENAI_API_KEY': 'fake-credential-never-real',
            'CODEX_ACCESS_TOKEN': 'fake-token-never-real',
        }

    def tearDown(self):
        self.tmp.cleanup()

    def run_wrapper(self, *args, env=None, input=None):
        return subprocess.run([BASH, str(WRAPPER), *args], env=env or self.env,
                              input=input, text=True, capture_output=True, timeout=12,
                              cwd=self.root)

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def run_tty(self, args, env):
        pid, master = pty.fork()
        if pid == 0:
            os.chdir(self.root)
            os.execve(BASH, [BASH, str(WRAPPER), *args], env)
        output = b''
        try:
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                if select.select([master], [], [], .1)[0]:
                    try: chunk = os.read(master, 65536)
                    except OSError: break
                    if not chunk: break
                    output += chunk
            else:
                self.fail('wrapper TTY fixture did not finish')
            _, status = os.waitpid(pid, 0)
            return os.waitstatus_to_exitcode(status), output.decode(errors='replace')
        finally:
            try: os.kill(pid, signal.SIGKILL)
            except ProcessLookupError: pass
            try: os.waitpid(pid, 0)
            except ChildProcessError: pass
            os.close(master)

    def test_auth_notice_after_tty_exit_preserves_status_and_filters_old_errors(self):
        log = self.home / '.codex/log/codex-tui.log'
        for args, code in [([], '0'), (['chatgpt'], '37')]:
            env = {**self.env, 'FIXTURE_AUTH_LOG': str(log), 'FIXTURE_EXIT': code}
            status, output = self.run_tty(args, env)
            self.assertEqual(status, int(code), output)
            self.assertIn('codex_apps reported an expired authentication token.', output)
            self.assertIn('codex-termux logout', output)
            self.assertLess(output.index('"args"'), output.index('reported an expired'))
            self.assertNotIn('private-log-fixture', output)
            self.assertNotIn('fake-credential', output)
            self.assertTrue(json.loads(self.record.read_text())['tty'])
            self.assertEqual(list(self.temp.iterdir()), [])
        status, output = self.run_tty(['chatgpt'], self.env)
        self.assertEqual(status, 0, output)
        self.assertNotIn('reported an expired', output)

    def test_auth_notice_opt_out_passthrough_and_noninteractive_are_quiet(self):
        log = self.root / 'custom.log'
        env = {**self.env, 'CODEX_TERMUX_AUTH_LOG': str(log), 'FIXTURE_AUTH_LOG': str(log)}
        for args, extra in [
            (['chatgpt'], {'CODEX_TERMUX_AUTH_NOTICE': 'off'}),
            (['chatgpt', 'exec', 'prompt'], {}),
            (['chatgpt', '--json'], {}),
            (['chatgpt', '--unknown-option'], {}),
            (['login'], {}),
        ]:
            status, output = self.run_tty(args, {**env, **extra})
            self.assertEqual(status, 0, output)
            self.assertNotIn('reported an expired', output)
        result = self.run_wrapper('chatgpt', env=env)
        self.assert_ok(result)
        self.assertEqual(result.stderr, '')
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_auth_check_saved_evidence_json_is_private_and_needs_no_codex_or_ca(self):
        log = self.root / 'custom.log'
        env = {**self.env, 'CODEX_TERMUX_AUTH_LOG': str(log)}
        self.fake.unlink()
        (self.prefix / 'etc/tls/cert.pem').unlink()
        result = self.run_wrapper('manage', 'auth-check', '--json', env=env)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'unavailable')
        log.write_text('no matching diagnostic\n')
        result = self.run_wrapper('manage', 'auth-check', '--json', env=env)
        self.assert_ok(result)
        self.assertEqual(json.loads(result.stdout)['status'], 'no_match')
        log.write_text('2026-09-19T12:00:00Z ERROR codex_rmcp_client::event_notification_transport: '
                       'codex_apps: HTTP 401: {"error":{"code":"token_expired","message":"private-log-fixture"}}\n')
        result = self.run_wrapper('--wrapper-color', 'always', '--wrapper-banner', 'always',
                                  'manage', 'auth-check', '--json', env=env)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'expired_token_logged')
        self.assertFalse(report['authentication_verified'])
        self.assertEqual(result.stderr, '')
        self.assertNotIn('private-log-fixture', result.stdout)
        self.assertNotIn(str(log), result.stdout)
        self.assertFalse(self.record.exists())
        self.assertEqual(list(self.temp.iterdir()), [])
        self.assertEqual(self.run_wrapper('manage', 'auth-check', '--yes', env=env).returncode, 2)

    def test_auth_notice_honors_codex_home_and_wrapper_log_configuration(self):
        home = self.root / 'codex home'
        log = home / 'log/codex-tui.log'
        status, output = self.run_tty(['chatgpt'], {**self.env, 'CODEX_HOME': str(home), 'FIXTURE_AUTH_LOG': str(log)})
        self.assertEqual(status, 0, output)
        self.assertIn('reported an expired', output)
        config = self.root / 'wrapper-config'
        custom = self.root / 'configured log'
        config.write_text(f'auth_notice=auto\nauth_log={custom}\n')
        status, output = self.run_tty(['--wrapper-config', str(config), 'chatgpt'],
                                      {**self.env, 'FIXTURE_AUTH_LOG': str(custom)})
        self.assertEqual(status, 0, output)
        self.assertIn('reported an expired', output)
        config.write_text('auth_notice=invalid\n')
        self.assertEqual(self.run_wrapper('--wrapper-config', str(config), '--help').returncode, 1)

    def test_help_and_wrapper_version_do_not_need_node_or_termux(self):
        env = {'HOME': str(self.home), 'PATH': '/nonexistent', 'COLUMNS': '30'}
        for args in [('--help',), ('manage', 'server', '--help'), ('--wrapper-version',), ('completion', 'bash'), ('completion', 'zsh')]:
            result = self.run_wrapper(*args, env=env)
            self.assert_ok(result)
            self.assertNotIn('\x1b', result.stdout)
        self.assertFalse(self.record.exists())
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_no_argument_launch_and_proxy_cleanup(self):
        result = self.run_wrapper()
        self.assert_ok(result)
        report = json.loads(result.stdout)
        self.assertEqual(report['args'], [])
        self.assertRegex(report['proxy'], r'^http://127\.0\.0\.1:\d+$')
        self.assertTrue(report['api'])
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_chatgpt_preserves_args_cwd_streams_and_status(self):
        args = ['exec', '', 'space here', '雪', '"quote"', '\\end\\', '$HOME', ';touch nope', '--', '--help']
        env = {**self.env, 'FIXTURE_EXIT': '37', 'FIXTURE_STDERR': '1'}
        result = self.run_wrapper('chatgpt', *args, env=env)
        self.assertEqual(result.returncode, 37, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['args'], args)
        self.assertEqual(report['cwd'], str(self.root))
        self.assertFalse(report['api']); self.assertFalse(report['access'])
        self.assertEqual(result.stderr, 'fixture-stderr\n')
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_unknown_commands_are_passthrough_and_run_bypasses_reserved_names(self):
        for args in [('new-codex-command', 'one'), ('run', 'manage', 'whatever')]:
            result = self.run_wrapper(*args); self.assert_ok(result)
            self.assertEqual(json.loads(result.stdout)['args'], list(args[1:] if args[0] == 'run' else args))

    def test_local_codex_version_and_status_need_no_proxy_or_ca(self):
        (self.prefix / 'etc/tls/cert.pem').unlink()
        for args in [('--version',), ('run', '--version'), ('chatgpt', '--version'), ('status',), ('logout',)]:
            result = self.run_wrapper(*args); self.assert_ok(result)
            self.assertEqual(list(self.temp.iterdir()), [])
        self.assertEqual(json.loads(result.stdout)['proxy'], '')

    def test_login_defaults_and_api_secret_via_stdin(self):
        result = self.run_wrapper('login'); self.assert_ok(result)
        report = json.loads(result.stdout)
        self.assertEqual(report['args'], ['login', '--device-auth'])
        self.assertFalse(report['api'])
        result = self.run_wrapper('login-api'); self.assert_ok(result)
        report = json.loads(result.stdout)
        self.assertEqual(report['args'], ['login', '--with-api-key'])
        self.assertEqual(report['input_length'], len(self.env['OPENAI_API_KEY']) + 1)
        self.assertNotIn(self.env['OPENAI_API_KEY'], result.stdout + result.stderr)

    def test_stdin_pipe_passes_through(self):
        result = self.run_wrapper('exec', 'stdin-fixture', input='line one\nline two\n')
        self.assert_ok(result)
        self.assertEqual(json.loads(result.stdout)['input_length'], 18)

    def test_bad_args_are_rejected_before_proxy_or_launch(self):
        for args in [('status', 'x'), ('test', 'x'), ('completion', 'fish'),
                     ('setup', '--wat'), ('manage', 'update', '--json'),
                     ('manage', 'update', '--check', '--yes'), ('manage', 'rollback', '--check')]:
            result = self.run_wrapper(*args)
            self.assertEqual(result.returncode, 2, (args, result.stderr))
        self.assertFalse(self.record.exists()); self.assertEqual(list(self.temp.iterdir()), [])

    def test_configuration_is_literal_and_cli_overrides_env(self):
        config = self.root / 'config'
        marker = self.root / 'must-not-exist'
        config.write_text(f'proxy_allow=$(touch {marker})\ncolor=always\n')
        env = {**self.env, 'CODEX_TERMUX_COLOR': 'never'}
        result = self.run_wrapper('--wrapper-config', str(config), '--help', env=env)
        self.assert_ok(result); self.assertFalse(marker.exists()); self.assertNotIn('\x1b', result.stdout)
        result = self.run_wrapper('--wrapper-config', str(config), '--wrapper-color', 'always', '--help', env=env)
        self.assert_ok(result); self.assertIn('\x1b', result.stdout)
        config.write_text('color=auto\ncolor=never\n')
        self.assertEqual(self.run_wrapper('--wrapper-config', str(config), '--help').returncode, 1)
        config.write_text(f'$(touch {marker})=bad\n')
        self.assertEqual(self.run_wrapper('--wrapper-config', str(config), '--help').returncode, 1)
        self.assertFalse(marker.exists())

    def test_invalid_override_never_triggers_setup_package_repair(self):
        for override in (self.root / 'absent', self.prefix / 'bin/broken'):
            if override.name == 'broken':
                override.write_text('#!' + BASH + '\nexit 42\n'); override.chmod(0o755)
            env = {**self.env, 'CODEX_TERMUX_CODEX_BIN': str(override)}
            result = self.run_wrapper('setup', '--yes', env=env)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('complete', result.stdout.lower())
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_setup_checks_working_override_without_changes(self):
        result = self.run_wrapper('setup', '--yes'); self.assert_ok(result)
        self.assertIn('Nothing installed', result.stdout)
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_fresh_setup_requests_node_and_npm_separately_then_checks_installation(self):
        # A private PATH starts with no Node/npm/curl or CA. The pkg stub supplies
        # those and an already-working Codex launcher, without a real install.
        owned_bin = self.root / 'fresh-bin'; owned_bin.mkdir()
        for command in ('uname', 'mkdir', 'ln', 'timeout'):
            os.symlink(shutil.which(command), owned_bin / command)
        (self.prefix / 'etc/tls/cert.pem').unlink()
        marker = self.root / 'pkg-args'
        pkg = owned_bin / 'pkg'
        pkg.write_text('''#!''' + BASH + '''
printf '%s\\n' "$@" >"$FIXTURE_PKG_RECORD"
ln -s "$FIXTURE_NODE" "$FIXTURE_BIN/node"
ln -s "$FIXTURE_NPM" "$FIXTURE_BIN/npm"
ln -s "$FIXTURE_CURL" "$FIXTURE_BIN/curl"
ln -s "$FIXTURE_GIT" "$FIXTURE_BIN/git"
ln -s "$FIXTURE_CODEX" "$FIXTURE_BIN/codex"
printf 'fixture-ca' >"$PREFIX/etc/tls/cert.pem"
''')
        pkg.chmod(0o755)
        env = {**self.env, 'PATH': str(owned_bin), 'FIXTURE_NODE': NODE,
               'FIXTURE_NPM': shutil.which('npm'), 'FIXTURE_CURL': shutil.which('curl'), 'FIXTURE_GIT': shutil.which('git'),
               'FIXTURE_CODEX': str(self.fake), 'FIXTURE_BIN': str(owned_bin),
               'FIXTURE_PKG_RECORD': str(marker)}
        env.pop('CODEX_TERMUX_CODEX_BIN')
        denied = self.run_wrapper('setup', env=env)
        self.assertEqual(denied.returncode, 1)
        self.assertFalse(marker.exists())
        result = self.run_wrapper('setup', '--yes', env=env)
        self.assert_ok(result)
        self.assertEqual(marker.read_text().splitlines(), ['install', '-y', 'nodejs', 'npm', 'curl', 'git', 'ca-certificates'])
        self.assertIn('Codex 0.153.4 is working', result.stdout)

    def test_dry_run_does_not_expose_prompt_or_touch_runtime(self):
        result = self.run_wrapper('--wrapper-dry-run', 'chatgpt', '--sandbox', 'danger-full-access', 'private prompt')
        self.assert_ok(result)
        self.assertIn('argument count: 3', result.stdout)
        self.assertNotIn('private prompt', result.stdout + result.stderr)
        self.assertFalse(self.record.exists()); self.assertEqual(list(self.temp.iterdir()), [])

    def test_dry_run_refuses_maintenance_before_any_install_or_probe(self):
        for args in [('setup', '--yes'), ('manage', 'update', '--yes'),
                     ('manage', 'rollback', '--yes'), ('login-api',), ('--wrapper-info',)]:
            result = self.run_wrapper('--wrapper-dry-run', *args)
            self.assertEqual(result.returncode, 2, (args, result.stderr))
        self.assertFalse(self.record.exists())
        self.assertEqual(list(self.temp.iterdir()), [])
        self.assertFalse((self.home / '.cache').exists())
        self.assertFalse((self.home / '.local').exists())

    def test_json_info_is_logo_and_color_free(self):
        result = self.run_wrapper('--wrapper-color', 'always', '--wrapper-banner', 'always', '--wrapper-info', '--json')
        self.assert_ok(result)
        report = json.loads(result.stdout)
        self.assertEqual(report['wrapper_version'], (ROOT / 'VERSION').read_text().strip())
        self.assertEqual(report['codex_version'], '0.153.4')
        self.assertNotIn('\x1b', result.stdout)
        self.assertEqual(result.stderr, '')

    def test_responsive_header_and_no_color(self):
        for width in (12, 16, 30, 66, 100):
            env = {**self.env, 'COLUMNS': str(width), 'NO_COLOR': '1'}
            for args in [('--help',), ('manage', 'server', 'help')]:
                result = self.run_wrapper('--wrapper-banner', 'always', *args, env=env)
                self.assert_ok(result)
                header = result.stdout.split('\n\n')[0]
                self.assertTrue(all(len(line) <= width for line in header.splitlines()))
                self.assertNotIn('\x1b', result.stdout)

    def test_help_uses_separate_command_option_and_description_colors(self):
        for args, command, option in [(('--help',), 'run', '--wrapper-color MODE'),
                                      (('manage', 'server', 'help'), 'start', '-w, --wait N')]:
            result = self.run_wrapper('--wrapper-color', 'always', '--wrapper-banner', 'never', *args)
            self.assert_ok(result)
            self.assertIn('\x1b[1;35mUsage\x1b[0m\n', result.stdout)
            for style, label in [('1;32', command), ('1;33', option)]:
                self.assertRegex(result.stdout, '  '+re.escape('\x1b['+style+'m'+label.ljust(27)+'\x1b[0m \x1b[37m')+r'[^\n]+\x1b\[0m\n')
            if args == ('--help',):
                for label in ('  start|stop|restart|status', '  enable|disable|is-enabled', '  logs|check|help'):
                    self.assertIn('\x1b[1;32m'+label.ljust(27)+'\x1b[0m', result.stdout)
            plain = self.run_wrapper('--wrapper-color', 'never', '--wrapper-banner', 'never', *args)
            self.assertEqual(re.sub(r'\x1b\[[0-9;]*m', '', result.stdout), plain.stdout)
        self.assertFalse(self.record.exists())

    def test_help_color_modes_in_owned_tty_and_machine_output(self):
        for args in [('--help',), ('manage', 'server', 'help')]:
            for color, extra, expected in [('auto', {}, True), ('auto', {'NO_COLOR': '1'}, False),
                                          ('auto', {'TERM': 'dumb'}, False), ('never', {}, False),
                                          ('always', {'NO_COLOR': '1', 'TERM': 'dumb'}, True)]:
                status, out = self.run_tty(['--wrapper-banner', 'never', '--wrapper-color', color, *args],
                                           {**self.env, **extra})
                self.assertEqual(status, 0, out)
                self.assertEqual('\x1b[' in out, expected, (args, color, extra))
            self.assertNotIn('\x1b', self.run_wrapper(*args).stdout)
        for args in [('manage', 'config', 'example'), ('completion', 'bash'), ('completion', 'zsh')]:
            plain = self.run_wrapper(*args)
            forced = self.run_wrapper('--wrapper-color', 'always', '--wrapper-banner', 'always', *args)
            self.assert_ok(forced)
            self.assertEqual(forced.stdout, plain.stdout)
        self.assertFalse(self.record.exists())

    def test_term_signal_cleans_proxy_and_direct_child(self):
        ready = self.root / 'ready'
        env = {**self.env, 'FIXTURE_READY': str(ready), 'FIXTURE_WAIT': '1'}
        proc = subprocess.Popen([BASH, str(WRAPPER), 'chatgpt'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 4
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(ready.exists())
            child = int(ready.read_text())
            proc.terminate(); out, err = proc.communicate(timeout=4)
            self.assertEqual(proc.returncode, 143, out + err)
            with self.assertRaises(ProcessLookupError): os.kill(child, 0)
            self.assertEqual(list(self.temp.iterdir()), [])
        finally:
            if proc.poll() is None: proc.kill(); proc.communicate()

    def test_console_group_ctrl_c_reaches_child_and_cleans_proxy(self):
        ready = self.root / 'ready'
        env = {**self.env, 'FIXTURE_READY': str(ready), 'FIXTURE_WAIT': '1'}
        proc = subprocess.Popen([BASH, str(WRAPPER), 'chatgpt'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            deadline = time.monotonic() + 4
            while not ready.exists() and time.monotonic() < deadline: time.sleep(.01)
            self.assertTrue(ready.exists())
            os.killpg(proc.pid, signal.SIGINT)
            out, err = proc.communicate(timeout=4)
            self.assertEqual(proc.returncode, 130, out + err)
            self.assertEqual(list(self.temp.iterdir()), [])
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL); proc.communicate()

    def test_console_interrupt_keeps_proxy_when_codex_stays_open(self):
        ready = self.root / 'ready'; received = self.root / 'int'
        env = {**self.env, 'FIXTURE_READY': str(ready), 'FIXTURE_WAIT': '1', 'FIXTURE_INT_CONTINUE': str(received)}
        proc = subprocess.Popen([BASH, str(WRAPPER), 'chatgpt'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            deadline = time.monotonic() + 4
            while not ready.exists() and time.monotonic() < deadline: time.sleep(.01)
            self.assertTrue(ready.exists())
            os.killpg(proc.pid, signal.SIGINT)
            while not received.exists() and time.monotonic() < deadline: time.sleep(.01)
            self.assertTrue(received.exists()); self.assertIsNone(proc.poll())
            port = int(json.loads(self.record.read_text())['proxy'].rsplit(':', 1)[1])
            with socket.create_connection(('127.0.0.1', port), timeout=2) as sock:
                sock.sendall(b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n')
                self.assertIn(b'405', sock.recv(1024))
            proc.terminate(); proc.communicate(timeout=4)
            self.assertEqual(proc.returncode, 143)
            self.assertEqual(list(self.temp.iterdir()), [])
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL); proc.communicate()

    def test_generated_completions_match_source(self):
        for shell, file in [('bash', 'codex-termux.bash'), ('zsh', '_codex-termux')]:
            result = self.run_wrapper('completion', shell); self.assert_ok(result)
            self.assertEqual(result.stdout, (ROOT / 'completions' / file).read_text())

    def test_bash_completion_routes_and_passthrough_boundary(self):
        script = r'''
source "$COMPLETION"
COMP_WORDS=(codex-termux manage up); COMP_CWORD=2
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux completion z); COMP_CWORD=2
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage self); COMP_CWORD=2
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage self-update --ch); COMP_CWORD=3
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage uninstall --color ne); COMP_CWORD=4
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage server sta); COMP_CWORD=3
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage server start --auth ch); COMP_CWORD=5
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux connect --ch); COMP_CWORD=2
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage server rest); COMP_CWORD=3
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage server logs --fo); COMP_CWORD=4
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux manage server start --backend ma); COMP_CWORD=5
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux connect --backend ru); COMP_CWORD=3
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux connect --backend runit --ch); COMP_CWORD=4
_codex_termux_complete; printf '%s\n' "${COMPREPLY[@]}"
COMP_WORDS=(codex-termux connect -- --backend ru); COMP_CWORD=4
_codex_termux_complete; printf 'literal:%s\n' "${#COMPREPLY[@]}"
COMP_WORDS=(codex-termux chatgpt manage up); COMP_CWORD=3
_codex_termux_complete; printf 'passed:%s\n' "${#COMPREPLY[@]}"
'''
        result = subprocess.run([BASH, '--noprofile', '--norc', '-c', script], env={**self.env, 'COMPLETION': str(ROOT / 'completions/codex-termux.bash')}, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'update\nzsh\nself-update\n--check\nnever\nstart\nstatus\nchatgpt\n--chatgpt\nrestart\n--follow\nmanaged\nrunit\n--chatgpt\nliteral:0\npassed:0\n')

    def completion_inventory(self):
        data = self.home / 'runtime data'
        self.env['CODEX_TERMUX_DATA_DIR'] = str(data)
        self.env['TERMUX__PREFIX'] = str(self.prefix)  # ZLE temporarily shadows PREFIX.
        self.env.pop('CODEX_TERMUX_CODEX_BIN', None)
        launcher = self.prefix / 'lib/node_modules/@openai/codex/bin/codex.js'
        launcher.parent.mkdir(parents=True)
        launcher.write_text('throw Error("completion must never launch Codex");')
        current = 'v0.179.0-' + '1'*16
        previous = 'v0.180.0-' + '2'*16
        other = 'v0.180.0-' + '3'*16
        runtimes = data / 'runtimes'
        for name in [current, previous, other, 'v0.170.0-bad', 'v00.170.0-' + 'a'*16,
                     'v0.170.0-$(touch hit)']:
            entry = runtimes / name
            entry.mkdir(parents=True)
            (entry / 'identity.json').write_text('{}')
        (runtimes / ('v0.175.0-' + 'a'*16)).symlink_to(runtimes / other)
        unsafe = runtimes / ('v0.175.0-' + 'b'*16)
        unsafe.mkdir()
        (unsafe / 'identity.json').symlink_to(runtimes / other / 'identity.json')
        (data / 'selection').write_text(f'1\n{current}\n{previous}\n')
        return current, previous, other

    def test_server_and_connect_completion_contexts(self):
        current, previous, other = self.completion_inventory()
        cases = [
            (['manage', 'list', ''], {'--json'}),
            (['manage', 'list', '--json', ''], set()),
            (['manage', 'switch', ''], {'system', current, previous, other}),
            (['manage', 'switch', previous, ''], set()),
            (['manage', 'delete', ''], {previous, other}),
            (['--wrapper-output', 'raw', 'manage', 'remove', ''], {previous, other}),
            (['manage', 'rm', ''], {previous, other}),
            (['manage', 'rm', other, ''], set()),
            (['run', 'manage', 'switch', ''], set()),
            (['delete', ''], set()),
            (['manage', 'update', ''], {'--check', '--version', '--yes'}),
            (['manage', 'update', '--check', ''], {'--json'}),
            (['manage', 'update', '--check', '--json', ''], set()),
            (['manage', 'update', '--yes', ''], {'--version'}),
            (['manage', 'update', '--version', ''], set()),
            (['manage', 'update', '--version', '0.180.0', ''], {'--yes'}),
            (['manage', 'update', '--check', '--yes', ''], set()),
            (['manage', 'update', '--check', '--check', ''], set()),
            (['manage', 'rollback', '--yes', ''], set()),
            (['manage', 'server', 'start', ''], {'--backend', '--help', '--wait', '-w', '--auth', '--port'}),
            (['manage', 'server', 'start', '--backend', 'runit', ''], {'--help', '--wait', '-w'}),
            (['manage', 'server', 'start', '--backend', 'managed', ''], {'--help', '--auth', '--port'}),
            (['manage', 'server', 'stop', '--backend', 'managed', ''], {'--help'}),
            (['manage', 'server', 'restart', '--backend', 'managed', ''], {'--help'}),
            (['manage', 'server', 'start', '--backend', 'invalid', ''], {'--help'}),
            (['manage', 'server', 'start', '--backend', '', ''], {'--help'}),
            (['manage', 'server', 'start', '--backend', 'runit', '-w', '20', ''], {'--help'}),
            (['manage', 'server', 'start', '--wait', '20', ''], {'--backend', '--help', '--auth', '--port'}),
            (['manage', 'server', 'logs', '-f', ''], {'--backend', '--help', '--lines', '-n'}),
            (['manage', 'server', 'logs', '--follow', '-n', '5', ''], {'--backend', '--help'}),
            (['manage', 'server', 'logs', '--lines', '5', ''], {'--backend', '--help', '--follow', '-f'}),
            (['manage', 'server', 'start', '--auth', ''], {'inherited', 'chatgpt'}),
            (['manage', 'server', 'start', '--backend', 'runit', '--auth', ''], set()),
            (['manage', 'server', 'start', '--backend', ''], {'runit', 'managed'}),
            (['manage', 'server', 'stop', '--backend', 'managed', '--wait', ''], set()),
            (['manage', 'server', 'start', '--port', ''], set()),
            (['manage', 'server', 'logs', '-f', '--follow', ''], set()),
            (['manage', 'server', 'start', '', ''], set()),
            (['connect', '--chatgpt', ''], {'--backend', '--', 'resume', 'fork'}),
            (['connect', '--backend', 'runit', ''], {'--chatgpt', '--', 'resume', 'fork'}),
            (['connect', '--chatgpt', '--backend', 'runit', ''], {'--', 'resume', 'fork'}),
            (['connect', '--backend', ''], {'runit', 'managed'}),
            (['connect', '--chatgpt', '--chatgpt', ''], set()),
            (['connect', '--', '--backend', ''], set()),
            (['connect', 'resume', '--backend', ''], set()),
            (['connect', '', '--backend', ''], set()),
            (['run', 'manage', 'server', 'start', ''], set()),
        ]
        bash = '''source "$COMPLETION"
COMP_WORDS=("$@"); COMP_CWORD=$((${#COMP_WORDS[@]}-1))
_codex_termux_complete
printf '%s\\n' "${COMPREPLY[@]}"
'''
        zsh = '''source "$COMPLETION"
_describe() { local array=$4 entry; for entry in "${(@P)array}"; do print -r -- "${entry%%:*}"; done; }
words=("$@"); CURRENT=${#words}
_codex_termux || true
'''
        for shell, code, file in [(BASH, bash, 'codex-termux.bash'), (ZSH, zsh, '_codex-termux')]:
            if not shell: continue  # Actual Zsh acceptance has its own explicit skip.
            for args, expected in cases:
                with self.subTest(shell=shell, args=args):
                    result = subprocess.run([shell, '-f' if shell == ZSH else '--norc', '-c', code,
                                             'fixture', 'codex-termux', *args],
                                            env={**self.env, 'COMPLETION': str(ROOT / 'completions' / file)},
                                            cwd=self.home, text=True, capture_output=True, timeout=5)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, '')
                    self.assertEqual(set(filter(None, result.stdout.splitlines())), expected)
        self.assertFalse(self.record.exists())
        self.assertFalse((self.home / 'hit').exists())

    def test_cached_update_prompt_decline_preserves_launch_and_no_update_suppresses_it(self):
        cache = self.home / '.cache/codex-termux'
        cache.mkdir(parents=True, mode=0o700)
        (cache / 'update').write_text(f'1\n{int(time.time())}\n0.999.0\n')
        env = {**self.env, 'CODEX_TERMUX_AUTO_UPDATE': 'ask'}
        env.pop('CODEX_TERMUX_CODEX_BIN')
        for no_update in (False, True):
            pid, master = pty.fork()
            if pid == 0:
                args = [BASH, str(WRAPPER)]
                if no_update: args.append('--wrapper-no-update')
                os.execve(BASH, [*args, 'chatgpt'], env)
            output = b''
            try:
                deadline = time.monotonic() + 5
                answered = False
                while time.monotonic() < deadline:
                    if select.select([master], [], [], .1)[0]:
                        try: chunk = os.read(master, 65536)
                        except OSError: break
                        if not chunk: break
                        output += chunk
                        if b'[y/N]' in output and not answered:
                            os.write(master, b'n\n'); answered = True
                _, status = os.waitpid(pid, 0)
                self.assertEqual(os.waitstatus_to_exitcode(status), 0, output)
                self.assertEqual(b'[y/N]' in output, not no_update)
                self.assertIn(b'"args":[]', output)
            finally:
                try: os.kill(pid, signal.SIGKILL)
                except ProcessLookupError: pass
                try: os.waitpid(pid, 0)
                except ChildProcessError: pass
                os.close(master)
        self.assertFalse((self.home / '.local/share/codex-termux').exists())

    def test_noninteractive_and_exec_never_prompt_or_auto_check(self):
        env = {**self.env, 'CODEX_TERMUX_AUTO_UPDATE': 'ask'}
        env.pop('CODEX_TERMUX_CODEX_BIN')
        for args in [('chatgpt',), ('chatgpt', 'exec', 'prompt'), ('login',)]:
            result = self.run_wrapper(*args, env=env); self.assert_ok(result)
            self.assertNotIn('[y/N]', result.stderr)
        self.assertFalse((self.home / '.cache/codex-termux').exists())

    @unittest.skipUnless(ZSH, 'Zsh is not installed')
    def test_zsh_completion_types_cover_command_tree(self):
        # Walk the provider's command tree, including newly added descendants.
        # Capture standard Zsh tags without executing any offered operation;
        # compare inserted words with the independently maintained Bash adapter.
        zsh = r'''
source "$COMPLETION"
_files() { print -r -- $'files\t'; }
_describe() {
  local array=$4 entry
  for entry in "${(@P)array}"; do printf '%s\t%s\n' "$2" "${entry%%:*}"; done
}
words=("$@"); CURRENT=${#words}
_codex_termux || true
'''
        bash = r'''
source "$COMPLETION"
COMP_WORDS=("$@"); COMP_CWORD=$((${#COMP_WORDS[@]}-1))
_codex_termux_complete
printf '%s\n' "${COMPREPLY[@]}"
'''
        checked = set()

        def query(args):
            checked.add(tuple(args))
            result = subprocess.run([ZSH, '-f', '-c', zsh, 'fixture', 'codex-termux', *args],
                                    env={**self.env, 'COMPLETION': str(ROOT / 'completions/_codex-termux')},
                                    cwd=self.home, capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stderr), (0, ''), args)
            self.assertNotIn('\x1b', result.stdout)
            rows = [line.split('\t', 1) for line in result.stdout.splitlines()]
            self.assertTrue(all(len(row) == 2 and row[0] in {'commands', 'options', 'values', 'files'}
                                for row in rows), (args, rows))
            if any(tag == 'files' for tag, _ in rows):
                return []  # _files retains the shell's own filename handling.
            rows = [(tag, word) for tag, word in rows if word.startswith(args[-1])]
            other = subprocess.run([BASH, '--noprofile', '--norc', '-c', bash, 'fixture',
                                    'codex-termux', *args],
                                   env={**self.env, 'COMPLETION': str(ROOT / 'completions/codex-termux.bash')},
                                   cwd=self.home, capture_output=True, text=True, timeout=5)
            self.assertEqual((other.returncode, other.stderr), (0, ''), args)
            self.assertEqual({word for _, word in rows}, set(filter(None, other.stdout.splitlines())), args)
            for tag, word in rows:
                self.assertEqual(tag == 'options', word.startswith('-'), (args, tag, word))
            return rows

        pending = [()]
        routes = set()
        while pending:
            route = pending.pop()
            if route in routes:
                continue
            self.assertLess(len(route), 5, 'completion must stop at Codex forwarding boundaries')
            routes.add(route)
            rows = query([*route, ''])
            query([*route, '--'])
            for tag, word in rows:
                if tag == 'commands':
                    pending.append((*route, word))
                elif tag == 'options':
                    query([*route, word, ''])
        self.assertTrue({(), ('manage',), ('manage', 'server'), ('manage', 'server', 'start'),
                         ('manage', 'list'), ('manage', 'switch'), ('manage', 'delete'),
                         ('manage', 'remove'), ('manage', 'rm'),
                         ('manage', 'config', 'show'), ('connect', 'resume')} <= routes)
        for args in [('--wrapper-color', ''), ('--wrapper-banner', ''), ('--wrapper-output', ''),
                     ('completion', ''), ('connect', '--backend', ''),
                     ('manage', 'server', 'start', '--backend', ''),
                     ('manage', 'server', 'start', '--auth', ''),
                     ('manage', 'self-update', '--output', ''),
                     ('manage', 'uninstall', '--color', '')]:
            rows = query(args)
            self.assertTrue(rows, args)
            self.assertEqual({tag for tag, _ in rows}, {'values'}, args)
        self.assertFalse(self.record.exists())
        self.assertEqual(list(self.home.iterdir()), [])
        self.completion_inventory()
        for operation in ('switch', 'delete', 'remove', 'rm'):
            rows = query(('manage', operation, ''))
            self.assertEqual({tag for tag, _ in rows}, {'values'}, operation)
        (self.home / 'runtime data/selection').write_text('1\ninvalid\n-\n')
        self.assertEqual(query(('manage', 'rm', '')), [])
        self.assertFalse(self.record.exists())
        print(f'Completion audit: {len(routes)} command contexts, {len(checked)} queries.', flush=True)

    @unittest.skipUnless(ZSH, 'Zsh is not installed')
    def test_zsh_dots_colors_only_during_opted_in_fzf_capture(self):
        script = r'''
fpath=("${COMPLETION:h}" $fpath)
if [[ $1 == autoload ]]; then
  autoload -Uz _codex-termux
  provider=_codex-termux
else
  source "$COMPLETION"
  provider=_codex_termux
fi
words=(codex-termux connect --backend ''); CURRENT=${#words}
curcontext=':complete:codex-termux:'
IN_FZF_TAB=1
typeset -A _dots_completion_groups
_dots_completion_owned_context() { :; }
_DOTS_COMPLETION_PROVIDERS='(_dots|_wttr)'
_describe() {
  [[ _dots == ${~_DOTS_COMPLETION_PROVIDERS} && _wttr == ${~_DOTS_COMPLETION_PROVIDERS} &&
     _foreign != ${~_DOTS_COMPLETION_PROVIDERS} && $2 == values ]] || return 1
  if [[ $provider == ${~_DOTS_COMPLETION_PROVIDERS} ]]; then print enabled; else print native; fi
}
check() {
  "$provider" || exit 1
  [[ $_DOTS_COMPLETION_PROVIDERS == '(_dots|_wttr)' ]] || exit 2
}
check
zstyle ':completion:*:*:codex-termux:*' dots-colors yes
check
curcontext=':complete:foreign:'; check
curcontext=':complete:codex-termux:'
zstyle ':completion:*:*:codex-termux:*' dots-colors no
check
zstyle ':completion:*:*:codex-termux:*' dots-colors yes
IN_FZF_TAB=0; check
IN_FZF_TAB=1; unset _dots_completion_groups; check
typeset -A _dots_completion_groups; unfunction _dots_completion_owned_context; check
'''
        for entry in ('autoload', 'source'):
            with self.subTest(entry=entry):
                result = subprocess.run(
                    [ZSH, '-f', '-c', script, 'fixture', entry],
                    env={**self.env, 'COMPLETION': str(ROOT / 'completions/_codex-termux')},
                    cwd=self.home, capture_output=True, text=True, timeout=5)
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertEqual(result.stdout.splitlines(), ['native', 'enabled'] + ['native'] * 5)
        self.assertFalse(self.record.exists())

    @unittest.skipUnless(ZSH, 'Zsh is not installed')
    def test_zsh_completion_candidates_with_real_zsh(self):
        script = r'''
autoload -Uz compinit
compinit -D -i
source "$COMPLETION"
_describe() { local array=$4; print -rl -- "${(@P)array}"; }
words=(codex-termux manage up); CURRENT=3; _codex_termux
words=(codex-termux completion z); CURRENT=3; _codex_termux
words=(codex-termux manage self-update --ch); CURRENT=4; _codex_termux
words=(codex-termux manage uninstall --dry); CURRENT=4; _codex_termux
'''
        result = subprocess.run([ZSH, '-f', '-c', script], env={**self.env, 'ZDOTDIR': str(self.home), 'COMPLETION': str(ROOT / 'completions/_codex-termux')}, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('update:Install a newer stable Codex runtime', result.stdout)
        self.assertIn('zsh:Zsh completion with descriptions', result.stdout)
        self.assertIn('self-update:Update wrapper, completion and manual', result.stdout)
        self.assertIn('--check:Compare wrapper versions only', result.stdout)
        self.assertIn('--dry-run:Preview removal', result.stdout)

    @unittest.skipUnless(ZSH, 'Zsh is not installed')
    def test_zsh_actual_tab_completion_in_owned_pty(self):
        self.actual_tab_completion(ZSH)

    def test_bash_actual_tab_completion_in_owned_pty(self):
        self.actual_tab_completion(BASH)

    def actual_tab_completion(self, shell):
        # No live dotfiles, startup files, package work or Codex discovery on Tab.
        current, previous, other = self.completion_inventory()
        completion = 'completions/_codex-termux' if shell == ZSH else 'completions/codex-termux.bash'
        args = [shell, '-f'] if shell == ZSH else [shell, '--noprofile', '--norc', '-i']
        setup = 'autoload -Uz compinit; compinit -D -i; ' if shell == ZSH else ''
        child, master = pty.fork()
        if child == 0:
            os.chdir(self.home)
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
            os.execve(shell, args, {**self.env, 'ZDOTDIR': str(self.home), 'PS1': 'CT_PROMPT> '})
        transcript = b''
        try:
            def send(text): os.write(master, text.encode())
            def until(needle, seconds=5):
                nonlocal transcript
                deadline = time.monotonic() + seconds
                while needle not in transcript and time.monotonic() < deadline:
                    if select.select([master], [], [], .1)[0]:
                        try: transcript += os.read(master, 65536)
                        except OSError: break
                self.assertIn(needle, transcript)
            until(b'CT_PROMPT>')
            send(setup + "source '" + str(ROOT / completion) + "'; function codex-termux { printf 'COMPLETED:%s\\n' \"$*\"; }; printf 'READY_MARK\\n'\n")
            # A cold compinit scans the installed fpath and can take >5 s on Android.
            until(b'READY_MARK\r\n', seconds=15)
            send('codex-termux manage up\t\n')
            until(b'COMPLETED:manage update')
            send('codex-termux manage li\t--js\t\n')
            until(b'COMPLETED:manage list --json')
            send('codex-termux manage update --ch\t--js\t\n')
            until(b'COMPLETED:manage update --check --json')
            send('codex-termux manage server star\t\n')
            until(b'COMPLETED:manage server start')
            send('codex-termux manage server start --auth ch\t\n')
            until(b'COMPLETED:manage server start --auth chatgpt')
            send('codex-termux connect --ch\t\n')
            until(b'COMPLETED:connect --chatgpt')
            send('codex-termux manage server rest\t\n')
            until(b'COMPLETED:manage server restart')
            send('codex-termux manage server logs --fo\t\n')
            until(b'COMPLETED:manage server logs --follow')
            send('codex-termux manage server start --backend ma\t\n')
            until(b'COMPLETED:manage server start --backend managed')
            send('codex-termux connect --backend ru\t--ch\t\n')
            until(b'COMPLETED:connect --backend runit --chatgpt')
            send('codex-termux manage server stop --backend managed --he\t\n')
            until(b'COMPLETED:manage server stop --backend managed --help')
            send('codex-termux manage server start --backend runit --wa\t30\n')
            until(b'COMPLETED:manage server start --backend runit --wait 30')
            send('codex-termux --wrapper-output pre\tmanage server status\n')
            until(b'COMPLETED:--wrapper-output pretty manage server status')
            send('codex-termux manage self-update --output ra\t\n')
            until(b'COMPLETED:manage self-update --output raw')
            send('codex-termux manage switch v0.179\t\n')
            until(f'COMPLETED:manage switch {current}'.encode())
            if shutil.which('fzf', path=self.env['PATH']):
                for action in ('switch', 'delete', 'remove', 'rm', 'cancel'):
                    command = 'rm' if action == 'cancel' else action
                    transcript = b''
                    send(f'codex-termux manage {command} \t')
                    until(other.encode())
                    if action == 'cancel':
                        send('\x1b')
                        selected = ''
                    else:
                        send('22222222')
                        until(b'1/4' if action == 'switch' else b'1/2')
                        send('\r')
                        selected = previous + ' '
                    until(b'\x1b[?1049l')
                    # A suffix typed before Enter proves Tab only edited the line.
                    send(' sentinel\r')
                    until(f'COMPLETED:manage {command} {selected}sentinel'.encode())
            send('exit\n')
            _, status = os.waitpid(child, 0)
            self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        finally:
            try: os.kill(child, signal.SIGKILL)
            except ProcessLookupError: pass
            try: os.waitpid(child, 0)
            except ChildProcessError: pass
            os.close(master)


if __name__ == '__main__':
    unittest.main(verbosity=2)
