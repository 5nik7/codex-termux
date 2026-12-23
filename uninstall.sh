#!/data/data/com.termux/files/usr/bin/bash
# Generated standalone package tool. Source: src/package.sh; format version 1.
set -Eeuo pipefail
umask 077

# Shared human presentation, embedded at build time. Bash and normal utilities only.
ui_output=${CODEX_TERMUX_OUTPUT:-auto} ui_color=${CODEX_TERMUX_COLOR:-auto} ui_width=80
ui_progress_mode=${CODEX_TERMUX_PROGRESS-both} ui_progress_fd='' ui_progress_pid='' ui_progress_owner=''
ui_pretty() {
  [[ $ui_output == pretty || ( $ui_output == auto && -t ${1:-1} && ${TERM:-dumb} != dumb ) ]]
}
ui_colored() {
  [[ $ui_output != raw && ( $ui_color == always || ( $ui_color == auto && -t ${1:-1} && -z ${NO_COLOR+x} && ${TERM:-dumb} != dumb ) ) ]]
}
ui_size() {
  local rows tty_fd width=${COLUMNS:-0}
  [[ $width =~ ^[0-9]{1,4}$ ]] || width=0
  if ((width == 0)) && [[ -t ${1:-1} ]] && command -v stty >/dev/null 2>&1; then
    # Save the terminal descriptor before process substitution replaces stdout.
    exec {tty_fd}<&"${1:-1}"
    read -r rows width < <(stty size <&"$tty_fd" 2>/dev/null) || width=0
    exec {tty_fd}<&-
  fi
  ui_width=$((width > 0 ? width : 80))
}
ui_escape() {
  UI_TEXT=$1
  if [[ $UI_TEXT == *[[:cntrl:]]* ]]; then
    local i ch code escaped='' value=$UI_TEXT
    for ((i=0; i<${#value}; i++)); do
      ch=${value:i:1}
      if [[ $ch == [[:cntrl:]] ]]; then
        printf -v code '%d' "'$ch"
        printf -v ch '\\x%02x' "$code"
      fi
      escaped+=$ch
    done
    UI_TEXT=$escaped
  fi
}
ui_span() {
  local fd=$1 role=$2 text=$3 sgr=''
  case $role in
    brand|info) sgr='1;36' ;; heading) sgr='1;35' ;; success|command) sgr='1;32' ;;
    warning|option) sgr='1;33' ;; error) sgr='1;31' ;; muted) sgr=2 ;; *) sgr=37 ;;
  esac
  if ui_colored "$fd"; then printf '\033[%sm%s\033[0m' "$sgr" "$text" >&"$fd"
  else printf '%s' "$text" >&"$fd"; fi
}
ui_section() {
  local fd=$1
  ui_escape "$2"
  printf '\n' >&"$fd"; ui_span "$fd" heading "$UI_TEXT"; printf '\n' >&"$fd"
}
ui_field() {
  local fd=$1 label=$2 value=$3 role=${4:-value} padded
  ui_escape "$label"; label=$UI_TEXT
  ui_escape "$value"; value=$UI_TEXT
  ui_size "$fd"
  if ((ui_width < 60)); then
    printf '  ' >&"$fd"; ui_span "$fd" info "$label"; printf '\n    ' >&"$fd"
  else
    printf -v padded '%-27s' "$label"
    printf '  ' >&"$fd"; ui_span "$fd" info "$padded"; printf ' ' >&"$fd"
  fi
  ui_span "$fd" "$role" "$value"; printf '\n' >&"$fd"
}
ui_message() {
  local fd=$1 role=$2 message=$3 label
  case $role in success) label=Done ;; warning) label=Warning ;; error) label=Error ;; muted) label=Debug ;; *) label=Info ;; esac
  ui_escape "$message"
  ui_span "$fd" "$role" "[$label]"; printf ' ' >&"$fd"
  ui_span "$fd" value "$UI_TEXT"; printf '\n' >&"$fd"
}

