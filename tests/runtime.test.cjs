'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const net = require('node:net');
const events = require('node:events');
const { spawn, spawnSync } = require('node:child_process');
const visiblePIDs = require('./fixture-processes.cjs');
const processFixture = require.resolve('./fixture-processes.cjs');
const rt = require('../src/runtime.cjs');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'codex-termux-tests-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}
function expiredRecord(server = 'codex_apps', time = new Date().toISOString()) {
  return time + ' ERROR codex_rmcp_client::event_notification_transport: ' + server + ': unexpected server response: HTTP 401: {\n' +
    '  "error": {"code": "token_expired", "message": "private-fixture-never-echo"}\n}\n';
}
test('auth evidence requires an MCP warning/error, HTTP 401 and the exact expiry code', () => {
  const record = expiredRecord();
  assert.equal(rt.authLogEvidence(record).server, 'codex_apps');
  assert.equal(rt.authLogEvidence(expiredRecord('')).server, null);
  assert.equal(rt.authLogEvidence(record.replace(' ERROR ', ' INFO ')), null);
  assert.equal(rt.authLogEvidence(record.replace('HTTP 401', 'HTTP 403')), null);
  assert.equal(rt.authLogEvidence(record.replace('token_expired', 'invalid_api_key')), null);
  assert.equal(rt.authLogEvidence(record.replace('codex_rmcp_client::event_notification_transport', 'user_tool')), null);
  const info = new Date().toISOString() + ' INFO codex_core::tools: prompt mentions HTTP 401 {"code":"token_expired"} codex_apps\n';
  assert.equal(rt.authLogEvidence(info), null);
  assert.equal(rt.authLogEvidence(record.split('HTTP 401')[0] + '\n' + info), null);
  assert.equal(rt.authLogEvidence(record, Date.now() + 60000), null);
  assert.equal(rt.authLogEvidence(record.replace(' ERROR ', ' \x1b[31mERROR\x1b[0m ')).server, 'codex_apps');
  assert.equal(rt.authLogEvidence(record.replaceAll('"', '\\"')).server, 'codex_apps');
});
test('automatic auth scan ignores old bytes and detects new errors without leaking records', t => {
  const file = path.join(fixture(t), 'codex-tui.log');
  fs.writeFileSync(file, expiredRecord());
  const before = rt.authLogSnapshot(file);
  assert.equal(rt.checkAuthLog(file, before).status, 'no_match');
  fs.appendFileSync(file, expiredRecord());
  const result = rt.checkAuthLog(file, before);
  assert.equal(result.status, 'expired_token_logged');
  assert.equal(result.authentication_verified, false);
  assert.equal(JSON.stringify(result).includes('private-fixture'), false);
  assert.equal(JSON.stringify(result).includes(file), false);
});
test('auth scan supports a newly created log and skips rotation/truncation', t => {
  const file = path.join(fixture(t), 'codex-tui.log');
  const missing = rt.authLogSnapshot(file);
  assert.equal(missing.kind, 'missing');
  fs.writeFileSync(file, expiredRecord());
  assert.equal(rt.checkAuthLog(file, missing).status, 'expired_token_logged');
  const before = rt.authLogSnapshot(file);
  fs.renameSync(file, file + '.old');
  fs.writeFileSync(file, expiredRecord());
  assert.equal(rt.checkAuthLog(file, before).status, 'unavailable');
  const current = rt.authLogSnapshot(file);
  fs.truncateSync(file, 0);
  assert.equal(rt.checkAuthLog(file, current).status, 'unavailable');
});
test('auth scanner is bounded and separates startup bytes from explicit saved-log tail', t => {
  const file = path.join(fixture(t), 'codex-tui.log');
  const before = rt.authLogSnapshot(file);
  fs.writeFileSync(file, expiredRecord() + new Date().toISOString() + ' INFO codex_core: ' + 'x'.repeat(300000) + '\n');
  assert.equal(rt.checkAuthLog(file, before).status, 'expired_token_logged');
  assert.equal(rt.checkAuthLog(file).status, 'no_match');
  fs.appendFileSync(file, expiredRecord());
  assert.equal(rt.checkAuthLog(file).status, 'expired_token_logged');
});
test('auth scanner refuses special files, symlinks and auth.json without blocking', { timeout: 3000 }, t => {
  const root = fixture(t), file = path.join(root, 'codex-tui.log');
  fs.writeFileSync(file, expiredRecord());
  const link = path.join(root, 'link'); fs.symlinkSync(file, link);
  const fifo = path.join(root, 'fifo');
  assert.equal(spawnSync('mkfifo', [fifo]).status, 0);
  const credentials = path.join(root, 'auth.json'); fs.writeFileSync(credentials, expiredRecord());
  for (const item of [root, link, fifo, credentials, 'relative.log']) {
    assert.equal(rt.checkAuthLog(item).status, 'unavailable');
    assert.equal(rt.authLogSnapshot(item).kind, 'unavailable');
  }
  assert.equal(rt.checkAuthLog(path.join(root, 'absent')).status, 'unavailable');
  assert.equal(rt.checkAuthLog(file, { kind: 'present', size: -1, started: Date.now() }).status, 'unavailable');
});
function meta(v = '0.153.4', arch = 'arm64') {
  return { version: v, arch, native: `@openai/codex-linux-${arch}`, alias: `npm:@openai/codex@${v}-linux-${arch}` };
}
function upstream(v = '0.153.4', arch = 'arm64') {
  const m = meta(v, arch);
  return { name: '@openai/codex', version: v, bin: { codex: 'bin/codex.js' }, optionalDependencies: { [m.native]: m.alias } };
}
const launcherPath = 'node_modules/@openai/codex/bin/codex.js';
const binaryPath = 'node_modules/@openai/codex-linux-arm64/vendor/aarch64-unknown-linux-musl/bin/codex';
function packageFixture(root, m, options = {}) {
  const base = path.join(root, 'node_modules/@openai');
  const binary = path.join(base, `codex-linux-${m.arch}/vendor/${m.arch === 'arm64' ? 'aarch64' : 'x86_64'}-unknown-linux-musl/bin/codex`);
  fs.mkdirSync(path.dirname(binary), { recursive: true, mode: 0o700 });
  fs.mkdirSync(path.join(base, 'codex/bin'), { recursive: true, mode: 0o700 });
  fs.writeFileSync(path.join(base, 'codex/package.json'), JSON.stringify(upstream(m.version, m.arch)), { mode: 0o600 });
  fs.writeFileSync(path.join(root, launcherPath), `console.log('codex-cli ${m.version}');`, { mode: 0o700 });
  fs.writeFileSync(binary, '// native fixture', { mode: 0o700 });
  fs.writeFileSync(path.join(base, `codex-linux-${m.arch}/package.json`), JSON.stringify({
    name: '@openai/codex', version: options.badNative ? '0.0.0' : `${m.version}-linux-${m.arch}`
  }), { mode: 0o600 });
  return path.join(root, launcherPath);
}
async function addRuntime(data, version) {
  await rt.install(data, meta(version), {}, fakeInstall(meta(version)));
  return rt.selection(data).current;
}
function fakeInstall(m, options = {}) {
  let probes = 0;
  const calls = [];
  function run(command, args, opts) {
    calls.push({ command, args, opts });
    if (args[0] === 'install') {
      if (options.npmFail) return { status: 1, stdout: '', stderr: 'private token must not be printed' };
      packageFixture(args[args.indexOf('--prefix') + 1], m, options);
      return { status: 0, stdout: '' };
    }
    probes++;
    if (probes === options.failProbe) return { status: 1, stdout: '' };
    return { status: 0, stdout: `codex-cli ${m.version}\n` };
  }
  return { run, calls };
}
test('strict versions and numeric comparison reject injection and prereleases', () => {
  assert.equal(rt.newer('0.155.0', '0.99.9'), true);
  assert.equal(rt.newer('0.153.4', '0.153.4'), false);
  for (const bad of ['01.2.3', '../oops', '1.2.3;touch', '1.2.3-beta', '999999999.2.3']) assert.throws(() => rt.stable(bad));
});
test('metadata requires an exact platform alias and known launcher layout', async () => {
  const a = await rt.metadata('0.153.4', 'arm64', async () => upstream());
  assert.deepEqual(a, meta());
  for (const item of [{ ...upstream(), version: '0.153.5' }, { ...upstream(), optionalDependencies: {} }, { ...upstream(), dependencies: { unexpected: '*' } }]) {
    await assert.rejects(rt.metadata('0.153.4', 'arm64', async () => item));
  }
});
test('check updates private cache; a failed check preserves prior cache', async t => {
  const dir = path.join(fixture(t), 'cache');
  await rt.checkUpdate(dir, 'arm64', async () => upstream());
  const prior = fs.readFileSync(path.join(dir, 'update'));
  assert.match(prior.toString(), /^1\n\d+\n0\.153\.4\n$/);
  assert.equal(fs.statSync(path.join(dir, 'update')).mode & 0o777, 0o600);
  await assert.rejects(rt.checkUpdate(dir, 'arm64', async () => { throw Error('offline'); }));
  assert.deepEqual(fs.readFileSync(path.join(dir, 'update')), prior);
  assert.equal(fs.existsSync(path.join(dir, 'check.lock')), false);
});
test('staged install pins both packages, disables scripts, probes relocated runtime, activates atomically', async t => {
  const data = path.join(fixture(t), 'data'), fake = fakeInstall(meta());
  await rt.install(data, meta(), { node: '/native/node', npm: '/native/npm' }, fake);
  const selected = rt.selection(data);
  assert.match(selected.current, /^v0\.153\.4-[a-f0-9]{16}$/);
  assert.equal(selected.previous, 'system');
  assert.equal(fake.calls.length, 3);
  const npm = fake.calls[0];
  for (const arg of ['--ignore-scripts', '--omit=optional', '--force', '@openai/codex@0.153.4', '@openai/codex-linux-arm64@npm:@openai/codex@0.153.4-linux-arm64']) assert.ok(npm.args.includes(arg));
  assert.ok(fake.calls[1].args[0].includes('.install-'));
  assert.ok(fake.calls[2].args[0].includes('/runtimes/'));
  assert.equal(fs.existsSync(path.join(data, 'update.lock')), false);
  assert.equal(fs.readdirSync(data).some(p => p.startsWith('.install-')), false);
});
test('npm failure, corrupt package, and each smoke-test failure preserve active runtime', async t => {
  for (const options of [{ npmFail: true }, { badNative: true }, { failProbe: 1 }, { failProbe: 2 }]) {
    const data = path.join(fixture(t), 'data');
    const first = fakeInstall(meta()); await rt.install(data, meta(), {}, first);
    const before = fs.readFileSync(path.join(data, 'selection'));
    await assert.rejects(rt.install(data, meta('0.154.0'), {}, fakeInstall(meta('0.154.0'), options)));
    assert.deepEqual(fs.readFileSync(path.join(data, 'selection')), before);
    assert.equal(fs.readdirSync(path.join(data, 'runtimes')).length, 1);
    assert.equal(fs.existsSync(path.join(data, 'update.lock')), false);
  }
});
test('update lock refuses concurrency without changing lock or selection', async t => {
  const data = path.join(fixture(t), 'data'); fs.mkdirSync(data, { mode: 0o700 });
  fs.mkdirSync(path.join(data, 'update.lock'));
  await assert.rejects(rt.install(data, meta(), {}, fakeInstall(meta())), /another update/);
  assert.equal(fs.existsSync(path.join(data, 'update.lock')), true);
  assert.equal(fs.existsSync(path.join(data, 'selection')), false);
});
test('rollback validates the prior selection; a failed probe changes nothing', async t => {
  const data = path.join(fixture(t), 'data');
  const launcher = packageFixture(path.join(fixture(t), 'system'), meta());
  await rt.install(data, meta(), {}, fakeInstall(meta()));
  const before = fs.readFileSync(path.join(data, 'selection'));
  await assert.rejects(rt.rollback(data, launcher, { arch: 'arm64' }, fakeInstall(meta(), { failProbe: 1 })));
  assert.deepEqual(fs.readFileSync(path.join(data, 'selection')), before);
  await rt.rollback(data, launcher, { arch: 'arm64' }, fakeInstall(meta()));
  const current = rt.selection(data);
  assert.equal(current.current, 'system');
  assert.match(current.previous, /^v0.153.4-/);
});
test('inventory is read-only, distinguishes duplicates including system, and keeps machine output literal', async t => {
  const root = fixture(t), data = path.join(root, 'data');
  const system = packageFixture(path.join(root, 'system'), meta('0.180.0'));
  assert.equal(rt.inventory(data, 'arm64', system).runtimes[0].id, 'system');
  assert.ok(!fs.existsSync(data));
  const other = await addRuntime(data, '0.180.0');
  const previous = await addRuntime(data, '0.180.0');
  const current = await addRuntime(data, '0.179.0');
  const list = rt.inventory(data, 'arm64', system);
  assert.equal(list.current, current);
  assert.equal(list.previous, previous);
  assert.equal(list.runtimes.length, 4);
  assert.ok(list.runtimes.every(item => item.valid));
  assert.deepEqual(rt.candidates(list, 'delete').map(item => item.id), [other, previous].sort());
  assert.deepEqual(rt.candidates(list, 'switch').map(item => item.id), [other, previous].sort().concat('system'));
  for (const operation of ['switch', 'delete']) {
    assert.throws(() => rt.candidates(list, operation, '0.180.0'), error =>
      [other, previous, 'system'].every(id => error.message.includes(id)));
    assert.throws(() => rt.candidates(list, operation, '../evil'));
    assert.throws(() => rt.candidates(list, operation, '1.0.0'), /not installed/);
    assert.equal(rt.candidates(list, operation, previous)[0].id, previous);
  }
  assert.equal(rt.candidates(list, 'switch', 'v0.179.0')[0].id, current);
  assert.throws(() => rt.candidates(list, 'delete', current), /cannot delete/);
  assert.throws(() => rt.candidates(list, 'delete', 'system'), /cannot delete/);
  const cli = (...args) => spawnSync(process.execPath,
    ['--require', processFixture, require.resolve('../src/runtime.cjs'), 'inventory', data, 'arm64', system, ...args],
    { env: { HOME: root, CODEX_TERMUX_UI_OUTPUT: 'pretty', CODEX_TERMUX_UI_COLOR: 'always' }, encoding: 'utf8' });
  assert.deepEqual(JSON.parse(cli('json').stdout), list);
  const fields = cli('delete', previous).stdout.trimEnd().split('\t');
  assert.equal(fields.length, 4);
  assert.match(fields[1], /previous/);
  assert.ok(!fields[1].includes('\x1b'));
  assert.deepEqual([fields[0], fields[2], fields[3]], [previous, current, previous]);
});
test('switch and rollback validate exact pairs, probe versions, preserve old targets and reject stale choices', async t => {
  const data = fixture(t), system = packageFixture(path.join(data, 'system'), meta('0.178.0'));
  const first = await addRuntime(data, '0.180.0'), second = await addRuntime(data, '0.179.0');
  const old = rt.selection(data);
  await assert.rejects(rt.switchRuntime(data, 'arm64', system, first, old, {}, fakeInstall(meta('0.111.0'))), /version smoke/);
  await assert.rejects(rt.switchRuntime(data, 'x64', system, first, old), /identity/);
  await assert.rejects(rt.switchRuntime(data, 'arm64', null, 'system', old), /unavailable/);
  assert.deepEqual(rt.selection(data), old);
  await rt.switchRuntime(data, 'arm64', system, first, old);
  assert.deepEqual(rt.selection(data), { current: first, previous: second });
  await assert.rejects(rt.switchRuntime(data, 'arm64', system, 'system', old), /selection changed/);
  await rt.switchRuntime(data, 'arm64', system, first, rt.selection(data));
  assert.deepEqual(rt.selection(data), { current: first, previous: second });
  await rt.switchRuntime(data, 'arm64', system, 'system', rt.selection(data));
  assert.deepEqual(rt.selection(data), { current: 'system', previous: first });
  await rt.rollback(data, system, { arch: 'arm64' });
  assert.deepEqual(rt.selection(data), { current: first, previous: 'system' });
});
test('latest update reuses previous then matching IDs, skipping unhealthy copies before staging a new pair', async t => {
  const data = fixture(t), release = meta('0.180.0');
  const ids = [await addRuntime(data, release.version), await addRuntime(data, release.version)].sort();
  const previous = await addRuntime(data, release.version);
  const current = await addRuntime(data, '0.179.0');
  const options = { expectedCurrent: current, npm: '' };
  const first = fakeInstall(release);
  assert.ok((await rt.install(data, release, options, first)).reused);
  assert.deepEqual(rt.selection(data), { current: previous, previous: current });
  assert.equal(first.calls.length, 1);
  await assert.rejects(rt.install(data, release, options, first), /selection changed/);
  await assert.rejects(rt.install(data, meta('0.174.0'), { expectedCurrent: previous }, first), /newer/);
  await rt.rollback(data, '', { arch: 'arm64' });
  const fallback = fakeInstall(release, { failProbe: 1 });
  await rt.install(data, release, options, fallback);
  assert.deepEqual(rt.selection(data), { current: ids[0], previous: current });
  assert.equal(fallback.calls.length, 2);
  await rt.rollback(data, '', { arch: 'arm64' });
  for (const id of [...ids, previous]) fs.unlinkSync(path.join(data, 'runtimes', id, 'identity.json'));
  const old = rt.selection(data);
  await assert.rejects(rt.install(data, release, options), /npm is required/);
  assert.deepEqual(rt.selection(data), old);
  const fresh = fakeInstall(release);
  await rt.install(data, release, { expectedCurrent: current }, fresh);
  assert.equal(fresh.calls[0].args[0], 'install');
  assert.equal(rt.selection(data).previous, current);
  assert.equal(fs.readdirSync(path.join(data, 'runtimes')).length, 5);
});
test('deletion rejects active, system, stale, locked, tampered and unsafe runtime entries', async t => {
  const data = fixture(t), id = await addRuntime(data, '0.180.0');
  const current = await addRuntime(data, '0.179.0'), expected = rt.selection(data);
  const root = path.join(data, 'runtimes', id);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', 'system', expected), /system/);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', current, expected), /current/);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, { current, previous: '-' }), /selection changed/);
  fs.mkdirSync(path.join(data, 'update.lock'));
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, expected), /another update/);
  fs.rmdirSync(path.join(data, 'update.lock'));
  fs.writeFileSync(path.join(root, 'foreign'), 'unowned');
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, expected), /unexpected files/);
  fs.unlinkSync(path.join(root, 'foreign'));
  fs.chmodSync(root, 0o755);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, expected), /0700/);
  fs.chmodSync(root, 0o700);
  const original = path.join(data, 'outside');
  fs.renameSync(path.join(root, 'node_modules'), original);
  fs.symlinkSync(original, path.join(root, 'node_modules'));
  assert.ok(!rt.inventory(data, 'arm64', null).runtimes.find(item => item.id === id).valid);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, expected), /unsafe/);
  await assert.rejects(rt.rollback(data, '', { arch: 'arm64' }), /unsafe/);
  assert.ok(fs.existsSync(path.join(original, '@openai/codex/package.json')));
  assert.deepEqual(rt.selection(data), expected);
});
test('deletion detects other managed server homes, uncertain state, and a live executable without reading its arguments', async t => {
  const data = fixture(t), id = await addRuntime(data, '0.180.0');
  await addRuntime(data, '0.179.0');
  const old = rt.selection(data), root = path.join(data, 'runtimes', id);
  const active = path.join(data, 'servers', 'a'.repeat(32), 'active');
  fs.mkdirSync(active, { mode: 0o700, recursive: true });
  const target = () => rt.inventory(data, 'arm64', null).runtimes.find(item => item.id === id);
  assert.ok(target().protected);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old));
  const command = [process.execPath, path.join(root, launcherPath)];
  fs.writeFileSync(path.join(active, 'launch.json'), JSON.stringify({ command }), { mode: 0o600 });
  assert.ok(target().running);
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /running/);
  fs.rmSync(active, { recursive: true });
  const bash = spawnSync('bash', ['--noprofile', '--norc', '-c', 'type -P bash'],
    { encoding: 'utf8', env: { PATH: process.env.PATH, HOME: data } }).stdout.trim();
  const executable = path.join(root, binaryPath);
  fs.copyFileSync(bash, executable);
  const child = spawn(executable, ['--noprofile', '--norc', '-c', 'echo ready; read -r -t 10 value'], { env: { HOME: data } });
  visiblePIDs.add(String(child.pid));
  try {
    const ready = await Promise.race([events.once(child.stdout, 'data'), events.once(child, 'exit')]);
    assert.equal(String(ready[0]).trim(), 'ready');
    // An unreadable same-user process must prevent deletion even when
    // the main binary cannot be positively identified as running.
    const stat = fs.statSync;
    try {
      fs.statSync = (file, ...args) => {
        if (file === `/proc/${child.pid}/exe`) throw Object.assign(Error('hidden'), { code: 'EACCES' });
        return stat(file, ...args);
      };
      assert.ok(target().protected);
      await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /cannot verify runtime usage/);
      assert.deepEqual(rt.selection(data), old);
    } finally { fs.statSync = stat; }
    assert.ok(target().running);
    await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /running/);
    // The process continues to own its inode even after its path changes.
    fs.renameSync(executable, path.join(path.dirname(executable), 'codex-code-mode-host'));
    fs.copyFileSync(bash, executable);
    assert.ok(target().running);
    await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /running/);
    assert.deepEqual(rt.selection(data), old);
  } finally {
    visiblePIDs.delete(String(child.pid));
    child.stdin.end();
    if (child.exitCode === null && child.signalCode === null) await events.once(child, 'exit');
  }
  assert.ok(!target().protected);
});
test('failed rollback-reference update restores a detached runtime, success clears only its own reference', async t => {
  const data = fixture(t), other = await addRuntime(data, '0.178.0'), id = await addRuntime(data, '0.180.0');
  const current = await addRuntime(data, '0.179.0'), old = rt.selection(data);
  await rt.deleteRuntime(data, 'arm64', other, old);
  assert.deepEqual(rt.selection(data), old);
  const dir = path.join(data, 'runtimes', id), rename = fs.renameSync;
  fs.mkdirSync(path.join(dir, 'node_modules/.bin'), { mode: 0o700 });
  fs.symlinkSync('../@openai/codex/bin/codex.js', path.join(dir, 'node_modules/.bin/codex'));
  try {
    fs.renameSync = (from, to) => {
      if (to === path.join(data, 'selection')) throw Error('injected selection failure');
      return rename(from, to);
    };
    await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /injected selection failure/);
  } finally { fs.renameSync = rename; }
  assert.deepEqual(rt.selection(data), old);
  assert.ok(fs.existsSync(dir));
  await rt.deleteRuntime(data, 'arm64', id, old);
  assert.deepEqual(rt.selection(data), { current, previous: '-' });
  assert.deepEqual(fs.readdirSync(path.join(data, 'runtimes')), [current]);
  assert.deepEqual(fs.readdirSync(data).sort(), ['runtimes', 'selection']);
});
test('a killed deletion retains the detached target, selection and lock for recovery', async t => {
  const data = fixture(t), id = await addRuntime(data, '0.180.0');
  await addRuntime(data, '0.179.0');
  const old = rt.selection(data);
  const child = spawnSync(process.execPath, ['--require', processFixture, '-e', `
    const [modulePath, data, id] = process.argv.slice(1);
    const rt = require(modulePath), fs = require('node:fs'), path = require('node:path');
    const rename = fs.renameSync;
    fs.renameSync = (from, to) => {
      rename(from, to);
      if (from === path.join(data, 'runtimes', id)) process.kill(process.pid, 'SIGKILL');
    };
    rt.deleteRuntime(data, 'arm64', id, rt.selection(data));
  `, require.resolve('../src/runtime.cjs'), data, id], { env: { HOME: data } });
  assert.equal(child.signal, 'SIGKILL');
  assert.deepEqual(rt.selection(data), old);
  assert.ok(fs.existsSync(path.join(data, 'update.lock')));
  const stage = fs.readdirSync(data).find(name => name.startsWith('.delete-'));
  assert.ok(fs.existsSync(path.join(data, stage, id, launcherPath)));
  await assert.rejects(rt.deleteRuntime(data, 'arm64', id, old), /another update/);
});
test('progress uses a dedicated descriptor, preserves TTY styling and never propagates UI variables', async t => {
  const data = fixture(t), id = await addRuntime(data, '0.180.0');
  const current = await addRuntime(data, '0.179.0');
  fs.writeFileSync(path.join(data, 'runtimes', id, launcherPath), `
    if (Object.keys(process.env).some(key => key.startsWith('CODEX_TERMUX_UI_'))) process.exit(42);
    console.log('codex-cli 0.180.0');
  `);
  const result = spawnSync(process.execPath, [require.resolve('../src/runtime.cjs'), 'install', data, 'arm64', '0.180.0', '', current], {
    stdio: ['ignore', 'pipe', 'pipe', 'pipe'], encoding: 'utf8',
    env: { HOME: data, TERM: 'xterm', CODEX_TERMUX_UI_TTY: '1', CODEX_TERMUX_UI_PROGRESS_FD: '3' }
  });
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /\x1b\[1;32m\[Done\]/);
  assert.match(result.stdout, /Activated installed Codex 0.180.0/);
  assert.equal(result.output[3], '1\t4\tChecking available runtimes\n4\t4\tActivating Codex\n');
  assert.deepEqual(rt.selection(data), { current: id, previous: current });
});
test('managed paths reject writable dirs, symlinks, and malformed selections', t => {
  const root = fixture(t), data = path.join(root, 'data');
  fs.mkdirSync(data, { mode: 0o755 });
  // Explicit fixture permissions, independent of the caller's umask.
  fs.chmodSync(data, 0o755);
  assert.equal(fs.lstatSync(data).mode & 0o777, 0o755);
  assert.throws(() => rt.privateDir(data), /0700/);
  const link = path.join(root, 'link'); fs.symlinkSync(data, link);
  assert.throws(() => rt.privateDir(link));
  fs.writeFileSync(path.join(data, 'selection'), '1\n../../evil\n-\n');
  assert.throws(() => rt.selection(data));
});
test('installer environment clears auth and npm config; keeps native PATH and transport proxy', () => {
  const keys = ['OPENAI_API_KEY', 'CODEX_ACCESS_TOKEN', 'CODEX_TERMUX_SERVER_TOKEN', 'CODEX_TERMUX_UI_TTY', 'npm_config_registry', 'NODE_OPTIONS'];
  const prior = Object.fromEntries(keys.map(k => [k, process.env[k]]));
  try {
    for (const k of keys) process.env[k] = 'private-fixture';
    const env = rt.cleanEnv('/owned/home');
    for (const k of keys) assert.equal(env[k], undefined);
    assert.equal(env.HOME, '/owned/home'); assert.equal(env.PATH, process.env.PATH);
    assert.equal(env.HTTPS_PROXY, process.env.HTTPS_PROXY);
  } finally { for (const k of keys) if (prior[k] === undefined) delete process.env[k]; else process.env[k] = prior[k]; }
});
test('CONNECT authority parsing preserves explicit ports and rejects URL forms', () => {
  assert.deepEqual(rt.authority('AUTH.OpenAI.com:80'), { host: 'auth.openai.com', port: 80 });
  for (const item of ['auth.openai.com', 'user@auth.openai.com:443', 'auth.openai.com:443/path', 'auth.openai.com:0', 'auth.openai.com:65536', 'auth.openai.com:443?x', 'auth.openai.com:443#x']) assert.equal(rt.authority(item), null);
  assert.throws(() => rt.allowHosts('https://example.com'));
});
async function connect(port, request) {
  const sock = net.connect({ host: '127.0.0.1', port });
  await events.once(sock, 'connect'); sock.write(request);
  const [buffer] = await events.once(sock, 'data');
  return { sock, text: buffer.toString() };
}
test('real loopback proxy denies unknown/suffix-confusion hosts and plain HTTP', { timeout: 5000 }, async t => {
  let ready; const port = new Promise(r => { ready = r; });
  const service = rt.proxy('', 1000, ready); t.after(() => service.close());
  const p = await port;
  assert.equal(service.server.address().address, '127.0.0.1');
  for (const host of ['evil.example', 'openai.com.evil.example', 'notopenai.com']) {
    const r = await connect(p, `CONNECT ${host}:443 HTTP/1.1\r\nHost: ${host}\r\n\r\n`);
    assert.match(r.text, /403 Forbidden/); r.sock.destroy();
  }
  const r = await connect(p, 'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n');
  assert.match(r.text, /405/); r.sock.destroy();
});
test('real CONNECT tunnel transports bytes and survives connection timeout after establishment', { timeout: 5000 }, async t => {
  const echo = net.createServer(s => s.pipe(s)); echo.listen(0, '127.0.0.1');
  await events.once(echo, 'listening'); t.after(() => echo.close());
  let ready; const port = new Promise(r => { ready = r; });
  const service = rt.proxy('127.0.0.1', 30, ready); t.after(() => service.close());
  const upstream = echo.address().port;
  const r = await connect(await port, `CONNECT 127.0.0.1:${upstream} HTTP/1.1\r\nHost: localhost\r\n\r\n`);
  assert.match(r.text, /200 Connection Established/);
  await new Promise(done => setTimeout(done, 100));
  r.sock.write('opaque TLS-like bytes\0');
  const [reply] = await events.once(r.sock, 'data');
  assert.equal(reply.toString(), 'opaque TLS-like bytes\0'); r.sock.destroy();
});
test('CONNECT handshake timeout is bounded', { timeout: 3000 }, async t => {
  let ready; const port = new Promise(r => { ready = r; });
  const service = rt.proxy('', 30, ready, { connect: () => new net.Socket() });
  t.after(() => service.close());
  const r = await connect(await port, 'CONNECT auth.openai.com:443 HTTP/1.1\r\nHost: auth.openai.com\r\n\r\n');
  assert.match(r.text, /504 Gateway Timeout/); r.sock.destroy();
});
