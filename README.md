# codex-termux 0.5.0

Run Codex's Linux npm build in **native Termux**, with Android DNS handled by
native Node.js through a loopback proxy. No proot is required. Foreground
launches use a temporary proxy; the opt-in managed app server owns its proxy.

Version 0.5.0 includes the [Codex 0.180.0 startup fix](#codex-01800-on-android)
and [runtime controls](#installed-runtimes). **`manage update` now activates a
newer stable Codex release without prompting, including in scripts.** Use
`manage update --check --json` for a report. See the [update guide](#updating-the-codex-npm-runtime),
[release notes](docs/releases/v0.5.0.md) and [validation](VALIDATION.md).

## Codex 0.180.0 on Android

If `connect --chatgpt` paints its header and exits with **Bad system call**
(159), the [new TUI log worker](https://github.com/openai/codex/pull/68619)
can trigger an Android seccomp denial when opening its `tui` directory with
`openat2`. The Linux npm binary can pass `--version` and still hit this crash.

For recognized interactive 0.180.0 clients, the wrapper prepends
`-c 'log_dir="/dev/null"'`. This stops the optional logger before the failing
call, without changing your files or the app-server command. It applies to
ordinary interactive startup, `connect`, `chatgpt`, `run`, `resume`, `fork`
and `agents`. The wrapper uses the managed ID, local npm metadata or an
existing version probe. It leaves unrecognized options and commands alone.
Use `run -- "initial prompt"` or `connect --chatgpt -- -- "initial prompt"`
to distinguish prompt text from a command. The first `--` after `connect`
belongs to the wrapper. An unprobed PATH executable or custom override has
no verified version, so the wrapper leaves it alone.

Codex can warn that the command-line setting is deprecated. Affected sessions
lose client text diagnostics, automatic log-based authentication hints and,
when running embedded, the diagnostic log database. Remote server logs and
conversation history stay separate. An explicit command-line `log_dir` wins
and can bring the crash back. If needed, use `manage list` followed by
`manage switch 0.179.0` or `manage rollback`. This workaround addresses the
observed startup failure only.

## Connect to an existing termux-services server

The default backend is now `runit`, targeting the separately installed
`codex-remote` service. Existing explicit `connect_backend=managed` settings
are honored. With runit selected:

```bash
codex-termux --wrapper-no-update connect --chatgpt
codex-termux --wrapper-no-update connect --chatgpt resume --last
codex-termux --wrapper-no-update connect --chatgpt fork --last
```

Override an existing configuration for one invocation:

```bash
codex-termux --wrapper-no-update connect --backend runit --chatgpt
```

This uses `ws://127.0.0.1:4511` and the existing private token at
`$HOME/.local/share/codex-remote/token`. Set `runit_port` (or
`CODEX_TERMUX_RUNIT_PORT`) only if the service listens on a different port.
`--backend runit|managed` overrides `CODEX_TERMUX_CONNECT_BACKEND`, which
overrides the literal `connect_backend` setting. This precedence applies to
both `connect` and `manage server`. Backend options for `connect` must precede
Codex arguments or the optional wrapper `--` delimiter.
The directory must be owned by this user with no group/other permissions;
the token must be an owner-only regular file, not a symlink. Tokens with or
without a final newline are accepted. The client verifies an authenticated
WebSocket upgrade and rejection of unauthenticated access before launching.
Tokens stay out of argv and diagnostic output.

This backend requires `--chatgpt`, preserves the caller's directory unless
`--cd`/`-C` is supplied, forwards resume/fork and prompt arguments, and does not
start another proxy. It never falls back to the managed backend. Unlike the
managed backend, it has no server runtime fingerprint; keep the service and
client on matching Codex versions and explicitly restart the service after
runtime updates. It does not assert server account identity from a handshake.

## Manage the Termux service

```bash
codex-termux manage server start
codex-termux manage server status
codex-termux manage server restart --wait 30
codex-termux manage server check
codex-termux manage server logs --lines 50 --follow
codex-termux manage server stop
codex-termux manage server enable
codex-termux manage server disable
codex-termux manage server is-enabled
codex-termux manage server help
```

Use `--backend runit` after the subcommand to override a legacy configuration.
`start`, `stop`, and `restart` call `sv -w N` with the matching action; the wait
is 20 seconds by default, or `--wait N` / `-w N` (1–300). They leave autostart
unchanged. Native runit exit status is preserved, including failures and timeouts;
raw output retains its bytes while terminal views add readable fields. The
wrapper never escalates to forced termination. `status` can
return success for a stopped service. A rapid restart can return before a
subsequent status observes the replacement; use `check` for endpoint readiness.

`enable` removes the service's `down` marker and starts it; `disable` creates
that marker and stops it. These use Termux's `sv-enable`/`sv-disable` convention
with bounded lifecycle waits. The setting persists if the subsequent action
fails, and the error reports that fact. `is-enabled` prints `enabled` (exit 0)
or `disabled` (exit 1) in raw output, with a labeled state in pretty views;
an unavailable or unsafe service produces an error.
Autostart here means when the Termux service supervisor starts, not an Android
boot or process-survival guarantee.

The service directory is `${SVDIR:-$PREFIX/var/service}/codex-remote`. It must
be owned by this user and not a symlink; existing `down` markers must be owned
regular files, not symlinks. The wrapper does not install a service, start the
global service daemon, rewrite the run script, or change its auth/port settings.
If `sv` is missing, install `termux-services` explicitly; if supervision is
missing, start it through your normal Termux service setup. `--auth`/`--port`
are legacy managed-start options and are rejected for runit.

`logs` reads `$HOME/.local/share/codex-remote/log/current`, matching the existing
service's logger. The default is 100 lines; `--lines N` / `-n N` accepts
1–10,000. `--follow` / `-f` follows rotation; Ctrl+C exits without controlling
the service. It reads existing logs and creates no additional recording.

`check` reports native runit status, then validates the private token and both
an authenticated WebSocket upgrade and rejection without authentication. It
needs Node but does not launch Codex, require a selected runtime, print tokens,
or test account health. Lifecycle, status, autostart, logs, and help need no
Node/npm/Codex. Failed checks never switch backends or start another proxy.

To try the candidate before installation, replace
`codex-termux` in these examples with `bash bin/codex-termux` from this checkout.

Root and server help share semantic colors, aligned command/option rows, and
responsive banner controls. Package help uses the same row styling with compact
branding. Automatic color is suppressed for redirected output, `TERM=dumb`,
or `NO_COLOR`; explicit `--wrapper-color always` still forces color, and
`never` disables it. Package `--color` overrides inherited wrapper color.
Human reports across the CLI now use compact sections, aligned values and clear
success/warning/error states. Terminal service status includes readable fields
and native details; logs highlight timestamps and severity while retaining the
original lines. Narrow reports stack labels and values.

Use `--wrapper-output auto|pretty|raw` before the command. The default `auto`
formats terminal streams (except TERM=dumb) and preserves existing redirected
output. `pretty` forces layout, independently of color. `raw` bypasses added
formatting and wrapper colors/banners, even with `--wrapper-color always`.
`NO_COLOR` removes automatic colors while keeping readable layout. stdout and
stderr detect their terminals independently.

After 500 ms of wrapper-owned work, two transient terminal rows show overall
progress and the current activity. Counts reflect completed phases. Unknown
durations use animation until the step finishes. Results remain in scrollback.
Set `progress=both` (default), `spinner`, `bar` or `none` in wrapper config,
or use `CODEX_TERMUX_PROGRESS=none` for a single invocation. Standalone package
tools read the environment setting. Prompts, native streams, raw output,
redirected reports, JSON, dry runs and background checks stay free of animation.

```bash
codex-termux --wrapper-output pretty --wrapper-color never manage check
codex-termux --wrapper-output raw manage server status
codex-termux --wrapper-output raw manage server logs > service.log
```

JSON, config examples, completion scripts, version scalars, internal helper
protocols, and forwarded Codex streams remain literal. Raw service/log output
retains its original bytes and exit status. Pretty logs remove incoming ANSI styling, then apply the wrapper palette to
leading timestamps and severity. Consecutive logger/Codex timestamps, including
the logger's underscore format, are retained. Other terminal-control characters
remain visible escapes; literal backslash text is not decoded. Messages are
never filtered or truncated. See the
[output coverage and controls](docs/OUTPUT.md) for every CLI output route.

Server completion respects an explicitly supplied `--backend`; without one it
offers the applicable union because completion never reads configuration.
Zsh labels backend-only options. Server/connect completion omits already-used
single-use options, including their short/long aliases, and preserves argument
and delimiter boundaries.

## Legacy managed WebSocket app server

Select `--backend managed` explicitly, or set `connect_backend=managed`, to
use the retained wrapper-managed **WebSocket** app server. It is a workaround
for the upstream Unix-socket daemon's `/tmp` limitation, not a repair of that
daemon. Ordinary invocations and `run --no-daemon` keep their existing behavior.
Nothing enables this feature automatically or edits Codex configuration.

```bash
# Run the candidate directly, without installation. Reuse your existing login.
bash bin/codex-termux --wrapper-no-update manage server start --backend managed --auth chatgpt
bash bin/codex-termux manage server status --backend managed
bash bin/codex-termux connect --backend managed --chatgpt
# Exit the client deliberately, then reconnect:
bash bin/codex-termux connect --backend managed --chatgpt resume --last
bash bin/codex-termux connect --backend managed --chatgpt fork --last
bash bin/codex-termux manage server stop --backend managed
# Independent foreground recovery, available at any time:
bash bin/codex-termux --wrapper-no-update chatgpt --no-daemon
```

`manage server start --backend managed --auth inherited|chatgpt [--port N]` detaches a native Node
supervisor that owns the DNS/CONNECT proxy and launches the selected Codex
runtime's `app-server`. The default port is temporary; `--port N` selects a
loopback port explicitly. Only `127.0.0.1` is used. Port **4500 is reserved for
externally managed testing** and rejected; its server/token are never inspected,
adopted, or stopped. No npm discovery or automatic update runs on this path.

`manage server status --backend managed` checks a challenge-authenticated live supervisor, verifies
an authenticated WebSocket upgrade, and verifies rejection without a token.
It reports the address, auth mode, running runtime identity and whether the
currently selected runtime matches. This establishes local transport
authentication, **not** a healthy OpenAI account or a successful model request.
`manage server stop --backend managed` asks that verified supervisor to stop its own child and
proxy. It works even if the selected runtime is no longer available. It affects
active clients/work; stop only when you intend to end the server's work.

`connect --backend managed [--chatgpt] [--] [CODEX_ARGUMENTS...]` attaches only to a running managed
instance. `resume` and `fork` and their remaining arguments pass through as an
argument array. The client retains stdin/stdout/stderr, terminal handling, exit
status, and the caller's directory (`--cd`/`-C` can override it). It starts no
client proxy. It supplies `--remote` and `--remote-auth-token-env` itself and
rejects those options and `--no-daemon` before Codex's own `--` delimiter.
The first optional leading `--` belongs to the wrapper; a subsequent `--` is
forwarded to Codex and ends option scanning. For example, `connect --backend managed -- -- --remote`
forwards `--remote` as literal prompt text. Positional `-C...`/`--cd` text after
that delimiter does not suppress the default working directory. Use `run connect`
if a future Codex command has the same name. Connect completion stays static and stops
interpreting Codex arguments after the connection command's initial choices.

### Authentication and instance selection

Choose the server mode explicitly at start:

- **`--auth chatgpt` + `connect --backend managed --chatgpt`:** remove `OPENAI_API_KEY`,
  `CODEX_API_KEY`, and `CODEX_ACCESS_TOKEN` from the app server and client, matching
  the existing `chatgpt` command. Stored authentication/configuration still belong
  to Codex; this does not prove that the stored account is a ChatGPT account.
- **`--auth inherited` + `connect --backend managed`:** retain the start-time environment, including
  those three variables. Connections must have the same presence and values of
  those variables. The comparison uses a private keyed digest; credentials are
  never printed or written to wrapper state. Changing or unsetting a credential
  requires an explicit stop and start when safe.

A client invocation cannot change server authentication. Modes cannot be mixed,
including attaching a ChatGPT-only client to an inherited server. Other inherited
environment variables, provider configuration, profiles, and saved credentials
are not fingerprinted. Dynamic changes to these are outside the first version's
reuse contract: finish work and explicitly restart after changing them. Custom
provider credential switching through client flags/environment is unsupported.
No login/logout, model, sandbox, or approval policy is chosen by this feature.
The existing foreground auth notices are unchanged; remote clients do not add an
automatic log monitor. Use `manage auth-check` for the existing saved-log advisory.

There is one instance per **wrapper data directory + canonical `CODEX_HOME`**.
`CODEX_HOME` defaults to `$HOME/.codex`, must already exist, and must be an absolute
path. Existing aliases to that directory select the same instance. Wrapper
configuration and `CODEX_TERMUX_DATA_DIR`, XDG defaults, runtime override, CA,
proxy allowlist, and proxy timeout are honored. Use the same overrides on every
management/connection command. A different home or data directory selects a
different instance; status prints its private instance directory.

State lives under `$CODEX_TERMUX_DATA_DIR/servers/<home-hash>/` (or the usual
wrapper data default). Directories are 0700; tokens and state are 0600. The
supervisor has a private snapshot of the embedded runtime helper, so changing
the checkout does not change an already-running supervisor. Capability tokens
are cryptographically random. Tokens never appear in arguments, status, or
wrapper diagnostics; the client receives its token via an environment variable.
This is a same-Android-user boundary, not isolation from other Termux processes
running as the same user.

### Failure handling and limits

Concurrent/duplicate starts are refused. Startup has a 12-second readiness
budget, with up to five seconds for child shutdown and a 20-second controller
wait. Port conflicts, unsupported WebSocket/auth flags, and authentication
failures produce fixed diagnostics and the `--no-daemon` fallback. Raw app-server
stdout/stderr are discarded, so startup errors cannot leak arbitrary credentials
or fill a log. Codex may still write its own configured logs.

Ordinary failed starts clean their owned state and proxy. Uncertain state,
modified ownership, missing control proof, a killed supervisor, or a child that
will not terminate are **retained and refused**. A PID, process name, or HTTP 200
is never used to adopt or kill a process. There is no automatic stale-state
recovery or `--force` kill. Keep the printed instance directory for review; do
not delete its `active` directory or tokens to bypass a possibly live instance.
After a force-stop/reboot, confirm all old processes are gone before manually
archiving the affected instance state. Status/stop can fail when state is damaged;
use independent foreground recovery while investigating. Do not target unrelated
servers or the externally managed port 4500 instance.

Server start validates the selected version and, for normal npm launches, the
exact launcher/native package pairing. The running version and file identity
are recorded. Status reports mismatches; connect refuses them. Runtime updates
and rollback do not restart this server or delete its runtime; finish active
work and stop/start explicitly to use a newly selected runtime. Do not manually
delete or overwrite a runtime while a server uses it.

The detached server/proxy can survive client exit and closure of the starting
shell. Android can still kill background processes, including under memory or
battery pressure. Force-stop, reboot, or killing the supervisor is not supported
as a graceful shutdown. There is no boot service, wake lock, or automatic restart.
If only the supervisor is forcibly killed, its child may remain; retained state
requires owner review. Multi-client editing of the same conversation is left to
Codex; this wrapper does not serialize conversations.

### Owner-run acceptance using the existing login

The owner completed this acceptance on September 26, 2026 in America/Los_Angeles
(September 27 UTC), using Codex CLI 0.157.1 and the corrected feature candidate
whose wrapper version was still 0.3.1. Model responses, actual `pwd`, deliberate
client exit, starting-shell closure, explicit resume, Ctrl+C continuation, fork,
and verified stop succeeded. The [owner acceptance record](docs/evidence/managed-server/owner-acceptance.md)
preserves that candidate's identity; subsequent 0.4.0 fixture checks are separate.

Run from the checkout and desired working directory, with your usual explicit
sandbox/approval options where needed. This sequence uses your account and is
separate from the automated fake-account transport tests:

1. Start with `--auth chatgpt` and run `manage server status --backend managed`, as above.
2. Run `connect --backend managed --chatgpt`. Ask for a short model response, then ask Codex to run
   `pwd`. Confirm it reports the intended directory and follows your configured
   approval policy. Record the conversation ID if selecting it explicitly later.
3. Exit deliberately. Close the shell that started the server. In a new Termux
   shell, return to the same directory and run `manage server status --backend managed`.
4. Run `connect --backend managed --chatgpt resume --last` (or `resume CONVERSATION_ID`). Confirm
   the same conversation, another response, and another actual `pwd` execution.
   Try `connect --backend managed --chatgpt fork CONVERSATION_ID` separately if desired.
5. Check Ctrl+C during a request, continuation, normal exit, and server status.
   Then run `manage server stop --backend managed`; status should report stopped.

## Install or update the wrapper package

From a built checkout or the source ZIP extracted inside Termux's private home:

```bash
bash install.sh --source . --dry-run
bash install.sh --source .
hash -r
codex-termux --wrapper-version
codex-termux --help
man codex-termux
```

The installer displays the version and paths, then asks before changes. It
installs into `$PREFIX` by default. Check `type -a codex-termux` first if your
old wrapper lives outside `$PREFIX/bin`; this installer does not replace
arbitrary commands elsewhere on PATH. An existing recognized 0.1/0.2 standalone
wrapper at the destination is backed up before adoption, without executing it.

After a release is **published with its assets**, download and inspect its
installer before executing it:

```bash
installer_dir="$(mktemp -d "${TMPDIR:-$PREFIX/tmp}/codex-termux-install.XXXXXXXX")"
curl -fL --proto '=https' --proto-redir '=https' \
  -o "$installer_dir/install.sh" \
  https://github.com/5nik7/codex-termux/releases/latest/download/install.sh
# Inspect the downloaded script if desired, then:
bash "$installer_dir/install.sh"
```

The piped forms are also supported. They run code from this repository's
published release immediately; prompts still read the controlling terminal:

```bash
curl -fsSL https://github.com/5nik7/codex-termux/releases/latest/download/install.sh | bash
# Or:
wget -qO- https://github.com/5nik7/codex-termux/releases/latest/download/install.sh | bash
```

A pushed source commit alone does not make these release URLs available. Local
installation works before the first release. Afterward:

```bash
codex-termux manage self-update --check   # wrapper version comparison only
codex-termux manage self-update          # confirm and update every package file
codex-termux manage self-update --dry-run
codex-termux manage self-update --version 0.5.0
codex-termux manage self-update --repair  # reinstall this version; repair links and manual index
```

**`manage self-update` updates the wrapper; `manage update` updates Codex npm.**
Wrapper updates are explicit, so launch adds no new network or update check.
Same version: message and exit with nothing replaced. Newer version: validate,
confirm, and switch all package files. Older version: no downgrade. Stable
numeric `X.Y.Z` releases are supported; prereleases are not selected.

A normal wrapper package installation uses only Bash/coreutils and curl or wget.
It does not need Node/npm/Python, install Codex, log in, or change shell startup.
For a fresh device, follow it with `codex-termux setup`, as below.

### Installed files and safeguards

| Location under `$PREFIX` | Purpose |
| --- | --- |
| `bin/codex-termux` | Command |
| `share/bash-completion/completions/codex-termux` | Bash completion |
| `share/zsh/site-functions/_codex-termux` | Zsh completion |
| `share/man/man1/codex-termux.1` | Manual |
| `share/man/.codex-termux-VERSION.XXXXXXXX/` | Retained versioned manual payloads |
| `share/doc/codex-termux/` | README, changelog, example config, license |
| `libexec/codex-termux/` | Private package payloads, current pointer, backups |

Public entries are symlinks through one `current` pointer. Normal upgrades
switch the command, completion, and manual together after full validation.
Initial adoption, missing-link repair, and uninstall affect several entries;
backups allow recovery if one of those operations fails. Existing files are
copied without following symlinks. Changed managed entries, symlink destination
parents, special files, unknown versions, and uncertain ownership are refused.

Each version's manual is stored inside `share/man`, reached through the same
`current` pointer. This lets Termux's mandoc index the public link; it skips
symlinks whose final target is outside its manual tree. Install, repair,
uninstall, and transaction recovery refresh the manual index when `makewhatis`
is available. An unavailable or failed index refresh is reported without
undoing a completed package operation. Old manual payloads are retained with
package history, including after uninstall.

If an older installation reports `outdated mandoc.db lacks codex-termux(1)`,
update the wrapper to 0.4.4 or later:

```bash
codex-termux manage self-update
codex-termux manage self-update --repair
man codex-termux
```

Both operations ask for confirmation. The one-time repair is needed when
updating through the bundled installer from 0.4.3 or earlier: the first command
installs the new helper, and the second applies its corrected manual layout.
Fresh installations through the latest installer already use the fixed layout.
From a built checkout, use
`bash install.sh --source "$PWD" --repair` to reinstall the same version.
Rebuilding the index alone cannot repair the old manual layout; the updated
installer relocates the manual first.

Remote downloads use version-pinned GitHub asset URLs after resolving the latest
stable version. A strict SHA-256 manifest covers every allowed payload file.
No downloaded archive is extracted and no payload is executed to discover its
version. Checksums plus HTTPS rely on the repository/release publisher; they
are **not independent release signing**. Existing same-user configuration and
state are trusted, not defended against hostile concurrent replacement.

An ordinary failed operation restores its original public entries. A forced
kill can leave a lock and `pending` record. Retain them until you have confirmed
no package operation is running; then remove only that empty package lock and
run `bash install.sh --recover` from a reviewed checkout/download. Never force
through a live lock. Recovery refuses conflicting edits and retains backups.
The lock is `$PREFIX/libexec/.codex-termux-package.lock`; package backups are
under `$PREFIX/libexec/codex-termux/backups/`.

### Uninstall

```bash
codex-termux manage uninstall --dry-run
codex-termux manage uninstall
# Equivalent from the source checkout:
bash uninstall.sh
```

Or run the published uninstaller:

```bash
curl -fsSL https://github.com/5nik7/codex-termux/releases/latest/download/uninstall.sh | bash
# wget -qO- with the same URL is also supported.
```

The confirmation defaults to **No**. Uninstall removes the owned command,
completion, manual, and documentation links. It preserves credentials, wrapper
configuration, shell startup, Codex npm runtimes, old package payloads, and
recovery copies. A pre-existing unmanaged standalone wrapper is left alone.
There is no purge or automatic history deletion. Add `--yes` only when you
explicitly want unattended installation/removal. `--prefix DIR` selects an
existing owned private prefix; `--color auto|always|never` controls package UI.
`--output auto|pretty|raw` controls package report layout. Delegated commands
inherit wrapper output mode unless a package option overrides it; standalone
tools also honor `CODEX_TERMUX_OUTPUT` and do not read wrapper configuration.

## Fresh Termux setup

After installing the wrapper package:

```bash
codex-termux setup
codex-termux test
codex-termux login
codex-termux chatgpt
```

`setup` checks native ARM64/x64, Node.js, npm, curl, Git, a CA certificate bundle,
and a working Codex executable. Missing Termux packages are listed before
confirmation. Current Termux distributes npm separately from Node.js, so both
are checked. It installs Codex only when missing/broken, or when you request an
exact version. A healthy existing installation is left alone.

```bash
codex-termux setup --version 0.153.4
codex-termux setup --yes              # authorize the displayed setup operations
```

Coreutils/Bash are part of the normal Termux base. This wrapper uses GNU `env`
signal options and `timeout` supplied by coreutils. Use current native Termux
Node.js; the candidate was tested with Node 24.19.0, while the supplied working
phone used Node 26.4.0/npm 12.0.2. No minimum Android version is newly claimed.

Setup does not log in for you, upgrade the whole Termux system, uninstall TUR's
Codex, or rewrite PATH/startup files. If repositories or TLS are broken, it
stops with an error. Termux package operations are not rolled back by the npm
runtime rollback feature.

## Updating the Codex npm runtime

```bash
codex-termux manage update --check
codex-termux manage update --check --json
codex-termux manage update
codex-termux manage update --version 0.153.4
codex-termux manage rollback
```

**A direct `manage update` now installs a newer stable version without asking,
including in scripts.** An equal or older release leaves your selection alone.
If the current version cannot be verified, use `setup` to prepare a runtime.

| Invocation | When a newer version exists |
| --- | --- |
| `manage update --check` in a terminal | Offers to install with `[Y/n]`. Enter accepts. Invalid input, EOF or No leaves the selection alone. |
| `manage update --check --json` or a redirected check | Reports only, even with piped input. The private metadata cache can refresh. |
| `manage update` or `manage update --yes` | Activates the release without a prompt. |
| `manage update --version X.Y.Z` | Selects an exact stable release, including an older version. Asks unless given `--yes`. |

Use `--check --json` in scripts that only inspect availability. Do not combine
`--check` with `--yes` or `--version`. After a rollback, an update tries the
previous managed copy first, then other matching IDs in lexical order. It
validates each candidate before reuse. Only a missing or unusable pair needs
a fresh npm download.

Use **`manage update`** for the Termux-aware updater. The plain `update` command
is deliberately passed to Codex, preserving Codex's own command namespace.

Each install:

1. Reads the official npm registry and validates the known package layout.
2. Pins the launcher and its matching native alias to the same release:
   `@openai/codex@X.Y.Z` and, on ARM64,
   `@openai/codex-linux-arm64@npm:@openai/codex@X.Y.Z-linux-arm64`.
3. Installs into a fresh private npm prefix with lifecycle scripts disabled,
   optional dependency auto-selection disabled, and the native alias explicitly
   supplied. `--force` permits the Linux binary package on Android.
4. Verifies installed package identities and the executable's version, then
   moves the runtime and repeats the executable check at its final path.
5. Atomically records the new selection and the previous selection.

Registry/package TLS and npm integrity validation remain enabled. npm user and
global configuration files are bypassed for this managed installation; API keys
and npm auth tokens are removed from the installer environment. Existing
transport proxy/CA environment settings are retained. No third-party registry
is selected by a user's npmrc. This is not an independent publisher-signature
verification system.

Updates change what **codex-termux** selects. A direct global `codex` command is
unchanged. An explicit `CODEX_TERMUX_CODEX_BIN` override disables managed updates;
the selected installation must be managed separately.

### Automatic checks

The default is `auto_update=ask`:

- Eligible interactive `run`/`chatgpt` launches read the local cache.
- When stale/missing, a background check shares the temporary Node proxy process.
  It never delays the launch waiting for a registry response.
- A newer cached version is offered on a later interactive launch. The answer
  defaults to **No**. Installation never happens just because a check succeeded.
- Successful metadata is cached for 24 hours by default. Failed/interrupted
  background attempts back off for one hour. Explicit checks bypass that backoff.
- No prompting or automatic checking occurs for piped/noninteractive invocations,
  `exec`, arbitrary prompts, login, doctor, completion, or machine-readable output.
  Unrecognized launch-option grammar conservatively disables automatic checking.

The eligibility parser recognizes separate-value options such as `--sandbox`,
`--ask-for-approval`, `-c`, `--model`, `--profile`, and `--cd`, plus `--full-auto`
and `--no-alt-screen`. Other valid Codex syntax still passes through; it simply
does not trigger the optional automatic check.

```bash
codex-termux --wrapper-no-update chatgpt  # no background check or update prompt
```

### Installed runtimes

```bash
codex-termux manage list
codex-termux manage list --json
codex-termux manage switch                 # open fzf
codex-termux manage switch 0.179.0
codex-termux manage switch system          # original global npm pair
codex-termux manage delete                 # choose a removable copy
codex-termux manage remove 0.179.0         # same as delete or rm
```

Use a unique version (`X.Y.Z` or `vX.Y.Z`) or copy the full
`vX.Y.Z-<16 hexadecimal digits>` ID from the list. A version shared by
multiple copies requires an exact ID. The list marks the current and previous
selections, system npm, running copies and protected entries. JSON includes
`schema_version`, `current`, `previous` (null if absent) and `runtimes`.
The inventory describes the stored selection even when an executable override
takes precedence. Remove the override before changing managed runtimes.

Without an argument, `switch`, `delete`, `remove` and `rm` open an optional
single-select fzf menu. Escape cancels. With a space after the command, Tab
in Bash or Zsh inserts the exact ID. Press Enter to execute it. Without fzf,
use the list and an explicit ID. Switching validates the runtime and makes
the old selection available to `rollback`. No service is restarted.

Deletion requires an interactive confirmation with a default of No. Removing
the previous copy requires a second confirmation to clear rollback. Current,
system, invalid and in-use copies are protected. The wrapper checks managed
server records and executable identities visible through `/proc` again under
the update lock. It refuses deletion when it cannot establish safe ownership
or usage. Bare `codex-termux delete` still goes to Codex and can delete a saved
conversation. Always include **manage** for runtimes.

### Storage and rollback

Managed runtimes live at
`${XDG_DATA_HOME:-$HOME/.local/share}/codex-termux/runtimes/`. Each native npm
runtime can occupy hundreds of MiB. Installation needs temporary download/cache
space as well as the new runtime. Temporary npm caches are deleted after a
completed attempt; previously installed runtimes are retained to protect rollback
and still-running sessions. There is **no automatic runtime deletion**.

`manage rollback` validates the previous executable and swaps selections. After
the first managed install it can return to the original global npm launcher, if
that launcher still exists. A PATH-only/TUR original has no captured npm launcher;
rollback to that entry is refused without changing the selection. The preserved
0.1.0 wrapper remains another way to launch the original installation.

Use `manage delete` instead of removing directories by hand. A forced stop
during deletion can leave a detached copy under `.delete-*/<runtime-ID>` in
the private data directory. Preserve that directory, the selection record and
the lock for review before attempting recovery.

A crash/forced kill may leave `update.lock`, `check.lock`, or an `.install-*`
directory in the private data/cache location. A normal failure cleans its own
staging directory and lock. The wrapper never guesses that a surviving update
lock is stale: confirm that no update/check is running before removing a leftover
lock. A normal wrapper exit cleans its background check lock. Never remove a
lock to force concurrent updates.

## Expired authentication notices

The [0.180.0 workaround](#codex-01800-on-android) disables new client log
evidence. The logging instructions below apply to unaffected clients.

When an eligible interactive `run` or `chatgpt` session logs an MCP HTTP `401`
with the exact `token_expired` error code, the wrapper prints a recovery hint
**after Codex exits**, even if Codex itself returned success. For a record that
identifies `codex_apps`, the hint shows:

```bash
codex-termux logout
codex-termux login
codex-termux chatgpt
```

The commands are suggestions, never executed automatically. `logout` removes
saved Codex credentials; `login` uses device authorization by default. If the
record does not identify the MCP server, the hint makes the ChatGPT recovery
conditional on the failed server being `codex_apps`; another server may need
its own login. A token's expiry time or a generic `401` is not enough to trigger
this notice. Codex can refresh credentials, and `login status` only establishes
that credentials are present.

To inspect saved evidence explicitly:

```bash
codex-termux manage auth-check
codex-termux manage auth-check --json
```

This reads at most the last 256 KiB of the selected diagnostic log. It does not
contact a service or prove current login health; a saved error can predate a
successful login. JSON always includes `authentication_verified: false` and
contains only fixed status/server values and a parsed timestamp, never log text.
Exit codes: `0` = no matching evidence, `1` = expiry evidence found,
`2` = invalid command arguments, `3` = log unavailable. **No match is not a
successful authentication test.** Node is needed, but Codex and a CA bundle are
not needed for this explicit check.

The default log is `${CODEX_HOME:-$HOME/.codex}/log/codex-tui.log`. The wrapper
needs Codex to write this diagnostic log; it does not enable logging itself.
If the log is missing or unreadable, `manage auth-check --json` reports
`unavailable`, and automatic notices stay silent. This is not an expired-login
diagnosis.

To enable persistent logging, edit `${CODEX_HOME:-$HOME/.codex}/config.toml`
(normally `~/.codex/config.toml`). Add `log_dir` at the **top level, before the
first `[section]` heading**, rather than inside `[features]`, `[tui]`, or another
table. If a top-level `log_dir` already exists, update that setting instead of
adding a duplicate. For a standard Termux installation, use:

```toml
log_dir = "/data/data/com.termux/files/home/.codex/log"
```

Use an absolute path matching your installation; do not put literal `$HOME` or
`$CODEX_HOME` variables in the TOML value. Explicitly setting `log_dir` enables
Codex's local plaintext TUI log on subsequent launches. See the upstream
[log_dir documentation](https://learn.chatgpt.com/docs/config-file/config-reference#log_dir).

Launch normally, let startup finish, and then exit Codex:

```bash
codex-termux chatgpt
```

Back at the shell, check that the wrapper can read the log without temporary
overrides:

```bash
codex-termux manage auth-check --json
```

`no_match` means the log was readable and no matching expired-token error was
found in the scanned portion. It does not verify current login health.

**Custom log paths must agree.** Codex's `log_dir` selects a **directory**;
the wrapper's `auth_log` selects the **full log filename** in that directory.
For example, in Codex's `config.toml`, at the top level:

```toml
log_dir = "/data/data/com.termux/files/home/codex-logs"
```

Then add or update this literal line in the wrapper configuration, normally
`~/.config/codex-termux/config`:

```ini
auth_log=/data/data/com.termux/files/home/codex-logs/codex-tui.log
```

Use your selected wrapper config if `CODEX_TERMUX_CONFIG` or `XDG_CONFIG_HOME`
changes its location. Wrapper config values are unquoted literal paths.
`CODEX_TERMUX_AUTH_LOG`, when set, overrides `auth_log` and must point to that
same full filename for both launches and manual checks. The wrapper does not
read Codex's `log_dir` setting automatically.

Automatic checks reuse the already-starting proxy process to record the log's
identity/size. After the child exits, a local Node helper scans the first 256 KiB
appended during that launch. Old entries are ignored; observed rotation,
truncation, unreadable files, symlinks, and special files are skipped. Missing
or changed log formats, errors beyond the scan limit, or concurrent sessions
sharing one log can limit attribution. The notice reports logged evidence,
not a verified persistent login failure.

No credential store is opened, no raw log text is saved or printed, and no
stdout/stderr interception, network probe, background watcher, or persistent
auth state is added. Help/version/completion fast paths stay unchanged. Only
recognized interactive launch grammar with stdin/stdout/stderr on a terminal
enables the notice; exec, redirected output, login, and unknown grammar skip it.
Existing foreground streams, signals, and Codex exit status are preserved.

Disable automatic notices with `auth_notice=off` in wrapper configuration or
for one launch:

```bash
CODEX_TERMUX_AUTH_NOTICE=off codex-termux chatgpt
```

## Shell completion

Generation and completion do not run Codex, launch a proxy, contact a registry,
or read credentials. Completion covers wrapper commands and options; it does not
guess the evolving Codex argument grammar after `run` or `chatgpt`. Both shells
include `manage self-update`/`uninstall` and their package options.

For runtime operands only, completion reads local directory names and selection
markers. It can offer a copy whose usage changes before execution. The command
rechecks eligibility. Existing fzf-tab sessions keep their own menu, search
and color settings. Stock Bash and Zsh use fzf when available and ordinary
completion otherwise.

For Zsh, after your existing `compinit`, try it in the current shell:

```zsh
source ./completions/_codex-termux
# Or, once installed:
source <(codex-termux completion zsh)
```

If completion has not been initialized in that shell:

```zsh
autoload -Uz compinit
compinit
source ./completions/_codex-termux
```

In a Dots Zsh session with its fzf-tab completion frontend active, enable the
same completion colors for `codex-termux` with this command. To keep the
preference across sessions, place it in your Zsh configuration.

```zsh
zstyle ':completion:*:*:codex-termux:*' dots-colors yes
```

Try `codex-termux <Tab>`, `codex-termux manage server <Tab>`, and
`codex-termux connect --backend <Tab>` to see commands, options, and values.
The Dots frontend supplies the palette and picker controls. It displays
descriptions next to candidate names and matches your query against the names.
In a menu with multiple groups, such as `codex-termux connect <Tab>`, use the
configured group-switch keys (normally `<` and `>`) to highlight another group.
Selecting a candidate inserts its literal text. Set the same style to `no`
to return to standard Zsh completion for this command.

The default uses standard Zsh completion tags throughout the wrapper command
tree. This also works without Dots or fzf-tab. Existing Zsh description
styles take precedence over the default cyan heading, and `NO_COLOR` disables
that default. The shell controls completion colors independently of wrapper
report flags.

The package installs `_codex-termux` into `$PREFIX/share/zsh/site-functions`.
Use the existing `fpath`/`compinit` setup if that directory is already registered.
For immediate use, source the installed file after `compinit`:

```zsh
source "$PREFIX/share/zsh/site-functions/_codex-termux"
```

If you maintain a custom `fpath`, include that trusted directory before `compinit`.
The installer never edits `.zshrc`, resets your styles, or deletes completion caches.

For Bash:

```bash
source "$PREFIX/share/bash-completion/completions/codex-termux"
# Or:
source <(codex-termux completion bash)
```

## Output and configuration

`--help` gets a wide ASCII logo or a compact phone-sized `codex (termux)` header.
Commands are green, options yellow, headings magenta, descriptions white, and
the header cyan. Width comes from `COLUMNS`, then the terminal. Color/header
default to terminal
output only; machine output and forwarded Codex output are never decorated.

```bash
codex-termux --wrapper-color always --wrapper-banner always --help
codex-termux --wrapper-color never --wrapper-banner never --help
codex-termux --wrapper-version    # wrapper 0.5.0, no Node process
codex-termux --version            # original Codex --version behavior
codex-termux --wrapper-info --json
codex-termux --wrapper-dry-run chatgpt --sandbox danger-full-access
codex-termux manage check --json
codex-termux manage config example
codex-termux manage config show
```

`manage check`/`--wrapper-info` are local prerequisite/version checks, not online
authentication verification. `test` runs DNS, a TLS/HTTP transport check, and
Codex Doctor. An HTTP 403 from the auth root proves an HTTP response was received;
it does not prove device authorization will succeed.

Optional configuration:
`${XDG_CONFIG_HOME:-$HOME/.config}/codex-termux/config`.
Use [config.example](config.example). It is parsed as literal `key=value` data;
it is never sourced or evaluated. Empty/comment lines are supported; no inline
comments, shell quoting, variable expansion, duplicate keys, or unknown keys.
Use absolute literal paths. Regular-file symlinks are accepted for your dotfiles.

Precedence: wrapper prefix options > environment > configuration > defaults.
Wrapper options belong **before** the wrapper command; all arguments after
`run`/`chatgpt` go to Codex unchanged.

| Variable | Default / role |
| --- | --- |
| `CODEX_TERMUX_AUTO_UPDATE` | `ask`; also `notify` or `off` |
| `CODEX_TERMUX_AUTH_NOTICE` | `auto`; `off` disables automatic log-based notices |
| `CODEX_TERMUX_AUTH_LOG` | Existing diagnostic log; default under `$CODEX_HOME/log` or `$HOME/.codex/log` |
| `CODEX_TERMUX_UPDATE_INTERVAL` | `86400`; range 3600–2592000 seconds |
| `CODEX_TERMUX_COLOR` | `auto`; also `always` or `never` |
| `CODEX_TERMUX_OUTPUT` | `auto`; also `pretty` or `raw`; config key `output` |
| `CODEX_TERMUX_PROGRESS` | `both`, `spinner`, `bar` or `none` (config key `progress`) |
| `CODEX_TERMUX_BANNER` | `auto`; also `always` or `never` |
| `CODEX_TERMUX_PROXY_CONNECT_TIMEOUT` | `10000`; range 1000–120000 ms |
| `CODEX_TERMUX_PROXY_ALLOW` | Extra allowed hostname trees, comma separated |
| `CODEX_TERMUX_CODEX_BIN` | Explicit executable override, preserved from 0.1.0 |
| `CODEX_TERMUX_CA_BUNDLE` | Optional explicit Codex/curl CA file |
| `CODEX_TERMUX_CONFIG` | Override configuration file location |
| `CODEX_TERMUX_DATA_DIR` | Override private runtime/selection directory |
| `CODEX_TERMUX_CACHE_DIR` | Override private update cache directory |
| `NO_COLOR` | Disable automatic ANSI color |

`--wrapper-no-config` ignores the file. `--wrapper-debug` emits fixed wrapper
events to stderr without echoing prompts, credentials, or argument values.
JSON reports and dry runs omit arbitrary paths and argument values.

## Proxy and process behavior

The per-launch proxy binds only `127.0.0.1` on a random port. It accepts CONNECT
to `openai.com`, `chatgpt.com`, `oaistatic.com`, `oaiusercontent.com`, and their
subdomains, plus explicitly allowed extras. Hostnames are matched on DNS label
boundaries. Other HTTP methods and malformed CONNECT authorities are refused.

If an external MCP server reports `Transport channel closed`, check the proxy
response from a shell using the same proxy as the failing Codex process. A
`CONNECT tunnel failed, response 403` from this proxy means the hostname was
rejected before a request reached the MCP server. To allow a server you use,
add its hostname (without a scheme, slash, or port) to `proxy_allow` in
`~/.config/codex-termux/config` or your selected wrapper config. Here is a
config entry for a server at `mcp.example.com`.

```ini
proxy_allow=mcp.example.com
```

If you already have a `proxy_allow` entry, append the hostname to its
comma-separated list. The setting also permits subdomains of each listed host.
Start a fresh foreground session to pick it up. If `codex-remote` launches the
wrapper, finish active work and run
`codex-termux manage server restart --backend runit --wait 30` from another
Termux shell, then `codex-termux manage server check --backend runit` to
verify the service endpoint. Check the MCP connection in Codex with `/mcp`.

TLS remains end to end; no certificate verification is disabled. Node handles
upstream DNS/TCP. The connect deadline covers establishment; established streaming
and WebSocket tunnels have no newly imposed idle/lifetime cutoff. Readiness uses
a pipe instead of the old 100 ms polling loop.

The proxy is a connectivity workaround, not a network sandbox or authentication
boundary against other code running as your Android app user. Trusted local
configuration/state is not defended against concurrent replacement by that user.

Actual stdin/stdout/stderr, argument values/order, working directory, and Codex
exit status are preserved. Console Ctrl+C is delivered by the process group;
the wrapper does not duplicate it. The proxy survives if Codex handles Ctrl+C
and stays open. Wrapper TERM/HUP forwards to its direct child and waits for it.
It does not supervise arbitrary descendants or guarantee cleanup after SIGKILL,
Android killing the app, or a child that ignores termination.

`chatgpt` removes the three API-credential environment variables for the child.
It does not erase the parent shell's environment or transform a stored API login
into a ChatGPT login. `login` uses device authorization by default; `login-api`
passes `OPENAI_API_KEY` on stdin to Codex, without including the key in argv.

## Development and verification

Follow the [CLI maintenance and output style guide](docs/CLI_MAINTENANCE.md)
and [repository consistency skill](.agents/skills/codex-termux-cli-consistency/SKILL.md)
for CLI changes. Review related options/subcommands for continued usefulness,
and update affected behavior, output, usage/help, manual, completion, config
examples, docs, and validation together. Published interfaces require deprecation
and migration guidance before removal; obsolete unreleased/internal controls
can be removed after checking callers and tests.

```bash
python3 tools/build.py
python3 -B tools/verify.py
# Release preparation is separate; use VERSION and RELEASING.md.
# Optional, measured separately from correctness checks:
python3 -B tools/bench.py
```

Python is a developer/test dependency, not a wrapper runtime dependency. Tests
use private roots, mocked package operations, fake credentials, and loopback
servers. Zsh acceptance includes actual Tab completion in a test-owned terminal.
If Zsh is missing its shell tests are explicitly skipped, not reported as
verified. The Node helper tests require a Node version with `node:test`.

`VERSION` is the wrapper package version. Build after changing source, completion,
manual templates, README, CHANGELOG, or any shipped asset. `build.py --check`
verifies generated files without modifying them. `PACKAGE-SHA256SUMS` uses the
flat release asset names; it is consumed by the package tools. Release output
is ignored under `dist/` and is never added to Git.

[AGENTS.md](AGENTS.md) describes the compatibility rules.
[RELEASING.md](RELEASING.md) gives the branch, review, tag, and draft-release steps.
[VALIDATION.md](VALIDATION.md) separates local evidence from phone checks.
The source ZIP/tar includes development files; the installer downloads only the
small runtime/manual/completion payload, without Git, Python, or Node.

References: [npm install options](https://docs.npmjs.com/cli/v12/commands/npm-install/),
[npm package aliases](https://docs.npmjs.com/cli/v12/using-npm/package-spec/),
[Termux Node.js packaging](https://github.com/termux/termux-packages/blob/master/packages/nodejs/build.sh),
[Codex authentication](https://learn.chatgpt.com/docs/auth).