# A private pipe carries only phase numbers and short wrapper-owned labels.
# The renderer never consumes the caller's stdin or controls its signal traps.
ui_progress_start() {
  ui_progress_stop
  [[ -t 1 && -t 2 && $ui_output != raw && ${TERM:-dumb} != dumb ]] || return 0
  case $ui_progress_mode in both|bar|spinner) ;; *) return 0 ;; esac
  ui_progress_owner=$BASHPID
  if exec {ui_progress_fd}> >(ui_progress_worker "$ui_progress_owner"); then
    ui_progress_pid=$!
    ui_progress_step "$@"
  else ui_progress_fd=''; fi
}
ui_progress_step() {
  [[ -n $ui_progress_fd ]] || return 0
  # Isolate SIGPIPE so an unavailable display cannot abort maintenance.
  (printf '%s\t%s\t%s\n' "$1" "$2" "$3" >&"$ui_progress_fd") 2>/dev/null || ui_progress_stop
}
ui_progress_stop() {
  [[ -n $ui_progress_fd && $ui_progress_owner == "$BASHPID" ]] || return 0
  # Descendants can inherit the write descriptor. Do not rely on EOF alone.
  (printf 'stop\n' >&"$ui_progress_fd") 2>/dev/null || :
  exec {ui_progress_fd}>&-
  ui_progress_fd=''
  wait "$ui_progress_pid" 2>/dev/null || :
  ui_progress_pid='' ui_progress_owner=''
}
ui_progress_clear() {
  ((drawn)) || return 0
  # The renderer reserves space below the append point. Clear remaining
  # cells after a resize without erasing a completed line or moving the cursor.
  printf '\0337\033[1B\r\033[J\0338' >&2 || :
  drawn=0
}
ui_progress_worker() {
  local owner=$1 line status ticks=0 frame=0 dirty=1 drawn=0 stopping=0
  local start=${EPOCHREALTIME:-} now rows cols step=0 total=0 label='' pattern='^[ -~]+$'
  local spinner='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏' fill='━' accent='' muted='' reset=''
  trap 'ui_progress_clear' EXIT
  trap 'stopping=1' INT TERM HUP
  trap 'dirty=1' WINCH
  case ${LC_ALL:-${LC_CTYPE:-${LANG:-C}}} in
    *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) ;;
    *) spinner='|/-\' fill='#' ;;
  esac
  if (( ${#fill} != 1 )); then spinner='|/-\' fill='#'; fi
  if ui_colored 2; then accent=$'\e[1;36m'; muted=$'\e[2m'; reset=$'\e[0m'; fi
  while (( ! stopping )) && kill -0 "$owner" 2>/dev/null; do
    status=0
    IFS= read -r -t 0.1 line || status=$?
    if ((status == 0)); then
      [[ $line != stop ]] || break
      local next count text
      IFS=$'\t' read -r next count text <<<"$line"
      [[ $next =~ ^[1-9][0-9]{0,5}$ && $count =~ ^[1-9][0-9]{0,5}$ && $text =~ $pattern ]] || continue
      ((next <= count)) || continue
      step=$next total=$count label=$text
    elif ((status > 128)); then ((ticks+=1))
    else break; fi
    ((step)) || continue
    now=${EPOCHREALTIME:-}
    if [[ -n $start && -n $now ]]; then
      (( ${now/./} - ${start/./} >= 500000 )) || continue
    else ((ticks >= 5)) || continue; fi
    if ((dirty || frame % 5 == 0)); then
      rows='' cols=''
      read -r rows cols < <(stty size <&2 2>/dev/null) || :
      [[ $rows =~ ^[1-9][0-9]{0,3}$ ]] || rows=24
      [[ $cols =~ ^[1-9][0-9]{0,3}$ ]] || cols=80
      dirty=0
    fi
    if ((rows >= 3 && cols >= 20)); then ui_progress_frame "$((cols - 1))"
    else ui_progress_clear; fi
    ((frame+=1))
  done
  ui_progress_clear
  trap - EXIT
}
ui_progress_frame() {
  local width=$1 top='' bottom='' prefix='' suffix='' percent='' full empty size pos=0 used
  # Only completed phases contribute to the overall bar. A single wait has
  # no meaningful percentage, so sweep a band across its track instead.
  if [[ $ui_progress_mode != spinner ]]; then
    if ((total > 1)); then percent=" $((100 * (step - 1) / total))%"; fi
    size=$((width - 4 - ${#percent}))
    if ((total > 1)); then used=$((size * (step - 1) / total))
    else used=$((size / 4)); pos=$((frame % (size - used + 1))); fi
    printf -v full '%*s' "$used" ''
    printf -v empty '%*s' "$((size - used))" ''
    empty=${empty// /-}
    top="  [${muted}${empty:0:pos}${reset}${accent}${full// /"$fill"}${reset}${muted}${empty:pos}${reset}]${accent}${percent}${reset}"
  fi
  if [[ $ui_progress_mode != bar ]]; then prefix="${spinner:frame%${#spinner}:1}  "; fi
  if ((total > 1)); then prefix+="$step/$total  "; fi
  size=$((width - 2 - ${#prefix}))
  if ((total > 1 && size >= ${#label} + 14)) && [[ $ui_progress_mode != spinner ]]; then
    pos=$((frame % 8))
    empty='-------'
    suffix="  [${muted}${empty:0:pos}${reset}${accent}$fill$fill$fill${reset}${muted}${empty:pos}${reset}]"
  fi
  bottom="  ${accent}$prefix${reset}${label:0:size}$suffix"
  # IND reserves two blank lines even at the bottom margin. Save/restore
  # within one write and address the real bottom, independent of sampled rows.
  drawn=1
  printf '\033D\033D\033[2A\0337\033[1B\r\033[J\033[9999B\033[1A%s\033[1B\r%s\0338' "$top" "$bottom" >&2
}

ui_log_line() {
  local line=$1 prefix='' rest role=info level suffix
  # Normalize only actual SGR styling. Never interpret backslash text or pass
  # through other terminal controls; ui_escape keeps those visible and inert.
  local sgr=$'\033''\[[0-9;:]*m'
  while [[ $line =~ $sgr ]]; do line=${line/"${BASH_REMATCH[0]}"/}; done
  # Recognize fields only at the start, never severity words inside messages.
  local stamp='^(@[0-9a-fA-F]{24}|[0-9]{4}-[0-9]{2}-[0-9]{2}[T _][0-9:.]+([Zz]|[+-][0-9:]+)?)([[:space:]]+)(.*)$'
  ui_escape "$line"; rest=$UI_TEXT
  while [[ $rest =~ $stamp ]]; do
    prefix=${BASH_REMATCH[1]}${BASH_REMATCH[3]}; rest=${BASH_REMATCH[4]}
    ui_span 1 muted "$prefix"
  done
  if [[ $rest =~ ^(\[?(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL)\]?)([[:space:]:]+)(.*)$ ]]; then
    level=${BASH_REMATCH[1]}; suffix=${BASH_REMATCH[3]}; rest=${BASH_REMATCH[4]}
    case ${BASH_REMATCH[2]} in TRACE|DEBUG) role=muted ;; WARN|WARNING) role=warning ;; ERROR|FATAL) role=error ;; esac
    ui_span 1 "$role" "$level"; printf '%s' "$suffix"
  fi
  ui_span 1 value "$rest"
}
ui_stream() {
  local kind=$1 fd=$2 row ending state role pid elapsed
  while :; do
    row=''; ending=0
    if IFS= read -r row; then ending=1; elif [[ -z $row ]]; then break; fi
    case $kind in
      logs) ui_log_line "$row"; (( ! ending )) || printf '\n' ;;
      sv)
        if [[ $row =~ ^(ok:\ )?(run|down): ]]; then
          state=${BASH_REMATCH[2]}; role=success
          if [[ $state == down ]]; then state=Stopped; role=warning; else state=Running; fi
          ui_field 1 State "$state" "$role"
          if [[ $row =~ \(pid\ ([0-9]+)\)\ ([0-9]+)s ]]; then
            pid=${BASH_REMATCH[1]}; elapsed=${BASH_REMATCH[2]}
            ui_field 1 PID "$pid"
            ui_field 1 Elapsed "$elapsed seconds"
          fi
        fi
        ui_field 1 Details "$row" ;;
      *)
        role=warning
        case $row in fail:*|fatal:*|timeout:*|error:*) role=error ;; esac
        ui_message "$fd" "$role" "$row" ;;
    esac
    ((ending)) || break
  done
}
# Keep producers and presentation filters separately owned/reaped. No temporary
# recordings; the producer's status is authoritative, including service failures.
ui_stream_signal() {
  ui_signal_status=$1
  trap '' INT TERM HUP
  local pid
  for pid in "$ui_producer" "$ui_out_pid" "$ui_err_pid"; do
    [[ -z $pid ]] || kill -TERM "$pid" 2>/dev/null || true
  done
}
ui_run_stream() {
  local kind=$1; shift
  local ui_out_fd ui_err_fd ui_out_pid='' ui_err_pid='' ui_producer ui_signal_status=0 result=0
  if ui_pretty 1; then exec {ui_out_fd}> >(ui_stream "$kind" 1); ui_out_pid=$!
  else exec {ui_out_fd}>&1; fi
  if ui_pretty 2; then exec {ui_err_fd}> >(ui_stream diagnostic 2); ui_err_pid=$!
  else exec {ui_err_fd}>&2; fi
  "$@" <&0 >&"$ui_out_fd" 2>&"$ui_err_fd" & ui_producer=$!
  exec {ui_out_fd}>&-; exec {ui_err_fd}>&-
  trap 'ui_stream_signal 130' INT
  trap 'ui_stream_signal 143' TERM
  trap 'ui_stream_signal 129' HUP
  wait "$ui_producer" || result=$?
  if ((ui_signal_status)); then wait "$ui_producer" 2>/dev/null || true; fi
  ui_producer=''
  if [[ -n $ui_out_pid ]]; then
    wait "$ui_out_pid" || true
    if ((ui_signal_status)); then wait "$ui_out_pid" 2>/dev/null || true; fi
    ui_out_pid=''
  fi
  if [[ -n $ui_err_pid ]]; then
    wait "$ui_err_pid" || true
    if ((ui_signal_status)); then wait "$ui_err_pid" 2>/dev/null || true; fi
    ui_err_pid=''
  fi
  (( ! ui_signal_status )) || result=$ui_signal_status
  trap - INT TERM HUP
  return "$result"
}

readonly PACKAGE_TOOL_VERSION=0.5.0
readonly PACKAGE_DEFAULT_ACTION=uninstall
readonly PACKAGE_RELEASES=https://github.com/5nik7/codex-termux/releases
readonly PACKAGE_FORMAT=codex-termux-package-1
readonly PACKAGE_SCRIPT_PATH=${BASH_SOURCE[0]:-}
readonly -a PACKAGE_ASSETS=(codex-termux codex-termux.bash codex-termux.zsh codex-termux.1 install.sh uninstall.sh README.md CHANGELOG.md config.example LICENSE VERSION)
readonly -a PACKAGE_SOURCES=(bin/codex-termux completions/codex-termux.bash completions/_codex-termux man/codex-termux.1 install.sh uninstall.sh README.md CHANGELOG.md config.example LICENSE VERSION)
readonly -a PACKAGE_LINKS=(bin/codex-termux share/bash-completion/completions/codex-termux share/zsh/site-functions/_codex-termux share/man/man1/codex-termux.1 share/doc/codex-termux/README.md share/doc/codex-termux/CHANGELOG.md share/doc/codex-termux/config.example share/doc/codex-termux/LICENSE)
readonly -a PACKAGE_TARGETS=(codex-termux codex-termux.bash codex-termux.zsh codex-termux.1 README.md CHANGELOG.md config.example LICENSE)
package_action=$PACKAGE_DEFAULT_ACTION package_prefix=${PREFIX:-} package_source='' package_remote=0
package_yes=0 package_check=0 package_dry=0 package_repair=0 package_recover=0 package_color=auto
package_output=${CODEX_TERMUX_OUTPUT:-auto}
package_requested='' package_version='' package_installed='' package_root='' package_current=''
package_tmp='' package_lock='' package_transaction='' package_active=0 package_owned=0
package_reset='' package_cyan='' package_green='' package_yellow='' package_dim=''
package_magenta='' package_white=''
declare -A package_hashes=()

package_line() {
  if [[ -n $* && ${package_help_active:-0} != 1 ]] && ui_pretty 1; then
    local role=info
    case $* in *completed*|Already*) role=success ;; Cancelled*|*newer*|*No\ *) role=warning ;; esac
    ui_message 1 "$role" "$*"
  else printf '%s\n' "$*"; fi
}
package_note() {
  ui_progress_stop
  if ui_pretty 2; then ui_message 2 info "$*"
  else ui_span 2 info '[info]'; printf ' %s\n' "$*" >&2; fi
}
package_die() {
  ui_progress_stop
  if ui_pretty 2; then ui_message 2 error "$*"
  else ui_span 2 error '[error]'; printf ' %s\n' "$*" >&2; fi
  exit 1
}
package_usage_error() {
  if ui_pretty 2; then ui_message 2 error "$*"; else printf 'codex-termux package: %s\n' "$*" >&2; fi
  exit 2
}
package_valid_version() { [[ $1 =~ ^(0|[1-9][0-9]{0,7})\.(0|[1-9][0-9]{0,7})\.(0|[1-9][0-9]{0,7})$ ]]; }
package_newer() {
  local -a first second; local i
  IFS=. read -r -a first <<<"$1"; IFS=. read -r -a second <<<"$2"
  for i in 0 1 2; do
    ((10#${first[i]} > 10#${second[i]})) && return 0
    ((10#${first[i]} < 10#${second[i]})) && return 1
  done
  return 1
}
package_style() {
  case $ui_progress_mode in both|bar|spinner|none) ;; *) package_usage_error 'CODEX_TERMUX_PROGRESS requires both, bar, spinner, or none' ;; esac
  case $package_output in auto|pretty|raw) ;; *) package_usage_error '--output requires auto, pretty, or raw' ;; esac
  ui_output=$package_output; ui_color=$package_color
  case $package_color in auto|always|never) ;; *) package_usage_error '--color requires auto, always, or never' ;; esac
  if ui_colored 1; then
    package_reset=$'\e[0m'; package_cyan=$'\e[1;36m'; package_green=$'\e[1;32m'
    package_yellow=$'\e[1;33m'; package_dim=$'\e[2m'
    package_magenta=$'\e[1;35m'; package_white=$'\e[37m'
  fi
}
package_heading() {
  if [[ ${package_help_active:-0} != 1 ]] && ui_pretty 1; then ui_section 1 "$1"
  elif [[ $package_output == raw ]]; then printf '\n%s\n\n' "$1"
  else printf '\n%s< codex (termux) >%s\n%s%s%s\n\n' "$package_cyan" "$package_reset" "${2:-$package_dim}" "$1" "$package_reset"; fi
}
package_row() {
  if [[ ${package_help_active:-0} != 1 ]] && ui_pretty 1; then ui_field 1 "$1" "$2"; return; fi
  local label_color=$package_green
  [[ $1 != --* && $1 != -h* ]] || label_color=$package_yellow
  printf '  %s%-27s%s %s%s%s\n' "$label_color" "$1" "$package_reset" "$package_white" "$2" "$package_reset"
}
package_help() {
  local package_help_active=1
  package_heading "Wrapper package manager $PACKAGE_TOOL_VERSION" "$package_magenta"
  if [[ $package_action == install ]]; then
    package_row 'Install/update' 'bash install.sh [OPTIONS]'
    package_row '--source DIR' 'Install the built local checkout/source bundle.'
    package_row '--remote' 'Use GitHub Releases, even from a checkout.'
    package_row '--version X.Y.Z' 'Select a published stable wrapper release.'
    package_row '--check' 'Compare versions only; do not install.'
    package_row '--repair' 'Reinstall this version, repairing links and the manual index.'
    package_row '--recover' 'Restore a pending interrupted package transaction.'
  else
    package_row 'Uninstall' 'bash uninstall.sh [OPTIONS]'
  fi
  package_row '--prefix DIR' 'Existing owned prefix; defaults to Termux $PREFIX.'
  package_row '--dry-run' 'Show the proposed operation without changing the prefix.'
  package_row '--yes' 'Explicitly authorize installation/removal/recovery.'
  package_row '--color MODE' 'auto | always | never (auto honors NO_COLOR).'
  package_row '--output MODE' 'auto | pretty | raw (default auto).'
  package_row '-h, --help' 'Show this help.'
  package_line ''
  package_line 'CODEX_TERMUX_PROGRESS=both|spinner|bar|none controls terminal progress.'
  if [[ $package_action == install ]]; then
    package_line 'Local checkouts are detected beside install.sh; otherwise use Releases.'
  fi
  package_line 'Prompts read /dev/tty, including curl/wget piped into Bash.'
  package_line 'Codex npm runtimes, credentials, and shell configuration are preserved.'
}
package_confirm() {
  ui_progress_stop
  ((package_yes)) && return 0
  local answer fd
  if ! { exec {fd}<>/dev/tty; } 2>/dev/null; then
    package_die 'a terminal is required for confirmation; use --yes only after reviewing the operation'
  fi
  if ui_pretty "$fd"; then ui_escape "$1"; ui_span "$fd" warning "$UI_TEXT [y/N] "
  else printf '%s%s [y/N]%s ' "$package_yellow" "$1" "$package_reset" >&"$fd"; fi
  IFS= read -r answer <&"$fd" || answer=''
  exec {fd}>&-
  [[ $answer == y || $answer == Y || $answer == yes || $answer == YES ]]
}
package_regular() {
  [[ -f $1 && ! -L $1 && -r $1 ]] || package_die 'expected a readable, nonsymlink regular package file'
  local size; size=$(stat -c %s -- "$1")
  ((size <= ${2:-2097152})) || package_die 'package file exceeds the size limit'
}
package_read_version() {
  local text extra
  package_regular "$1" 64
  { IFS= read -r text && ! IFS= read -r extra && [[ -z $extra ]]; } <"$1" || package_die 'malformed VERSION file'
  package_valid_version "$text" || package_die 'VERSION must contain one stable numeric version'
  package_version=$text
}
package_digest() { local sum; sum=$(sha256sum <"$1"); printf '%s' "${sum%% *}"; }
package_parents() {
  local relative=$1 parent=$package_prefix part
  local -a pieces; IFS=/ read -r -a pieces <<<"${relative%/*}"
  for part in "${pieces[@]}"; do
    parent=$parent/$part
    [[ ! -L $parent ]] || package_die 'refusing a symlink in a destination parent directory'
    [[ ! -e $parent || -d $parent ]] || package_die 'destination parent is not a directory'
  done
}
package_fingerprint() {
  local file=$1 sum
  if [[ -L $file ]]; then sum=$(readlink -- "$file" | sha256sum); printf 'link:%s' "${sum%% *}"
  elif [[ -f $file ]]; then printf 'file:%s' "$(package_digest "$file")"
  elif [[ -e $file ]]; then printf special
  else printf absent; fi
}
package_validate_prefix() {
  [[ $package_prefix == /* && -d $package_prefix && ! $package_prefix =~ [[:cntrl:]] ]] || package_die '--prefix must be an existing absolute directory without control characters'
  package_prefix=$(cd -P -- "$package_prefix" && pwd)
  case $package_prefix in /|/usr|/usr/local|/bin|/etc|/var) package_die 'refusing a shared system prefix; use Termux or a private owned directory' ;; esac
  [[ $(stat -c %u -- "$package_prefix") == "$(id -u)" && -w $package_prefix ]] || package_die 'prefix must be owned and writable by the current user'
  package_root=$package_prefix/libexec/codex-termux
  package_parents libexec/codex-termux/format
  [[ ! -L $package_root && ( ! -e $package_root || -d $package_root ) ]] || package_die 'invalid package state directory'
}
package_load_installed() {
  local candidate_version=$package_version
  package_owned=0; package_installed=''; package_current=''
  if [[ -e $package_root/format || -L $package_root/format ]]; then
    package_regular "$package_root/format" 64
    [[ $(<"$package_root/format") == "$PACKAGE_FORMAT" ]] || package_die 'unknown installation ownership format'
    package_owned=1
    [[ ! -L $package_root/releases && ! -L $package_root/backups ]] || package_die 'invalid state subdirectory'
    if [[ -e $package_root/pending || -L $package_root/pending ]]; then
      ((package_recover)) || package_die 'an interrupted package transaction is retained; review it, then run install.sh --recover'
    fi
    if [[ -L $package_root/current ]]; then
      package_current=$(readlink -- "$package_root/current")
      [[ $package_current =~ ^releases/([0-9]+\.[0-9]+\.[0-9]+)\.[A-Za-z0-9]{8}$ ]] || package_die 'invalid current package pointer'
      package_regular "$package_root/$package_current/VERSION" 64
      package_read_version "$package_root/$package_current/VERSION"; package_installed=$package_version
      [[ $package_current == releases/"$package_installed".* && ! -L $package_root/releases && ! -L $package_root/$package_current ]] || package_die 'package pointer identity mismatch'
    elif [[ -e $package_root/current ]]; then package_die 'current package pointer is not a symlink'; fi
  elif [[ -e $package_root ]]; then
    package_die 'package directory exists without an ownership record; retain it for manual review'
  fi
  if [[ -z $package_installed && -e $package_prefix/bin/codex-termux ]]; then
    # Inspect a known header as text. Never execute an existing candidate to
    # determine its version before the user authorizes an installation.
    local line limit=0 file=$package_prefix/bin/codex-termux
    [[ -f $file ]] || package_die 'existing command is not a regular script'
    while IFS= read -r line; do
      ((limit+=1)); ((limit <= 20)) || break
      if [[ $line =~ ^readonly[[:space:]]WRAPPER_VERSION=([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then package_installed=${BASH_REMATCH[1]}; break; fi
      if [[ $line =~ ^readonly[[:space:]]VERSION=\"([0-9]+\.[0-9]+\.[0-9]+)\"$ ]]; then package_installed=${BASH_REMATCH[1]}; break; fi
    done <"$file"
    [[ -n $package_installed ]] || package_die 'existing codex-termux has an unknown version; keep it and inspect it manually'
    package_valid_version "$package_installed" || package_die 'invalid existing wrapper version'
  fi
  package_version=$candidate_version
}
# These utilities normally produce no text. Defer an unexpected diagnostic
# until the progress footer is gone. Never capture piped script input.
package_quiet() {
  if [[ -z $ui_progress_fd ]]; then "$@"; return; fi
  local status=0
  "$@" >"$package_tmp/out" 2>"$package_tmp/err" || status=$?
  if [[ -s $package_tmp/out || -s $package_tmp/err ]]; then
    ui_progress_stop
    cat -- "$package_tmp/out"
    cat -- "$package_tmp/err" >&2
  fi
  return "$status"
}
package_download() {
  local url=$1 destination=$2
  if command -v curl >/dev/null 2>&1; then
    package_quiet curl -q --fail --location --silent --show-error --globoff --proto '=https' --proto-redir '=https' --max-redirs 5 --max-filesize 2097152 --connect-timeout 10 --max-time 90 --retry 1 --output "$destination" "$url"
  elif command -v wget >/dev/null 2>&1; then
    package_quiet wget --no-config --no-netrc --no-cookies --hsts-file "$package_tmp/wget-hsts" --https-only --max-redirect=5 --timeout=30 --tries=2 -q -O "$destination" "$url"
  else package_die 'curl or wget is required to download releases'; fi
}
package_manifest() {
  local dir=$1 line hash name i count=0
  local -A allowed=() seen=()
  for name in "${PACKAGE_ASSETS[@]}"; do allowed[$name]=1; done
  package_regular "$dir/SHA256SUMS" 4096
  package_hashes=()
  while IFS= read -r line || [[ -n $line ]]; do
    [[ $line =~ ^([a-f0-9]{64})\ \ ([A-Za-z0-9._-]+)$ ]] || package_die 'malformed checksum manifest'
    hash=${BASH_REMATCH[1]}; name=${BASH_REMATCH[2]}
    [[ -n ${allowed[$name]+yes} && -z ${seen[$name]+yes} ]] || package_die 'unknown or duplicate checksum member'
    seen[$name]=1; package_hashes[$name]=$hash; ((count+=1))
  done <"$dir/SHA256SUMS"
  ((count == ${#PACKAGE_ASSETS[@]})) || package_die 'checksum manifest is incomplete'
  for name in "${PACKAGE_ASSETS[@]}"; do
    package_regular "$dir/$name"
    [[ $(package_digest "$dir/$name") == "${package_hashes[$name]}" ]] || package_die "checksum mismatch: $name"
  done
  local expected=$package_version
  package_read_version "$dir/VERSION"
  [[ $package_version == "$expected" ]] || package_die 'downloaded release version changed during resolution'
  # Bash-only syntax checks: no release file is executed before activation.
  for name in codex-termux install.sh uninstall.sh codex-termux.bash; do package_quiet bash -n "$dir/$name"; done
  local marker=''; while IFS= read -r line; do
    if [[ $line == readonly\ WRAPPER_VERSION=* ]]; then marker=${line#*=}; break; fi
  done <"$dir/codex-termux"
  [[ $marker == "$package_version" ]] || package_die 'wrapper and package versions disagree'
}
package_fetch_payload() {
  local i asset total=$((${#PACKAGE_ASSETS[@]} + 2))
  mkdir -- "$package_tmp/payload"
  ui_progress_start 1 "$total" 'Reading wrapper manifest'
  if [[ -n $package_source ]]; then
    package_regular "$package_source/PACKAGE-SHA256SUMS" 4096
    cp -- "$package_source/PACKAGE-SHA256SUMS" "$package_tmp/payload/SHA256SUMS"
    for i in "${!PACKAGE_ASSETS[@]}"; do
      ui_progress_step "$((i + 2))" "$total" "Copying ${PACKAGE_ASSETS[i]}"
      package_regular "$package_source/${PACKAGE_SOURCES[i]}"
      package_quiet cp -- "$package_source/${PACKAGE_SOURCES[i]}" "$package_tmp/payload/${PACKAGE_ASSETS[i]}"
    done
  else
    package_download "$PACKAGE_RELEASES/download/v$package_version/SHA256SUMS" "$package_tmp/payload/SHA256SUMS"
    for i in "${!PACKAGE_ASSETS[@]}"; do
      asset=${PACKAGE_ASSETS[i]}
      ui_progress_step "$((i + 2))" "$total" "Downloading $asset"
      package_download "$PACKAGE_RELEASES/download/v$package_version/$asset" "$package_tmp/payload/$asset"
    done
  fi
  ui_progress_step "$total" "$total" 'Verifying wrapper files'
  package_manifest "$package_tmp/payload"
}
package_validate_links() {
  local i dest target
  for i in "${!PACKAGE_LINKS[@]}"; do
    package_parents "${PACKAGE_LINKS[i]}"
    dest=$package_prefix/${PACKAGE_LINKS[i]}; target=$package_root/current/${PACKAGE_TARGETS[i]}
    if [[ -e $dest || -L $dest ]]; then
      [[ -f $dest || -L $dest ]] || package_die 'refusing a directory or special file at an installation destination'
      if ((package_owned)) && [[ -n $package_current ]]; then
        [[ -L $dest && $(readlink -- "$dest") == "$target" ]] || package_die "managed entry was changed; retain and review: ${PACKAGE_LINKS[i]}"
      fi
    fi
  done
}
package_acquire() {
  mkdir -p -- "$package_prefix/libexec"
  package_lock=$package_prefix/libexec/.codex-termux-package.lock
  if ! mkdir -m 700 -- "$package_lock" 2>/dev/null; then
    package_lock=''; package_die 'another package operation may be running; do not remove its lock without review'
  fi
  # Revalidate after locking: another invocation may have completed while the
  # user was reading the confirmation prompt.
  local previous=$package_installed previous_current=$package_current
  package_load_installed
  [[ $previous == "$package_installed" && $previous_current == "$package_current" ]] || package_die 'installation changed while awaiting confirmation; run the command again'
  ((package_recover)) || package_validate_links
}
package_begin() {
  [[ ! -L $package_root/backups && ! -L $package_root/releases ]] || package_die 'invalid package state subdirectory'
  mkdir -p -- "$package_root/backups" "$package_root/releases"
  chmod 700 -- "$package_root" "$package_root/backups" "$package_root/releases"
  [[ ! -L $package_root/backups && ! -L $package_root/releases ]] || package_die 'invalid package state subdirectory'
  printf '%s\n' "$PACKAGE_FORMAT" >"$package_root/format"
  package_transaction=$(mktemp -d "$package_root/backups/tx.XXXXXXXX")
  mkdir -- "$package_transaction/links"
  local i dest
  for i in "${!PACKAGE_LINKS[@]}"; do
    dest=$package_prefix/${PACKAGE_LINKS[i]}
    if [[ -e $dest || -L $dest ]]; then cp -aP -- "$dest" "$package_transaction/links/$i"; fi
  done
  if [[ -L $package_root/current ]]; then cp -P -- "$package_root/current" "$package_transaction/current"; fi
  printf '%s\n' "${package_transaction##*/}" >"$package_root/pending"
  package_active=1
}
package_refresh_man_index() {
  local directory=$package_prefix/share/man
  [[ -d $directory ]] || return 0
  if ! command -v makewhatis >/dev/null 2>&1; then
    package_note 'Manual index not refreshed: makewhatis is unavailable.'
    return 0
  fi
  # Do not follow a substituted index or overwrite a surviving index build.
  if [[ -L $directory/mandoc.db || ( -e $directory/mandoc.db && ( ! -f $directory/mandoc.db || ! -O $directory/mandoc.db ) ) || -e $directory/mandoc.db~ || -L $directory/mandoc.db~ ]]; then
    package_note 'Manual index not refreshed: retain and review mandoc.db / mandoc.db~.'
    return 0
  fi
  if ! package_quiet makewhatis "$directory"; then
    package_note "Manual index refresh failed; retry makewhatis for: $directory"
  fi
}
package_restore() {
  local transaction=$1 i dest before current expected temp
  [[ -d $transaction/links && ! -L $transaction && ! -L $transaction/links ]] || return 1
  # Refuse to overwrite an unrelated edit made after an interrupted operation.
  for i in "${!PACKAGE_LINKS[@]}"; do
    package_parents "${PACKAGE_LINKS[i]}"
    dest=$package_prefix/${PACKAGE_LINKS[i]}; before=$transaction/links/$i
    current=$(package_fingerprint "$dest") || return 1
    if [[ $current != absent && $current != "$(package_fingerprint "$before")" ]]; then
      [[ -L $dest && $(readlink -- "$dest") == "$package_root/current/${PACKAGE_TARGETS[i]}" ]] || return 1
    fi
  done
  for i in "${!PACKAGE_LINKS[@]}"; do
    dest=$package_prefix/${PACKAGE_LINKS[i]}; before=$transaction/links/$i
    if [[ -e $before || -L $before ]]; then
      temp=$(mktemp "${dest%/*}/.codex-termux-restore.XXXXXXXX") || return 1
      cp -aP --remove-destination -- "$before" "$temp" || return 1
      mv -fT -- "$temp" "$dest" || return 1
    else rm -f -- "$dest" || return 1; fi
  done
  if [[ -L $transaction/current ]]; then
    temp=$package_root/.current-restore-$$
    [[ ! -e $temp && ! -L $temp ]] || return 1
    cp -P -- "$transaction/current" "$temp" || return 1
    mv -fT -- "$temp" "$package_root/current" || return 1
  else rm -f -- "$package_root/current" || return 1; fi
  rm -f -- "$package_root/pending" || return 1
  package_active=0
  package_refresh_man_index
}
package_cleanup() {
  local status=$?
  trap - EXIT INT TERM HUP
  ui_progress_stop
  if ((package_active)); then
    if package_restore "$package_transaction"; then
      package_note 'the incomplete operation was rolled back; original entries were restored'
    else
      package_note 'recovery is incomplete; backups and pending state were retained'
      package_note 'review the prefix, then use install.sh --recover'
      status=1
    fi
  fi
  if [[ -n $package_lock ]]; then rmdir -- "$package_lock" 2>/dev/null || true; fi
  if [[ -n $package_tmp ]]; then rm -rf -- "$package_tmp"; fi
  exit "$status"
}
package_apply_install() {
  ui_progress_start 1 3 'Backing up wrapper files'
  package_begin
  ui_progress_step 2 3 "Installing codex-termux $package_version"
  local version_dir manual_dir i dest temp
  version_dir=$(mktemp -d "$package_root/releases/$package_version.XXXXXXXX")
  cp -- "$package_tmp/payload/"* "$version_dir/"
  chmod 644 -- "$version_dir/"*
  chmod 755 -- "$version_dir/codex-termux" "$version_dir/install.sh" "$version_dir/uninstall.sh"
  # mandoc ignores symlinks whose resolved target is outside its man tree.
  # Keep the immutable manual there, still selected by the single current
  # pointer. Old manual directories are retained with old package payloads.
  mkdir -p -- "$package_prefix/share/man"
  manual_dir=$(mktemp -d "$package_prefix/share/man/.codex-termux-$package_version.XXXXXXXX")
  mv -- "$version_dir/codex-termux.1" "$manual_dir/codex-termux.1"
  ln -s -- "$manual_dir/codex-termux.1" "$version_dir/codex-termux.1"
  # Existing installations already have all stable links. Initial adoption also
  # snapshots any standalone wrapper/completion/man files before replacement.
  for i in "${!PACKAGE_LINKS[@]}"; do
    dest=$package_prefix/${PACKAGE_LINKS[i]}
    mkdir -p -- "${dest%/*}"
    if [[ -L $dest && $(readlink -- "$dest") == "$package_root/current/${PACKAGE_TARGETS[i]}" ]]; then continue; fi
    temp=$(mktemp "${dest%/*}/.codex-termux-link.XXXXXXXX")
    rm -- "$temp"
    ln -s -- "$package_root/current/${PACKAGE_TARGETS[i]}" "$temp"
    mv -fT -- "$temp" "$dest"
  done
  temp=$(mktemp "$package_root/.current.XXXXXXXX")
  rm -- "$temp"
  ln -s -- "releases/${version_dir##*/}" "$temp"
  mv -fT -- "$temp" "$package_root/current"
  rm -- "$package_root/pending"
  package_active=0
  ui_progress_step 3 3 'Refreshing manual index'
  package_refresh_man_index
  ui_progress_stop
  if ui_pretty 1; then ui_message 1 success "codex-termux $package_version installed."
  else printf '\n%s[done]%s codex-termux %s installed.\n' "$package_green" "$package_reset" "$package_version"; fi
  package_line "Backups retained: $package_transaction"
  package_line 'Next: codex-termux --help | man codex-termux'
  package_line 'Fresh Termux: codex-termux setup, then codex-termux login'
}
package_apply_uninstall() {
  ui_progress_start 1 3 'Backing up wrapper files'
  package_begin
  ui_progress_step 2 3 'Removing wrapper links'
  local relative
  for relative in "${PACKAGE_LINKS[@]}"; do rm -f -- "$package_prefix/$relative"; done
  rm -- "$package_root/current"
  rm -- "$package_root/pending"
  package_active=0
  ui_progress_step 3 3 'Refreshing manual index'
  package_refresh_man_index
  ui_progress_stop
  if ui_pretty 1; then ui_message 1 success 'Wrapper command, completions, manual, and documentation links removed.'
  else printf '\n%s[done]%s Wrapper command, completions, manual, and documentation links removed.\n' "$package_green" "$package_reset"; fi
  package_line 'Codex npm runtimes, credentials, configuration, and shell startup are unchanged.'
  package_line "Recovery copies and package history retained: $package_root"
}
package_main() {
  local flag source_explicit=0 here i
  local -A seen=()
  while (($#)); do
    flag=$1; shift
    case $flag in -h|--help) package_style; package_help; return ;; esac
    [[ $flag =~ ^--[a-z-]+$ && -z ${seen[$flag]+yes} ]] || package_usage_error 'invalid or repeated package option'
    seen[$flag]=1
    case $flag in
      --yes) package_yes=1 ;; --check) package_check=1 ;; --dry-run) package_dry=1 ;;
      --repair) package_repair=1 ;; --recover) package_recover=1 ;; --remote) package_remote=1 ;;
      --source|--prefix|--version|--color|--output)
        (($#)) && [[ -n $1 ]] || package_usage_error "$flag requires a value"
        case $flag in
          --source) package_source=$1; source_explicit=1 ;;
          --prefix) package_prefix=$1 ;;
          --version) package_requested=$1; package_remote=1 ;;
          --color) package_color=$1; ui_color=$1 ;;
          --output) package_output=$1; ui_output=$1 ;;
        esac; shift ;;
      *) package_usage_error 'unknown package option' ;;
    esac
  done
  (( ! source_explicit || ! package_remote )) || package_usage_error '--source cannot be combined with --remote/--version'
  (( ! package_check || (! package_repair && ! package_yes && ! package_recover && ! package_dry) )) || package_usage_error '--check cannot be combined with mutation options'
  if [[ $package_action == uninstall ]]; then
    (( ! source_explicit && ! package_remote && ! package_repair && ! package_check && ! package_recover )) || package_usage_error 'uninstall accepts only --prefix, --dry-run, --yes, --color, and --output'
  fi
  (( ! package_recover || (! source_explicit && ! package_remote && ! package_repair && ! package_check) )) || package_usage_error '--recover cannot install or download a package'
  [[ -z $package_requested ]] || package_valid_version "$package_requested" || package_usage_error '--version must be X.Y.Z'
  package_style
  command -v cat >/dev/null 2>&1 || ui_progress_mode=none
  for flag in sha256sum stat id readlink mktemp cp mv ln rm rmdir mkdir chmod dirname bash; do command -v "$flag" >/dev/null 2>&1 || package_die "required utility missing: $flag"; done
  package_validate_prefix
  local temp_base=${TMPDIR:-${PREFIX:+$PREFIX/tmp}}; temp_base=${temp_base:-/tmp}
  package_tmp=$(mktemp -d "$temp_base/codex-termux-package.XXXXXXXX") || package_die 'cannot create private temporary directory; check TMPDIR'
  trap package_cleanup EXIT
  trap 'exit 130' INT; trap 'exit 143' TERM; trap 'exit 129' HUP
  package_load_installed
  if ((package_recover)); then
    [[ -f $package_root/pending && ! -L $package_root/pending ]] || { package_line 'No interrupted package transaction found.'; return; }
    local transaction; transaction=$(<"$package_root/pending")
    [[ $transaction =~ ^tx\.[A-Za-z0-9]{8}$ ]] || package_die 'invalid recovery record'
    package_heading 'Recover interrupted wrapper operation'
    package_line "Backup: $package_root/backups/$transaction"
    (( ! package_dry )) || return 0
    package_confirm 'Restore the recorded package entries?' || { package_line 'Cancelled. Nothing changed.'; return; }
    package_acquire
    ui_progress_start 1 1 'Restoring wrapper files'
    package_restore "$package_root/backups/$transaction" || package_die 'recovery refused a conflicting edit; backups are intact'
    ui_progress_stop
    package_line 'Recovery completed.'; return
  fi
  if [[ $package_action == uninstall ]]; then
    [[ -n $package_current ]] || { package_line 'No package-managed installation found. Standalone files were preserved.'; return; }
    package_validate_links
    package_heading "Uninstall codex-termux $package_installed"
    for flag in "${PACKAGE_LINKS[@]}"; do package_row 'remove' "$flag"; done
    package_line 'Credentials, configuration, npm runtimes, and recovery copies stay intact.'
    (( ! package_dry )) || { package_line 'Preview only. Nothing changed.'; return; }
    package_confirm 'Uninstall these wrapper package files?' || { package_line 'Cancelled. Nothing changed.'; return; }
    package_acquire; package_apply_uninstall; return
  fi
  if [[ -z $package_source && -f $PACKAGE_SCRIPT_PATH ]] && (( ! package_remote )); then
    here=$(cd -P -- "$(dirname -- "$PACKAGE_SCRIPT_PATH")" && pwd)
    if [[ -f $here/VERSION && -f $here/bin/codex-termux ]]; then package_source=$here; fi
  fi
  if [[ -n $package_source ]]; then
    [[ -d $package_source ]] || package_die 'source directory is missing'
    package_source=$(cd -P -- "$package_source" && pwd)
    package_read_version "$package_source/VERSION"
  elif [[ -n $package_requested ]]; then package_version=$package_requested
  else
    ((package_dry)) || ui_progress_start 1 1 'Checking wrapper release'
    package_download "$PACKAGE_RELEASES/latest/download/VERSION" "$package_tmp/VERSION"
    ui_progress_stop
    package_read_version "$package_tmp/VERSION"
  fi
  package_heading 'Install / update wrapper package'
  package_row Installed "${package_installed:-not installed}"
  package_row Available "$package_version"
  if [[ $package_installed == "$package_version" ]] && (( ! package_repair )); then
    package_line 'Already at this version. Nothing changed. Use --repair to reinstall links and refresh the manual index.'; return
  fi
  if [[ -n $package_installed && $package_installed != "$package_version" ]] && ! package_newer "$package_version" "$package_installed"; then
    package_line 'Installed version is newer. No downgrade performed.'; return
  fi
  (( ! package_check )) || { package_line 'A wrapper package installation/update is available. Nothing installed.'; return; }
  package_validate_links
  for flag in "${PACKAGE_LINKS[@]}"; do package_row install "$flag"; done
  (( ! package_dry )) || { package_line 'Preview only. Nothing changed.'; return; }
  package_fetch_payload
  package_confirm "Install verified codex-termux $package_version and these files?" || { package_line 'Cancelled. Nothing changed.'; return; }
  package_acquire; package_apply_install
}

# No mutation occurs until this final invocation; download the complete script
# before running it when you want to inspect the bootstrap bytes first.
package_main "$@"
