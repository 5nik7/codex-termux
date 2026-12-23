# Validation: codex-termux

## 0.5.0 release verification — 2026-12-23 UTC

`python3 -B tools/verify.py` passed all 159 tests on the 0.5.0 candidate.
The completion audit covered 42 contexts and 160 queries. The 26 runtime
tests passed again under umask 077. Generated artifacts, package checksums,
96 local documentation targets and whitespace checks passed. The local
host lacked groff. The separate Ubuntu workflow checks groff rendering.

The first hosted Linux run could not verify runtime usage against the
runner's shared process list. Linux inventory and deletion fixtures now
enumerate only the test and its registered children, with real executable
lookups. They also simulate a same-user permission denial and require
deletion to fail with the selection intact. Native Termux tests retain
their normal process view. This fixture change leaves the shipped
runtime checks unchanged.

On Android 15 ARM64, the 0.5.0 wrapper passed the isolated native PTY
checks below for Codex 0.180.0 and the 0.179.0 control. All four cases
reached the composer and exited 0 without an observed `openat2` or SIGSYS.
The separate native 0.180.0 server check passed authenticated initialization,
shell hangup, proxy survival, client argument handling and shutdown. These
checks used disposable homes and fake credentials. The live selection was
unchanged.

An isolated Termux prefix upgraded through the 0.4.5 self-update command
to the 0.5.0 candidate. Dry-run preserved the original pointer. Installation
retained the old payload and matched the wrapper, both completion files and
manual byte for byte. Native mandoc rendered the manual without warnings.

Zsh with Dots fzf-tab passed group switching, literal option and runtime ID
insertion, deletion aliases and cancellation at 40, 80 and 120 columns.
The isolated mixed-menu check used `prefix-needed no` so Zsh offered
options before a leading dash. No shell configuration was changed.

## Runtime and Android development checks — 2026-12-23 UTC

`python3 -B tools/verify.py` passed all 159 tests on the rebuilt checkout
(26 runtime, 35 wrapper, 7 management, 22 server, 14 runit, 18 presentation,
33 package and 4 release). The final build check, 11-payload manifest,
archive parity, 96 local documentation targets and `git diff --check`
passed. These earlier checks used the development build labeled 0.4.5.

### Native Android 15, ARM64 Termux

