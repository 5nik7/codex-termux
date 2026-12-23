#!/usr/bin/env python3
"""Runtime management and TUI routing in private roots, with fake npm/HTTPS."""
import json
import os
import platform
import pty
import select
import shutil
import signal
import termios
import time
import unittest

import test_wrapper as base


class RuntimeCLI(unittest.TestCase):
    tearDown = base.WrapperTests.tearDown
    run_wrapper = base.WrapperTests.run_wrapper
    assert_ok = base.WrapperTests.assert_ok

    def setUp(self):
        base.WrapperTests.setUp(self)
        del self.env['CODEX_TERMUX_CODEX_BIN']
        self.arch = 'arm64' if platform.machine() in ('aarch64', 'arm64') else 'x64'
        self.data = self.root / 'data'
        self.data.mkdir(0o700)
        (self.data / 'runtimes').mkdir(0o700)
        self.selection = self.data / 'selection'
        self.old = self.runtime('0.179.0', 'a')
        self.new = self.runtime('0.180.0', 'b')
        self.copy = self.runtime('0.180.0', 'c')
        self.choose(self.old, self.copy)
        self.npm_calls = self.root / 'npm.called'
        self.env.update(CODEX_TERMUX_DATA_DIR=str(self.data), MOCK_LATEST='0.180.0',
                        MOCK_NPM_CALLS=str(self.npm_calls), NO_COLOR='1')
        # Only the embedded Node helper sees this test preloader. Replace the
        # HTTPS transport, keeping real metadata validation, cache and locking.
        mock = self.root / 'registry.cjs'
        processes = json.dumps(str(base.ROOT / 'tests/fixture-processes.cjs'))
        mock.write_text(f"require({processes});\n" + r"""
const https = require('node:https'), events = require('node:events');
https.get = (url, options, start) => {
  const req = new events.EventEmitter();
  req.destroy = () => {};
  const name = '@openai/codex', version = process.env.MOCK_LATEST;
  const native = arch => 'npm:' + name + '@' + version + '-linux-' + arch;
  setImmediate(() => {
    if (version === 'offline') return req.emit('error', new Error('mock outage'));
    const stream = new events.EventEmitter();
    stream.statusCode = 200; start(stream);
    stream.emit('data', Buffer.from(JSON.stringify({name, version, bin: {codex:'bin/codex.js'},
      optionalDependencies: {'@openai/codex-linux-arm64':native('arm64'), '@openai/codex-linux-x64':native('x64')}})));
    stream.emit('end');
  });
  return req;
};
""")
        node = self.prefix / 'bin/node'
        node.write_text(f'#!{base.BASH}\nif [[ $1 == - ]]; then set -- --require "{mock}" "$@"; fi\n'
                        f'exec "{base.NODE}" "$@"\n')
        node.chmod(0o700)
        npm = self.prefix / 'bin/npm'
        npm.write_text(f'#!{base.BASH}\n: > "$MOCK_NPM_CALLS"\nexit 42\n')
        npm.chmod(0o700)

    def runtime(self, version, suffix):
        ident = 'v' + version + '-' + suffix * 16 if suffix else 'system'
        root = self.data / 'runtimes' / ident if suffix else self.prefix / 'lib'
        root.mkdir(0o700)
        if suffix:
            (root / 'identity.json').write_text(json.dumps(dict(schema_version=1, version=version, arch=self.arch)))
        packages = root / 'node_modules/@openai'
        launcher = packages / 'codex/bin/codex.js'
        launcher.parent.mkdir(parents=True)
        launcher.write_text(base.FAKE.replace('0.153.4', version))
        name = '@openai/codex'
        native = 'codex-linux-' + self.arch
        (packages / 'codex/package.json').write_text(json.dumps(dict(name=name, version=version,
            optionalDependencies={'@openai/' + native: f'npm:{name}@{version}-linux-{self.arch}'},
            bin=dict(codex='bin/codex.js'))))
        triple = 'aarch64' if self.arch == 'arm64' else 'x86_64'
        binary = packages / native / 'vendor' / (triple + '-unknown-linux-musl') / 'bin/codex'
        binary.parent.mkdir(parents=True)
        binary.write_text('fixture')
        binary.chmod(0o700)
        (packages / native / 'package.json').write_text(json.dumps(dict(name=name, version=version+'-linux-'+self.arch)))
        return ident

    def choose(self, current, previous):
        self.selection.write_text(f'1\n{current}\n{previous}\n')

    def state(self):
        return self.selection.read_text().splitlines()[1:]

    def tty(self, *args, replies=(), env=None, expected=0):
        pid, master = pty.fork()
        if pid == 0:
            termios.tcsetwinsize(0, (24, 90))
            os.chdir(self.root)
            os.execve(base.BASH, [base.BASH, str(base.WRAPPER), *args], env or self.env)
        output = b''
        pending = list(replies)
        offset = 0
        try:
            end = time.monotonic() + 15
            while time.monotonic() < end:
                if select.select([master], [], [], .1)[0]:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    output += chunk
                    if b'\x1b[6n' in chunk:
                        os.write(master, b'\x1b[1;1R' * chunk.count(b'\x1b[6n'))
                    if pending and pending[0][0] in output[offset:]:
                        _, reply = pending.pop(0)
                        offset = len(output)
                        os.write(master, reply)
            else:
                self.fail(('PTY timeout', args, output[-450:]))
            _, status = os.waitpid(pid, 0)
            pid = None
            self.assertEqual(os.waitstatus_to_exitcode(status), expected, output[-600:])
            self.assertFalse(pending, (pending, output[-450:]))
            return output
        finally:
            if pid:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(pid, 0)
            os.close(master)

    def test_inventory_switch_and_passthrough(self):
        inventory = self.run_wrapper('--wrapper-color', 'always', 'manage', 'list', '--json')
        self.assert_ok(inventory)
        rows = json.loads(inventory.stdout)
        self.assertEqual([r['id'] for r in rows['runtimes'] if r['version'] == '0.180.0'], [self.new, self.copy])
        self.assertFalse(self.record.exists())
        for operation in ['switch', 'delete', 'remove', 'rm']:
            ambiguous = self.run_wrapper('manage', operation, '0.180.0')
            self.assertIn('ambiguous', ambiguous.stderr)
            self.assertIn(self.copy, ambiguous.stderr)
            self.assertNotEqual(self.run_wrapper('manage', operation).returncode, 0)
            self.assertEqual(self.run_wrapper('manage', operation, '../other').returncode, 2)
        self.assertEqual(self.state(), [self.old, self.copy])
        self.assert_ok(self.run_wrapper('manage', 'switch', self.new))
        self.assertEqual(self.state(), [self.new, self.old])
        self.assert_ok(self.run_wrapper('manage', 'switch', self.new))
        self.assertEqual(self.state(), [self.new, self.old])
        self.assert_ok(self.run_wrapper('manage', 'rollback', '--yes'))
        self.assertEqual(self.state(), [self.old, self.new])
        self.assert_ok(self.run_wrapper('delete', 'session-fixture'))
        self.assertEqual(json.loads(self.record.read_text())['args'], ['delete', 'session-fixture'])
        self.assertFalse(self.npm_calls.exists())

    def test_delete_confirmations_and_aliases(self):
        for action in ['delete', 'remove', 'rm']:
            self.tty('manage', action, self.new, replies=[(b'[y/N]', b'\r')])
            self.assertTrue((self.data / 'runtimes' / self.new).is_dir())
        self.assertNotEqual(self.run_wrapper('manage', 'rm', self.old, input='y\n').returncode, 0)
        self.assertNotEqual(self.run_wrapper('manage', 'rm', self.new, input='y\n').returncode, 0)
        answer = [(b'[y/N]', b'y\r')]
        self.tty('manage', 'remove', self.copy, replies=answer + [(b'clears rollback', b'n\r')])
        self.assertEqual(self.state(), [self.old, self.copy])
        self.tty('manage', 'rm', self.copy, replies=answer + [(b'clears rollback', b'y\r')])
        self.assertFalse((self.data / 'runtimes' / self.copy).exists())
        self.assertEqual(self.state(), [self.old, '-'])
        self.tty('manage', 'delete', '0.180.0', replies=answer)
        self.assertFalse((self.data / 'runtimes' / self.new).exists())

    @unittest.skipUnless(shutil.which('fzf'), 'fzf unavailable')
    def test_actual_picker_select_and_cancel(self):
        self.tty('manage', 'rm', replies=[(b'Codex delete', b'\x1b')])
        self.assertEqual(self.state(), [self.old, self.copy])
        self.tty('manage', 'switch', replies=[(b'Codex switch', b'\r')])
        self.assertEqual(self.state(), [self.new, self.old])
        self.tty('manage', 'remove', replies=[(b'Codex delete', b'\r'), (b'[y/N]', b'y\r'),
                                               (b'clears rollback', b'y\r')])
        self.assertFalse((self.data / 'runtimes' / self.old).exists())
        self.assertEqual(self.state(), [self.new, '-'])

    def test_update_check_modes(self):
        result = self.run_wrapper('manage', 'update', '--check', input='y\n')
        self.assert_ok(result)
        self.assertIn('To install', result.stdout)
        result = self.tty('manage', 'update', '--check', '--json')
        self.assertEqual(json.loads(result), dict(schema_version=1, installed='0.179.0', latest='0.180.0',
                                                 update_available=True))
        for response in (b'n\r', b'invalid\r', b'\x04'):
            self.tty('manage', 'update', '--check', replies=[(b'[Y/n]', response)])
            self.assertEqual(self.state(), [self.old, self.copy])
        self.tty('manage', 'update', '--check', replies=[(b'[Y/n]', b'\r')])
        self.assertEqual(self.state(), [self.copy, self.old])
        self.assertNotIn(b'[Y/n]', self.tty('manage', 'update', '--check'))
        self.assertFalse(self.npm_calls.exists())

    def test_bare_update_scripts_installed_reuse_and_no_downgrade(self):
        self.assert_ok(self.run_wrapper('manage', 'update'))
        self.assertEqual(self.state(), [self.copy, self.old])
        self.choose(self.old, '-')
        self.assertNotIn(b'[Y/n]', self.tty('manage', 'update'))
        self.assertEqual(self.state(), [self.new, self.old])
        self.env['MOCK_LATEST'] = '0.99.0'
        self.assertNotIn(b'[Y/n]', self.tty('manage', 'update', '--check'))
        self.assert_ok(self.run_wrapper('manage', 'update', '--yes'))
        self.assertFalse(self.npm_calls.exists())
        self.assertEqual(self.state(), [self.new, self.old])
        self.env['MOCK_LATEST'] = 'offline'
        self.assertNotEqual(self.run_wrapper('manage', 'update').returncode, 0)
        self.assertEqual(self.state(), [self.new, self.old])

    def test_update_fresh_install_failure_and_pin_consent(self):
        self.env['MOCK_LATEST'] = '0.181.0'
        for args in [('manage', 'update'), ('setup',)]:
            self.tty(*args, '--version', '0.181.0', replies=[(b'[y/N]', b'n\r')])
            self.assertFalse(self.npm_calls.exists())
        self.assertNotEqual(self.run_wrapper('manage', 'update').returncode, 0)
        self.assertTrue(self.npm_calls.exists())
        self.assertEqual(self.state(), [self.old, self.copy])

    def test_tui_version_gate_and_explicit_overrides(self):
        self.choose(self.new, self.old)
        for args in [(), ('chatgpt', '--no-daemon'), ('run', '-C', 'here', 'resume', '--last'),
                     ('agents',), ('fork', 'example'), ('resume', '--', '--config', 'log_dir=literal')]:
            self.tty(*args)
            forwarded = list(args[1:] if args and args[0] in ('run', 'chatgpt') else args)
            self.assertEqual(json.loads(self.record.read_text())['args'], ['-c', 'log_dir="/dev/null"', *forwarded])
        for args in [('run', 'app-server'), ('run', 'exec', 'x'), ('chatgpt', '--config=log_dir=/tmp/explicit'),
                     ('chatgpt', '--unknown'), ('run', 'resume', '--help'), ('run', 'delete', 'session')]:
            self.tty(*args)
            self.assertEqual(json.loads(self.record.read_text())['args'], list(args[1:]))
        self.assert_ok(self.run_wrapper('chatgpt', '--no-daemon'))
        self.assertEqual(json.loads(self.record.read_text())['args'], ['--no-daemon'])
        self.choose(self.old, self.new)
        self.tty('run')
        self.assertEqual(json.loads(self.record.read_text())['args'], [])
        self.runtime('0.180.0', None)
        self.assert_ok(self.run_wrapper('manage', 'switch', 'system'))
        self.tty('chatgpt')
        self.assertEqual(json.loads(self.record.read_text())['args'], ['-c', 'log_dir="/dev/null"'])
        error = self.tty('run', expected=159, env={**self.env, 'FIXTURE_EXIT':'159'})
        self.assertIn(b'manage rollback', error)


if __name__ == '__main__':
    unittest.main()