The failing 0.180.0 client painted its header before the `tui-logs` thread
attempted `openat2` on the `tui` directory. A private syscall trace showed
`SIGSYS`, `SYS_SECCOMP` and exit 159. Version probes succeeded. The timing
matches the [upstream TUI logging change](https://github.com/openai/codex/pull/68619)
and [0.180.0 file logger](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/session_logs/files.rs#L41-L52).
The temporary `log_dir` override prevents this worker from opening a real log
directory. The scope and diagnostic limitations are in the
[startup guide](README.md#codex-01800-on-android).

The opt-in native check uses a temporary home and selection, fake credentials,
a PTY and `strace`. It waits six seconds after the composer appears and sends
Ctrl+C to exit. No prompt or model request is submitted. Each case below
reached the composer, made no observed `openat2` call, received no SIGSYS
and exited 0.

| Client | Cases |
| --- | --- |
| 0.180.0 | `connect --chatgpt` against a private authenticated app server, `run --no-daemon`, `chatgpt` |
| 0.179.0 control | `connect --chatgpt` against a private authenticated app server |

Two additional runs of the same PTY harness with `connect --chatgpt resume --last`
and `connect --chatgpt fork --last` on 0.180.0 reached the composer and
exited 0 without `openat2` or SIGSYS. Both used empty test homes. This
checks startup only and does not establish recovery of a real saved session.

Reproduce with absolute paths to the paired npm runtime roots.

```bash
python3 -B tools/native_tui_smoke.py --runtime "$RUNTIME_0180" --local
python3 -B tools/native_tui_smoke.py --runtime "$RUNTIME_0179"
python3 -B tools/native_server_smoke.py --runtime "$RUNTIME_0180"
```

The separate native managed-server check passed detached shell hangup,
authenticated initialization, disconnect, proxy survival, argument parsing
and safe shutdown. A temporary copy of the installed 0.180.0 package pair
also passed inventory, switching by exact ID, version probing and rollback to
system npm, with both copies distinguished. The live selection file stayed
byte-identical. No existing service, shell startup, credentials, configuration
or installed wrapper was changed.

### Wrapper and release safeguards

- Offline tests use mock registry responses, npm fixtures, private roots,
  loopback services and fake credentials. They cover duplicate ambiguity,
  invalid package pairs, locked and interrupted operations, server references,
  a live executable and a remaining helper after the main path changes.
  A previous selection needs its own confirmation before deletion clears it.
- Direct unpinned updates authorize a newer stable release. Interactive
  checks offer [Y/n]. Scripts needing a report should use `--check --json`.
  Retain `--yes`, explicit version pins, rollback, cached default-No prompts,
  setup and independent wrapper self-update for their existing workflows.
  No published commands were retired. Top-level `delete` still goes to Codex.
  Separate checks redirected stdin, stdout and stderr individually. Each
  prevented an install. Both Enter and explicit Yes reused the previous
  installed copy without running npm.
- Bash 5.3 and Zsh 5.9 exercised actual Tab selection and cancellation.
  The completion audit covered 42 contexts and 160 queries. The separate
  Dots fzf-tab checks covered all runtime aliases and cancellation at 40,
  80 and 120 columns, including exact insertion. Single-candidate selection
  and cancellation also passed. Only Bash and Zsh ship with this wrapper.
- Private tmux resizing from 40 to 80 to 120 and back to 40 columns kept
  live progress in the bottom two rows, retained prior output and left the
  final result clean. PTYs covered delayed rendering, monochrome, ASCII,
  cleanup before diagnostics, Ctrl+C, TERM, raw and redirected output.
  Delayed DNS and curl fixtures exercised a successful handoff to Doctor
  and an HTTP transport error. Both left the terminal and temporary root clean.
- Termux `mandoc -Tutf8 -Wwarning` rendered the generated manual cleanly.
  ShellCheck at warning level passed for the generated wrapper and both
  package scripts. Local groff was unavailable. Hosted Linux CI, real-account
  login, model responses and a live service restart were outside these checks.

## 0.4.5 release verification — 2026-12-01 UTC

`python3 -B tools/verify.py` passed all 138 tests (18 runtime, 35 wrapper,
22 server, 14 runit, 13 presentation, 32 package, and 4 release). The
completion audit checked 37 command contexts and 150 queries. Generated
artifacts, documentation links, and `git diff --check` passed. Local groff
was unavailable. The Ubuntu workflow installs groff and runs its render check.

On native Android ARM64/Termux, the installed 0.4.4 completion opened the
nested server menu without the configured Dots command color. Loading the
0.4.5 candidate in a fresh interactive Zsh with the opt-in enabled rendered
the same menu with that profile's command color.

Real Zsh/fzf-tab checks at 40, 80, and 120 columns covered first Tab through
autoload and explicit sourcing, command and option groups, backend values,
name-only search with visible descriptions, group switching, cancellation,
and exact insertion. Directory, symlink, and suffix colors followed
`LS_COLORS`. A filename containing a space inserted with native quoting.
Reloading Dots preserved the behavior. Turning the style off restored the
ordinary menu and left the shared provider registry intact.
The Dots external project menu regression passed with the opt-in absent.
Stock fzf-tab also inserted the backend value correctly with the style set
and no Dots renderer loaded.

An owned Termux install of the published 0.4.4 source upgraded through its
installed self-update command to the 0.4.5 candidate. The dry run retained the
old pointer. The upgrade preserved the previous payload and installed the
expected completion and manual byte-for-byte. Native mandoc rendering passed.
All 18 Node tests also passed with umask 077. The separate native transport
smoke used Codex 0.172.0, an isolated managed backend, and a fake credential.
It passed detached-shell HUP, authenticated WebSocket initialization, proxy
survival and host denial, argument parsing, and shutdown.

The compatibility review retains the existing command grammar, options,
proxy defaults, and Bash completion. The new Zsh style is opt-in and uses the
active Dots fzf-tab renderer. No runtime or package dependency was added.

## 0.4.4 release verification — 2026-11-18 UTC

A fresh `python3 -B tools/verify.py` run passed **137 tests**: 18 runtime,
34 wrapper, 22 server, 14 runit, 13 presentation, 32 package, and 4 release
tests. No tests skipped or deadlines increased. This includes all three new
manual/index regressions, actual Bash/Zsh completion, 37 command contexts /
150 completion queries, generated freshness, syntax, and source archives.
The earlier development timeouts below remain historical; this release run
passed with the original limits.

See the [full verifier transcript](docs/evidence/0.4.4/verify.md),
[environment and source hashes](docs/evidence/0.4.4/verification.json), and
[published-version migration](docs/evidence/0.4.4/migration.md). The migration
fixture uses the published 0.4.3 installer, upgrades through its installed
wrapper to 0.4.4, and repairs through the newly installed helper. `man` and
`whatis` then have no warnings; all 11 payload hashes match, and old payloads,
public links, and unrelated manuals remain intact.

Compatibility review retains all commands, flags, config keys, forwarding
boundaries, public links, and the single atomic package pointer. `--repair`
descriptions and documentation explain the index refresh and the one-time
repair after upgrading with a pre-0.4.4 bundled helper. Fresh installs through
the new installer use the corrected layout directly. The native regression
requires mandoc-backed tools so it does not assume GNU man emits mandoc errors.

These are native Android ARM64/Termux results with owned temporary roots and
fake credentials, including real sv/runsv fixtures. Native mandoc rendering is
verified; local groff is unavailable and hosted CI checks it separately.
All 49 pre-existing history/evidence files are preserved byte-for-byte.
Release preparation does not change the live wrapper, runtime, service,
credentials, or shell startup. The manifests remain 11 package payloads and
14 release entries, producing 15 release assets.

## Unreleased manual indexing fix — 2026-11-18 UTC

The installed manual previously resolved outside `share/man`, so Termux's
mandoc skipped it even after rebuilding the index. New installations retain
each immutable manual in `share/man/.codex-termux-VERSION.XXXXXXXX/` and link
the versioned package payload to it. The public link still goes through the
single `current` pointer. Install, repair, uninstall, and transaction recovery
refresh the optional manual index. Index errors do not undo committed package
changes; substituted indexes and unfinished index builds are preserved.

The native mandoc regression passed in a focused run and in the first full
verifier attempt. It reproduces the old warning, repairs at the same version,
checks successful and failed upgrades, verifies uninstall removes the index
entry, and preserves an unrelated manual and old manual payloads. The two new
failure/symlink-index tests also passed in that full attempt. Tests use owned
temporary prefixes, including paths with spaces and Unicode.

The full `python3 -B tools/verify.py` attempt passed 18 runtime, 34 wrapper,
22 server, 14 runit, and 13 presentation tests. Of 32 package tests, 31 passed;
`test_state_subdirectory_symlink_is_refused_before_chmod` hit its existing
12-second limit during its initial fixture install. The verifier stopped
before its release and documentation stages. A package-only retry passed 20
tests and timed out in 12 fixture operations. Separately, 3 of 4 release tests
passed; the extracted-source installation hit its existing 8-second limit.
No deadlines were increased. A traced disposable install completed successfully
in 13.7 seconds; the largest trace gaps were ordinary filesystem operations.
These results do **not** constitute a clean full-suite pass.

Build freshness, shell/Node syntax, actual Bash/Zsh completion, all 37 completion
contexts / 150 queries, documentation links (92 local targets), and whitespace
checks pass. Native Termux `man` rendering is verified; this is not a hosted
Linux or groff result. Historical release/evidence files are preserved.

The user's installed 0.4.3 package was repaired from this checkout with
`install.sh --source ... --repair --yes`. Plain `man codex-termux`,
`man -w codex-termux`, and `whatis codex-termux` each exit 0 with empty stderr.
All 11 installed payload checksums pass. The public manual symlink and its
mtime are unchanged; the prior `releases/0.4.3.QV5ABAOm` payload is retained.
The selected payload is `releases/0.4.3.2nK0waok`, with recovery snapshots in
`$PREFIX/libexec/codex-termux/backups/tx.Gjs06Iae`. No pending package transaction
or package lock remains. Live services, credentials, runtime selection, and
shell startup were not changed.

Compatibility review: retain every command, option, backend, config key,
passthrough boundary, and public link. Update the `--repair` help/description,
manual layout, optional index maintenance, README, changelog, and output matrix.
Bash completion tokens and configuration examples remain applicable; only the
Zsh description changes. The package manifest remains 11 payloads. VERSION
remains 0.4.3 for this local repair; no release was tagged, pushed, or published.

## 0.4.3 release verification — 2026-11-18 UTC

Version 0.4.3 packages the completion grouping update recorded below. A fresh
`python3 -B tools/verify.py` run passed **134 tests**: 18 runtime, 34 wrapper,
22 server, 14 runit, 13 presentation, 29 package, and 4 release tests. The
completion audit passed **37 command contexts and 150 queries**, alongside
actual Bash/Zsh Tab insertion. No tests skipped. Local `groff` is unavailable,
so manual rendering remains unverified on this host.

See the [full verifier transcript](docs/evidence/0.4.3/verify.md) and
[environment, results, and source hashes](docs/evidence/0.4.3/verification.json).
Generated-file freshness, shell syntax, package checksums, documentation links,
source archive parity/reproducibility, and the repository skill validator pass.
The package manifest contains 11 payloads; release output contains 15 assets,
with 14 entries in the release checksum manifest. All 47 pre-existing files
under `docs/history/` and `docs/evidence/` are preserved byte-for-byte.

These checks ran natively on Android ARM64/Termux with fake credentials and
owned temporary roots, including real sv/runsv fixtures. Hosted Linux checks
and manual rendering are recorded separately in GitHub Actions. This local
run does not establish host-shell theme rendering or live-account acceptance.
The installed wrapper, live service, credentials, and shell startup were not
changed.

Final review corrected the manual header date to 2026-11-18 and regenerated
the manual and package checksum. Build freshness, all four archive/release
tests, documentation links, and whitespace checks passed again after this
documentation-only correction. The full-run hashes above are retained in the
evidence record alongside the final manual and manifest hashes.

Compatibility review: retain every public command, flag, backend filter,
literal candidate, and forwarding boundary. Update only the internal Zsh tags
and grouping; shell preferences continue to own candidate colors. No new
configuration, runtime dependency, or migration is required. README, changelog,
manual, maintenance guide, output coverage, repository skill, generated files,
and release notes describe the same completion behavior.

## Unreleased completion types — 2026-11-13 UTC

The Zsh adapter now emits standard `commands`, `options`, and `values` tags,
with separate groups for mixed root/connect menus. Parser context identifies
enumerated values; filenames retain `_files`. This makes shell completion color
preferences usable throughout the wrapper command tree without a Dots dependency
or ANSI in candidates. The installed 0.4.2 package has not been changed.

The complete local `python3 -B tools/verify.py` run passes **134 tests**: 18
runtime, 34 wrapper, 22 server, 14 runit, 13 presentation, 29 package, and 4
release tests. This includes owned real runit services, generated freshness,
package checksums, source archives, and documentation links. No tests skipped;
`groff` is unavailable, so the verifier reports manual rendering as unverified.
This is native Termux fixture evidence, not hosted CI or live-account acceptance.

The automatic tree audit passes **37 command contexts and 150 queries**, comparing
every observed Zsh candidate set with Bash and checking semantic tags. It rejects
the original provider from HEAD, whose single `codex-termux-options` tag erased
these distinctions. Six additional completion tests pass, including generated
source equality, backend/alias/forwarding cases, and actual Bash/Zsh Tab insertion
in owned terminals. Build freshness, shell syntax, 90 documentation links, the
repo skill validator and whitespace checks pass. Tests use temporary roots and
fake credentials; completing never invokes an offered action or writes to HOME.

Compatibility review: retain all public commands, flags, backend filtering,
literal candidates, forwarding boundaries, and report/config controls. Update
the internal Zsh grouping to standard tags; use shell styles for candidate color
and keep existing description preferences. No installer, runtime, menu launcher,
or wrapper configuration change is needed. README, manual template, output
coverage, CLI maintenance guide, repo skill, generated wrapper/manual and package
manifest are synchronized. Dots/fzf-tab theme rendering is a separate host-shell
integration check; no live service, shell startup, installed package, publication,
or account acceptance is implied.

## 0.4.2 release verification — 2026-10-28 UTC

Version 0.4.2 includes runit service management, human reports, CLI consistency,
and the fix for incoming ANSI styling displayed as literal escapes in logs.
The log renderer now recognizes consecutive logger/Codex timestamps, including
underscore timestamps, before applying severity colors. Other terminal controls
remain safe visible escapes; raw output is unchanged.

The complete local `python3 -B tools/verify.py` run passed **133 tests**: 18
runtime, 33 wrapper, 22 server, 14 runit, 13 presentation, 29 package, and 4
release tests. The preceding focused run passed all 13 presentation and 14
runit tests. Both new log regressions first failed on the old renderer and then
passed after the fix. The earlier final-review signal/terminal-width fixes are
also covered by this complete run. No test deadlines were increased.

See the [full verifier transcript](docs/evidence/0.4.2/verify.md),
[focused checks](docs/evidence/0.4.2/focused.md),
[log reproduction](docs/evidence/0.4.2/log-regression.md), and
[environment, scope, and source hashes](docs/evidence/0.4.2/verification.json).
Historical evidence is preserved; 0.4.1 release notes match the published tag.
Final archive checks include the new release notes and evidence. The package
manifest still contains 11 payloads; release output contains 15 assets.

Tests ran natively on Android ARM64/Termux with owned roots and fake credentials,
including three real sv/runsv tests on disposable services and actual Bash/Zsh
completion. Local groff is unavailable, so manual rendering is skipped here;
the GitHub workflows install groff and independently verify the release on
Linux. Local results do not stand in for hosted CI or live-account acceptance.
No installed wrapper, live service, credentials, or shell startup was changed.

The compatibility review retains all useful backend/color/banner/output controls.
The log fix adds no flags, configuration, or completion changes; existing usage
and static completion remain applicable. README, manual, output guide, release
notes, generated assets, and checksums reflect the final behavior.

## Unreleased human output verification — 2026-10-28 UTC

Base remains `1e0815f210d1cdd083b6fefff77e9fa148bde552` on `main`, VERSION
0.4.1. The source wrapper now formats human terminal reports across management,
setup, diagnostics, package operations, and service/log views. Output controls
are `--wrapper-output auto|pretty|raw`, `CODEX_TERMUX_OUTPUT`, literal `output`,
and package `--output`. Color remains independent; explicit raw mode suppresses
wrapper decoration. See the [output coverage matrix](docs/OUTPUT.md).

The full `python3 -B tools/verify.py` run passed **129 tests**: 18 runtime,
33 wrapper, 22 server, 14 runit, 9 presentation, 29 package and 4 release tests.
Syntax, generated bytes/checksums, actual Bash/Zsh Tab completion, docs links,
and source archives passed. No test deadlines were increased.

Two final review regressions were added after that full run: interruption while
a formatter drains after its producer exits, and actual terminal width with
COLUMNS unset. Both reproduced failures and were fixed. The width investigation
also corrected the shared Bash detector to preserve its terminal descriptor
before process substitution redirects stdout. The completed sources passed
**27 focused tests**: all 11 presentation tests, all 14 runit tests, the managed
presentation/connection test, and package output inheritance. The full 129-test
log predates those final fixes; it is not a claim of a full 131-test rerun.

Coverage includes independent stdout/stderr presentation, forced/plain/raw
modes, NO_COLOR and TERM=dumb, narrow layouts, literal JSON/config/completion
and connection protocols, raw service/log bytes, native exit codes, unknown
status/log formats, long and unterminated log lines, control-character escaping,
log rotation, Ctrl+C/TERM cleanup, and Node-free service views. Config show's
literal summary intentionally adds the new `output` key. Codex streams remain
native. Useful color/banner/backend options were retained; no public option
was deprecated or removed.

See [full verifier output](docs/evidence/human-output/verify.md),
[final focused checks](docs/evidence/human-output/final-focused.md),
[fixture-generated examples](docs/evidence/human-output/previews.md),
[environment/results/hashes](docs/evidence/human-output/verification.json), and
[final archive and documentation checks](docs/evidence/human-output/final-checks.md).
All four final release/archive tests passed, as did the skill validator,
90 documentation links, generated-file/checksum checks, and whitespace checks.
The failure reproductions and width investigation are retained in that new
evidence directory; prior evidence/history remains unchanged.

Tests ran on native Android ARM64/Termux with fake credentials and owned roots,
including three real sv/runsv tests against disposable services. No live service,
installed wrapper, credentials, shell startup, publication, or real-account
acceptance was changed or exercised. No native Linux or hosted CI result is
claimed. groff is unavailable, so rendered manual validation remains skipped.

## Unreleased CLI consistency verification — 2026-10-28 UTC

Base remains `1e0815f210d1cdd083b6fefff77e9fa148bde552` on `main`; VERSION is
0.4.1. This adds the [repository skill](.agents/skills/codex-termux-cli-consistency/SKILL.md)
and [maintenance guide](docs/CLI_MAINTENANCE.md), required by AGENTS.md for
CLI changes. Server help now uses root help's renderers and semantic roles;
package rows share those colors and columns. Static server/connect completion
filters explicit backend restrictions and already-used options and aliases.

The new checks passed for ANSI roles/resets, plain and forced output,
`NO_COLOR`, dumb terminals, narrow banners, help without Node, machine-output
preservation, package help piped into Bash, and actual Bash/Zsh Tab completion.
Source archives include the guide and skill; documentation checking now covers
skill links. The installable manifest remains at 11 payloads.

**The full verifier did not pass cleanly.** Its first attempt stopped at four
wrapper fixture deadline/readiness failures. Those four passed on an isolated
rerun. The second attempt passed 18 runtime and 33 wrapper tests, then passed
20 of 21 server tests; the server client-readiness assertion failed at its
five-second limit and passed in isolation. The remaining 14 runit tests passed.
The package suite passed 27 of 28 tests; its mock remote-install fixture timed
out at twelve seconds and passed in isolation. An earlier archive-install
fixture also reached its eight-second limit, then the focused release suite
passed. Deadlines and production lifecycle behavior were not changed to obtain
these reruns; the cause of the intermittent failures was not established.

The [verifier rerun](docs/evidence/cli-consistency/verify.md),
[initial attempt](docs/evidence/cli-consistency/initial-verifier.md),
[remaining suites](docs/evidence/cli-consistency/remaining-suites.md), and
[results and source hashes](docs/evidence/cli-consistency/verification.json)
keep failures and later passes distinct. Final generated-file, skill,
documentation, whitespace, and expanded archive checks are recorded in
[final checks](docs/evidence/cli-consistency/final-checks.md).
All four final release/archive tests passed, along with generated-file and
checksum validation, the skill validator, 77 documentation links, and whitespace
checks. These final checks do not replace the failed full-verifier attempts.

The interface review retained the managed backend, its auth/port options, and
the backend selector because they still support distinct workflows. Completion
and help were updated to explain their scope; no public control was deprecated
or removed. Configuration keys/defaults did not change in this consistency
work, so the preceding runit change's config example remains current. A stale
development release example was replaced with VERSION-based release guidance.

Tests ran natively on Android ARM64/Termux using owned roots and fake
credentials; runit coverage includes three real sv/runsv tests in disposable
services. PTY/ANSI inspection of source help is separate from installed-wrapper
or visual acceptance on other terminals. groff is unavailable, so manual
rendering remains unverified. No native Linux, hosted CI, real-account, live
service, installed-wrapper activation, or publication acceptance is claimed.
The 29 preexisting evidence/history files are unchanged. Changes remain local
and uncommitted; installation, credentials, service state, and shell startup
were not modified.

## Unreleased runit management verification — 2026-10-28 UTC

Base: `1e0815f210d1cdd083b6fefff77e9fa148bde552` on `main`. VERSION remains
0.4.1. Changes are local and uncommitted; no installed wrapper, service
configuration, credentials, shell startup, or running Codex service was changed.

`python3 -B tools/verify.py` passed **114 tests**: 18 Node runtime, 31 wrapper,
21 server, 14 runit, 27 package, and 3 release tests. Syntax, generated-source,
package checksums, documentation links, actual Bash/Zsh Tab completion, and
source-archive checks passed. `git diff --check` passed. `groff` is unavailable,
so rendered manual validation was skipped.

These tests ran on native Android ARM64/Termux with fake credentials and owned
roots. The 14 runit tests comprise 11 routing/log/config fixtures and 3 tests
using real `sv`/`runsv` against disposable services. The real tests cover repeated
start/stop, process replacement on restart, autostart persistence, timeout
without forced termination, and missing supervision. They do not operate the
live `codex-remote` service or establish real-account/model/pairing support.
No native Linux, hosted CI, live-account, or installed-wrapper acceptance is
claimed from this run.

Fixtures also cover CLI/environment/config backend precedence (including an
explicit CLI override of an invalid environment backend), legacy lifecycle
compatibility, token-safe authenticated checks without a selected Codex binary,
log rotation/follow interruption, unsafe markers, literal service paths, native
exit status, and lifecycle/help/logs without Node/Codex. Existing foreground
stream, Ctrl+C/TERM, paired runtime update, failed update preservation, cache
prompting, and package ownership/recovery tests remain passing.

The local `codex-termux-development` and `codex-termux-service-management`
skills were created and passed the skill creator's validator. They are local
user skills, not additional package payloads.

See the [actual verifier output](docs/evidence/runit-management/verify.md) and
[environment, results, and source hashes](docs/evidence/runit-management/verification.json).
Final documentation and source-archive assertions were finalized after the
full run; final generated/docs/whitespace, focused precedence/completion, and
expanded archive checks are recorded separately in this evidence directory.
Prior evidence under docs/history and older evidence directories is unchanged.

## 0.4.1 runit connection candidate — 2026-10-02 UTC

Base: `30069c76967823a736fe7a1e6889b6dd192c0d3d` (main, wrapper 0.4.0).
Local branch: `feat/runit-connect`. No release published or phone installation
changed during preparation.

Native Linux verification: `python3 -B tools/verify.py` passed: 18 Node runtime,
30 wrapper, 20 server, 27 package and 3 release tests (98 total). Generated
source checks, Bash/Zsh/Node syntax, documentation links and man rendering
passed. `git diff --check` passed.

The new runit fixture checks no-newline token acceptance, authenticated access,
resume/fork/cwd/exit-status forwarding, API-variable stripping, no client proxy,
wrong/missing server auth refusal, token mode and symlink refusal, private-parent
requirements, stopped-server refusal, and no token disclosure in test output.
These are fake-account local fixture checks, not Android acceptance of 0.4.1.

The owner separately demonstrated on native Termux with Codex 0.160.0 that the
existing codex-remote service starts, stops and releases port 4511, reconnects,
registers remotely, and runs pwd in the intended repository using explicit
remote flags. The new wrapper integration still needs the owner's native test.
Remote pairing in the Android app remains unresolved.

## 0.4.0 local release-candidate verification — 2026-09-27

VERSION was advanced to **0.4.0** after the corrected feature candidate's owner
acceptance and independent review recorded below. Branch/base remain
`feat/managed-app-server` / `60da03eb3078b19cab2c438f25f21ecd08878f4d`; all changes
remain uncommitted. The generated 0.4.0 wrapper SHA-256 is
`21b48d8982d80e882f00ea0c69ecf17aff33ceeb4d0e4e56231ddce507353a11`.
Restoring only its embedded version strings to 0.3.1 reproduces the reviewed
artifact hash exactly. Frontend/runtime sources and both regression fixes are
unchanged from that candidate.

Actual local checks ran on native Android ARM64 / Termux 0.119.0-beta.3 with
Node v26.4.0, Python 3.14.6, Bash 5.3.20, Zsh 5.9.2, Git 2.55.0, and umask 077.
`python3 tools/build.py --check`, `python3 -B tools/verify.py`, and
`git diff --check` passed. The full verifier passed **97 tests**: 18 runtime,
30 wrapper, 19 managed-server, 27 package, and 3 release artifact tests, with
no unit/integration skips. Generated bytes/checksums, Bash/Zsh/Node syntax,
actual shell completion, and local documentation links passed. The release
archive regression now requires the new tests, release notes, current evidence,
and both September 26 history files, with byte parity against the checkout.

These are offline fixtures executed natively on Termux with fake credentials,
mocked Codex/npm behavior, owned roots, and disposable package prefixes. They
are not native Linux results or a rerun of owner account acceptance. `groff`
was unavailable, so **local manual rendering was skipped**. The reviewer-reported
Linux groff pass remains separately attributed below. No real-runtime smoke,
real-account tests, benchmark, hosted download test, or CI run was performed here.

See the [0.4.0 evidence guide](docs/evidence/0.4.0/README.md),
[tool versions](docs/evidence/0.4.0/environment.log),
[actual verifier log](docs/evidence/0.4.0/verify.log), and
[check results/source hashes](docs/evidence/0.4.0/verification.json).
Validation prose and evidence metadata were finalized after the full verifier;
final documentation/generation/whitespace and preservation checks are recorded
separately in that directory. Release assets are built only afterward; their
manifest/archive verification and exported archive/patch hashes are recorded in
`codex-termux-0.4.0-review-info.txt` alongside the review exports.

Both older managed-server evidence sets are preserved byte for byte, including
the two previously omitted history files. The new version is an opt-in managed
WebSocket workaround; the upstream Unix-socket daemon and documented Android
process-lifetime/recovery limitations are unchanged. No live wrapper/runtime,
authentication/configuration, shell settings, current coding session, or external
port 4500 server was changed. No Git tag or publication is implied by local
release asset construction.

## Owner acceptance and independent review of the corrected candidate

Acceptance completed September 26, 2026 in America/Los_Angeles (September 27 UTC).
The owner used native Termux, Codex CLI **0.157.1**, and the corrected feature
candidate whose wrapper VERSION was still **0.3.1**. Its reviewed wrapper SHA-256
was `4ffb5a7cc1d0ee51678bb00951c7598dddc6832df1f867def9a674e2e3d0efde`.
Branch/base: `feat/managed-app-server` /
`60da03eb3078b19cab2c438f25f21ecd08878f4d`, with uncommitted feature changes and
both review fixes. All 20 recorded input hashes matched locally before the 0.4.0
release-preparation edits; this identity check is separate from the Linux report.

The [owner acceptance record](docs/evidence/managed-server/owner-acceptance.md)
summarizes the supplied transcript and explicit confirmation of shell survival
and resume. Managed start/authenticated status, real ChatGPT model responses,
actual `pwd` returning `/data/data/com.termux/files/home/repos/codex-termux`,
deliberate client exit, closure of the starting shell, explicit same-conversation
resume with another response, Ctrl+C followed by a successful request, fork with
history and another response, and stop followed by `Server stopped` all succeeded.
These are **owner-run results**, not automated results or a new real-account run.

The [independent Linux review report](docs/evidence/managed-server/reviewer-report.md)
records all 20 matching source hashes, all 97 tests passing (including 19
managed-server tests), and passing generated-file/checksum, documentation-link,
shell-completion, groff rendering, and whitespace checks. Both previously
reported bugs were confirmed fixed. These are **reviewer-reported results**;
no local Linux execution log or reviewer tool versions are fabricated here.

The candidate's original [input identities](docs/evidence/managed-server/verification.json)
and [local verifier log](docs/evidence/managed-server/verify.log) remain intact.
Both September 26 history files remain intact too: [inputs](docs/history/managed-server-2026-09-26/verification.json)
and [log](docs/history/managed-server-2026-09-26/verify.log). They appeared in the
previous Git report but were omitted from the manually assembled review archive;
they must be included in the generated full source archive and eventual commit.

This completes the owner acceptance requested in the historical sections below.
It does not promise Android battery-pressure longevity, force-stop/reboot
survival, automatic stale recovery, custom-provider switching, or multi-client
coordination. The opt-in managed WebSocket feature does not repair the upstream
Unix-socket daemon. Later 0.4.0 verification is recorded separately above.

## Managed-server review fixes — 2026-09-27

The independent reviewer reported matching all 20 recorded candidate hashes,
passing generated-file checks and the original 16 managed-server fixtures on
Linux, and reproducing two bugs. Those are reviewer-reported results; the checks
below run natively on Android ARM64 / Termux with fake credentials and owned roots.
Branch and base remain `feat/managed-app-server` and
`60da03eb3078b19cab2c438f25f21ecd08878f4d`. VERSION remains 0.3.1.

The fixes validate canonical 64-character lowercase hexadecimal SHA-256 MACs
before decoding them to equal-size buffers for constant-time comparison, and
stop `connect` option scanning at Codex's own delimiter after consuming the
optional wrapper delimiter. No authentication requirement is weakened.

Three new regression tests send actual malformed HTTP proofs (including the
reviewer's 64 raw bytes of 0x80) to both status and stop routes, verify HTTP 403,
unchanged owned processes, working proxy, subsequent authenticated WebSocket
status, and normal verified shutdown. They also check both delimiter levels,
literal remote/no-daemon/cwd-looking arguments, empty and Unicode prompt values,
resume/fork argument arrays, and default/explicit cwd arguments. The existing
conflicting-option test additionally checks genuine conflicts before Codex's
delimiter, with and without the optional wrapper delimiter.

The four focused tests passed. Required checks passed:
`python3 tools/build.py --check`, `python3 -B tools/verify.py`, and
`git diff --check`. The full verifier passed **97 tests**: 18 runtime,
30 wrapper, 19 managed-server, 27 package, and 3 release artifact tests, with
no unit/integration skips. Bash/Zsh syntax and completion checks passed.
`groff` remains unavailable, so manual rendering was skipped. Current
[verification inputs](docs/evidence/managed-server/verification.json) and
[verifier output](docs/evidence/managed-server/verify.log) describe the final
review candidate. The September 26 evidence below is preserved under docs/history.

The real Codex transport smoke from September 26 was not rerun for these focused
fixes. No live account, model response, shell execution, or real interactive
resume/fork was used or newly verified. Existing owner-run acceptance and Android
process-lifetime limits still apply. No installation, runtime update, or live
configuration change was performed; the external port 4500 server and this
coding session remain independent.

## Unreleased managed app server — 2026-09-26

Base: `60da03eb3078b19cab2c438f25f21ecd08878f4d`, branch
`feat/managed-app-server`, uncommitted implementation. VERSION remains 0.3.1.
Native host: Android ARM64 / Termux, Node v26.4.0, Python 3.14.6,
Bash 5.3.20, Zsh 5.9.2. The September 19 checkpoint below is historical.

Required checks passed: `python3 tools/build.py --check`,
`python3 -B tools/verify.py`, and `git diff --check`. The verifier passed
**94 tests**: 18 runtime, 30 wrapper, 16 managed-server, 27 package, and 3 release
artifact tests. No unit/integration test was skipped. Shell/Node syntax,
Bash/Zsh completion, generated bytes/checksums, and local documentation links
passed. `groff` rendering was the sole unavailable optional check.
See [verification inputs](docs/history/managed-server-2026-09-26/verification.json) and
[verifier output](docs/history/managed-server-2026-09-26/verify.log).

The offline verifier includes the new `tests/test_server.py`: temporary owned
roots and ports, fake credentials and a fake Codex executable. It covers
capability-token upgrade and missing-token rejection, concurrent/duplicate
starts, occupied ports, failed-start cleanup, startup authentication timeout,
private file modes/symlink refusal, mismatched/stale live records, an HTTP-200
impostor that receives neither the token nor a stop request, safe stop, and
retention of state/proxy/control when a child refuses TERM. It also covers
inherited and ChatGPT modes, changed credential rejection, custom CODEX_HOME,
wrapper data/config paths, runtime mismatch, stopping without a selected
runtime, resume/fork argument arrays, cwd, PTY/pipe streams, exit status,
Ctrl+C continuation, TERM cleanup and survival after client exit and shell HUP.
The existing completion tests now cover Bash candidates and actual Zsh Tab for
server start/auth selection and connect. These are **fixtures executed natively
on Termux**, not real model or account tests and not native Linux results.

An opt-in real-runtime check uses:

```bash
python3 -B tools/native_server_smoke.py --runtime "/absolute/path/to/existing/npm/runtime"
```

It creates an isolated selection pointing read-only to the existing installed
Codex 0.157.1 launcher/native pair; validates that pair; supplies an empty HOME,
CODEX_HOME, data/cache/config root and fake API credentials. It starts a detached
server, HUPs the starting shell's process group, verifies authenticated status,
performs a real WebSocket `initialize` RPC, deliberately closes that client,
verifies status and the surviving proxy's rejection of a forbidden CONNECT,
checks real `connect --help` CLI parsing, then verifies all three owned ports
close on stop. No setup, installation, npm update, live login, model request,
real prompt, or existing task is used. An unsuccessful final stop retains its
owned root for review. The manually managed port 4500 and token are untouched.

Previously reported owner evidence (not rerun here): native foreground
`--no-daemon` works; automatic upstream daemon creation under `/tmp` fails with
EACCES despite TMPDIR; a manually launched capability-token WebSocket server
supported a model response, actual `pwd`, readiness after deliberate client
exit, and authenticated same-conversation resume. No unexpected disconnect was
reported. The new implementation does not repair the upstream Unix-socket daemon
or repeat the TMPDIR experiment.

Remaining acceptance: run README's owner sequence with the existing login for
model responses, actual shell execution, interactive resume/fork, and client
interrupts with the real runtime. No force-stop/reboot survival is promised.
No new native Linux run, Android battery-pressure longevity test, live custom
provider switching, automatic stale recovery, or multi-client same-conversation
coordination is claimed. `groff` is unavailable on this host, so rendered-manual
validation is skipped; no package was installed to bypass that limitation.

## 0.3.1 candidate: authentication recovery notices

Date: 2026-09-19. Base: `2832dc94a26d27b4616724fc3a5ae1f33f305b3b`,
plus the authentication-notice patch. Native host: Linux x64, Node v24.19.0,
Python 3.12.14; Bash, Zsh and groff checks ran on this host. Exact tool and
input identities are recorded in
[verification.json](docs/evidence/0.3.1/verification.json).

The full `python3 -B tools/verify.py` passed **78 tests, no skips**:

| Suite | Passed | Evidence |
| --- | ---: | --- |
| Node runtime | 18 | Existing proxy/runtime behavior plus bounded log parsing, old-entry exclusion, rotation/truncation and unsafe-file handling |
| Bash wrapper | 30 | Existing launch/signal contracts plus real PTY notices, status preservation, opt-out, custom paths and private JSON |
| Wrapper package | 27 | Isolated package lifecycle and recovery fixtures |
| Release artifacts | 3 | Deterministic archives, both manifests and extracted-source installation |

Generated-byte/checksum validation, shell/Node syntax, local documentation
links, real Zsh completion and warning-free groff rendering also passed.
The new log fixtures exercise the user's reported HTTP 401/token_expired
payload inside expected tracing records. No live credentials, accounts,
logs, phone installation or real MCP endpoint were used.

The PTY regression caught an initially retained temporary auth-offset file;
cleanup now removes it with the proxy log. A focused rerun and the full verifier
passed after that correction. Recorded input hashes describe the corrected
candidate, not that intermediate implementation.

Final asset construction also exposed a collector bug: a directory named
`0.3.1` was mistaken for a `.1` manual. The collector now skips real directories,
and archive parity/install coverage checks that the new evidence file is included.
The full verifier was rerun after this correction. The 18 Node runtime tests
also passed separately under umask `077`.

Limits: automatic notices run after eligible interactive sessions exit, using
only the first 256 KiB appended to an existing diagnostic log. They are saved
error evidence, not account-health verification. Disabled/differently formatted
logs, custom paths, scan limits, rotation and concurrent writers can limit
detection. Generic MCP records do not establish that codex_apps was the server.
No real-account refresh behavior or native Android compatibility for the new
notice is claimed. No new startup benchmark or performance number is claimed.

Before release, verify on native Termux at a recorded candidate revision:

1. Run the normal verifier and capture source identity/tool versions.
2. Run `manage auth-check --json`. Record the fixed result only; never publish
   raw private diagnostic logs or authentication files. An unavailable log is
   not an authentication failure.
3. Confirm healthy launches remain quiet and existing Ctrl+C behavior works.
4. When a real expiry next occurs naturally, confirm that an existing log record
   produces the recovery notice after exit. Do not alter credentials to induce
   failure. Check custom log-path configuration if needed.

### Native Termux follow-up: owner-reported checks

The owner installed wrapper 0.3.1 on native Android Termux and
confirmed it with `codex-termux --wrapper-version`. The selected
Codex runtime reported `codex-cli 0.155.1`.

The initial `manage auth-check --json` result was `unavailable`.
After explicitly enabling Codex's plaintext TUI log with `log_dir`,
the checker could read `codex-tui.log` and returned `no_match`.

The owner subsequently confirmed persistent logging, normal launches,
and the diagnostic check without the temporary log-path override.

These results establish local installation and healthy-session log
reading. They do not establish live authentication validity or
recognition of a naturally occurring expired-token error. That
real-error observation remains outstanding.

## Historical 0.3.0 validation

This document preserves the original pre-release Linux validation and records
subsequent results separately. The original test counts, tool versions, hashes,
and timing measurements belong to that Linux run. Native Termux results below
are based on the owner's report and are not inferred from Linux verification.

## Original pre-release Linux validation

Date: 2026-09-18. Native host: Linux x64, Bash 5.2, Node v24.19.0,
Zsh 5.9, Python 3.12.14. All installation prefixes, homes, and
failure fixtures were disposable and test-owned.

Standalone SHA-256: `351820d6482f38ced465a2448f288d9ec9820ac64ddf168a6ad94e699946f77c`.
Source base: `1f9e155b8c1e64e7c1ec374cde89a187a96ee5a9`, plus the delivered changes.
At the time of this original validation, no pushed commit, published release,
or phone execution was claimed. Later release and Termux results appear below.

### Completed checks

`python3 -B tools/verify.py` passed **69 tests, with no skips**:

| Suite | Passed | Scope |
| --- | ---: | --- |
| Node runtime | 13 | Proxy, transport, matching npm packages, staged runtime updates/rollback |
| Bash wrapper | 26 | Streams, arguments, exit status, login filtering, signals, help, real Zsh completion |
| Wrapper package | 27 | Installation, updates, checksum refusals, failure recovery, curl/wget fixtures, uninstall |
| Release artifacts | 3 | Both manifests, repeatable archives, extraction/install, tag/output refusal |

The verifier also checked generated bytes/checksums, Bash/Node/Zsh syntax,
local Markdown links, and a warning-free groff render of the manual.
The GitHub workflow YAML parsed locally; GitHub Actions had not yet been run
at the time of this original validation.

Package tests verified equal-version no-ops, refusal to downgrade, standalone
adoption without executing the old script, preserved symlink targets, retained
backups, unchanged active selection after failed upgrade, and recovery after
an injected SIGKILL. Partial uninstall failure restored all public entries.
Modified managed entries, special files, symlink parents, checksum corruption,
and concurrent-operation locks were refused.

A real pseudo-terminal confirmed that an uninstaller whose source arrives on
stdin still accepts/declines through `/dev/tty`. Separate tests covered a piped
installer inside a checkout, pinned remote asset paths, the wget-only fallback,
color inheritance, and package help without Node/npm. Download tests used local
stub clients; no public 0.3.0 release was available to download during this
original validation.

Source ZIP and tar members matched, both builds were byte-identical on this
host, and an extracted source bundle installed into an owned prefix. These are
same-host build results, not cross-host compression-byte guarantees.

### Warm wrapper measurements

50 measurements and 5 warmups per series, sequential wall time on this
uncontrolled Linux host. The final wrapper was measured separately from tests.

| Series | Median | p95 |
| --- | ---: | ---: |
| `help` | 4.313 ms | 6.634 ms |
| `wrapper_version` | 3.503 ms | 4.659 ms |
| `zsh_generation` | 5.302 ms | 6.547 ms |
| `codex_version_fixture` | 32.297 ms | 37.636 ms |
| `proxy_and_noop_fixture` | 86.444 ms | 98.081 ms |

Help/wrapper version and completion do not start Node. Normal launches gained
no package network check. The Codex/proxy series use a Node fixture, not real
interactive Codex or a model call. These measurements are not cold-start,
Android performance, or a controlled comparison against 0.2.0.

Raw samples are in [benchmark.json](docs/evidence/0.3.0/benchmark.json).
The [verification log](docs/evidence/0.3.0/verification.log) and
[input identities](docs/evidence/0.3.0/verification.json) record the executed
checks and exact code/test inputs. Validation text was completed afterward;
it is not a self-hashed input. Historical evidence remains in
[docs/history/0.2.0](docs/history/0.2.0/README.md).

### Outstanding checks at the time of original validation

The owner reported that 0.2.0 worked on their native Termux setup. That is useful
prior experience, not new 0.3.0 package evidence. At that time, the following
checks remained:

1. Run the delivered verifier and record native Termux tool versions/results.
2. Review `bash install.sh --source . --dry-run`, then confirm a local install.
3. Check wrapper/Codex versions, man-page discovery, and Zsh completion.
4. Reuse the existing working login and normal explicitly chosen Codex flags;
   verify interactive input, Ctrl+C continuation, and a response.
5. Check same-version no-op and `manage uninstall --dry-run`.
6. Review the actual tag-workflow run. After publication, test hosted downloads
   into a disposable prefix as described in [RELEASING.md](RELEASING.md).

Fresh-device Termux package installation, native Android failure injection,
GitHub-hosted release downloads, and independent publisher signing were not
established by the original Linux tests. Those tests did not modify live
authentication/configuration, a global npm installation, a real Termux prefix,
or a remote repository.

## Permission-fixture correction: Linux follow-up

The owner reported a native Termux failure at `tests/runtime.test.cjs:113`.
On 2026-09-18, the same failure was reproduced on Linux x64 / Node v24.19.0
from tag `v0.3.0` (commit `9091e90f411a57e3b0e210d554f4c8404effc01b`):
the focused test passed under umask `022` and failed under `077`. The original
fixture requested mode `0755` at creation, which umask `077` reduced to `0700`.
The runtime correctly accepted that private directory; the rejection fixture
had not established the permissions it intended to test.

The test now applies `chmod(0755)` to its disposable directory and asserts its
actual mode before testing rejection. The caller's umask and runtime safety
checks are unchanged. All 13 Node tests passed under each of `022` and `077`.
The full `python3 -B tools/verify.py` passed all 69 tests under `077`, with no
skips; generated-file/checksum, syntax, documentation, and manual checks passed.
The standalone wrapper SHA-256 remains the value recorded above.

These results are local Linux evidence. The original linked verification log
and input identities above describe the earlier pre-release run; they are not
logs of this follow-up. The follow-up was performed against the recorded tag
plus the test correction, before a commit for the fix was recorded.

No startup measurements were rerun for the test-only correction. The original
Linux timings retain their original provenance and limitations.

## Native Termux follow-up: owner-reported verification

After applying the permission-fixture correction, the owner reported that this
command completed successfully on native Termux:

```bash
python3 -B tools/verify.py
```

The result applies to the owner's corrected working-tree source. A tested
commit or complete source fingerprint was not supplied for that successful run.
The full successful output was not supplied, so this record does not copy the
Linux per-suite counts or claim that all optional checks ran on Termux.

| Item | Recorded result |
| --- | --- |
| Execution environment | Native Termux on Android, as reported by the owner |
| Full verifier | Passed, as reported by the owner |
| Permission fixture | Corrected to set and assert mode `0755` before rejection |
| Successful-run tool versions and umask | Not yet captured in this record |
| Successful-run per-suite counts and optional skips | Not yet captured in this record |
| Native Termux startup measurements | No new measurements recorded |

The Termux failure was consistent with the `077` reproduction on Linux. The
phone's actual umask was not supplied and should not be inferred from that
reproduction. Previously shared Node/npm versions were not recaptured with the
successful run and are not presented here as its verified toolchain.

To complete the environment record, capture the following from the verification
environment and add the actual output with its capture time:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
uname -sm
bash --version
node --version
npm --version
python3 --version
zsh --version
umask
```

A later environment capture documents that later observation; it does not
retroactively establish the exact versions used in the successful run. Record
any optional Zsh or groff skips from the actual verifier output separately.

The correction changes the disposable test fixture, not the runtime permission
checks. It does not change the caller's umask, install a runtime, or require
reinstalling the working wrapper. Passing the verifier exercises its isolated
fixtures; it does not establish fresh-device setup or real account behavior.

## Published release and update-check checkpoint

On 2026-09-18, a read-only GitHub check confirmed:

- The [v0.3.0 draft-release workflow](https://github.com/5nik7/codex-termux/actions/runs/35370875604)
  completed successfully for commit
  `9091e90f411a57e3b0e210d554f4c8404effc01b`.
- [Release v0.3.0](https://github.com/5nik7/codex-termux/releases/tag/v0.3.0)
  was published at `2026-09-18T16:59:42Z`, was not marked as a prerelease,
  and listed all 15 expected release assets.

These are workflow and release-metadata observations, not an independent
download and checksum audit of all published assets.

The owner reported that the following command worked after publication:

```bash
codex-termux manage self-update --check
```

This records a successful update check. It does not by itself prove a complete
hosted download, installation, upgrade, rollback, or uninstall cycle.

The published `v0.3.0` source archives retain the original permission test.
The working-tree correction does not replace that release or its assets.
Corrected release archives must use a new version when a later release is
prepared; the published tag and assets should remain unchanged.

## Remaining evidence to capture

- Native Termux tool versions, umask, detailed verifier output, and any optional
  skips associated with a recorded source revision.
- A recorded CI run for the permission-fixture correction. Current main at
  `2832dc94a26d27b4616724fc3a5ae1f33f305b3b` already includes the separate
  runtime step under umask `077`; source presence alone is not run evidence.
- Detailed native Termux smoke-test results for installed help, the manual,
  completion, and interactive Codex input/signals on a recorded wrapper version.
- A complete hosted package download and lifecycle check in a disposable prefix,
  including checksum validation and preservation checks, as described in
  [RELEASING.md](RELEASING.md).
- Fresh-device setup and independent publisher-signing evidence, if those
  capabilities are to be claimed.

An item listed here may have been tried by the owner without a detailed record;
its inclusion means that this document does not yet establish that evidence.
The historical Linux evidence, the later Linux reproduction, and the owner's
Termux report should remain distinct when adding future results.
