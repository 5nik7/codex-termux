# Static grammar except for installed runtime operands. Never start Codex,
# Node, a service or a registry check. The command revalidates every choice.
_codex_termux_runtimes() {
  local action=$1 prefix=$2 data=${CODEX_TERMUX_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/codex-termux}
  local schema current=system previous=- extra dir id row picked
  local number='(0|[1-9][0-9]{0,7})' pattern
  pattern="^v$number\\.$number\\.$number-[a-f0-9]{16}$"
  local -a ids=() rows=()
  [[ -z ${CODEX_TERMUX_CODEX_BIN:-} && $data == /* && $data != / &&
     $data != *[[:cntrl:]]* && ! -L $data && ! -L $data/runtimes ]] || return 0
  if [[ -e $data/selection || -L $data/selection ]]; then
    [[ ! -L $data/selection && -f $data/selection && -O $data/selection && -r $data/selection ]] || return 0
    { IFS= read -r schema && IFS= read -r current && IFS= read -r previous &&
      ! IFS= read -r extra && [[ -z $extra && $schema == 1 &&
        ( $current == system || $current =~ $pattern ) &&
        ( $previous == - || $previous == system || $previous =~ $pattern ) ]]; } < "$data/selection" || return 0
  fi
  if [[ $action == switch && ${PREFIX:-} == /* && -f $PREFIX/lib/node_modules/@openai/codex/bin/codex.js ]]; then
    ids+=(system)
  fi
  if [[ -d $data/runtimes && -O $data/runtimes ]]; then
    for dir in "$data"/runtimes/v*; do
      id=${dir##*/}
      [[ $id =~ $pattern &&
         ! -L $dir && -d $dir && -O $dir && ! -L $dir/identity.json &&
         -f $dir/identity.json && -O $dir/identity.json ]] || continue
      [[ $action == switch || $id != "$current" ]] && ids+=("$id")
    done
  fi
  for id in "${ids[@]}"; do
    [[ $id == "$prefix"* ]] || continue
    COMPREPLY+=("$id")
    row=$id
    [[ $id != "$current" ]] || row+='  (current)'
    [[ $id != "$previous" ]] || row+='  (previous)'
    rows+=("$row")
  done
  if [[ -z $prefix && $- == *i* && -t 0 && -t 2 && ${TERM:-dumb} != dumb ]] &&
     ((${#rows[@]})) && type -P fzf >/dev/null; then
    COMPREPLY=()
    picked=$(printf '%s\n' "${rows[@]}" | FZF_DEFAULT_OPTS='' FZF_DEFAULT_OPTS_FILE='' command fzf \
      --no-multi --layout=reverse --nth=1 --prompt="$action runtime> ") || return 0
    for row in "${rows[@]}"; do
      [[ $row != "$picked" ]] || COMPREPLY=("${row%% *}")
    done
  fi
}

_codex_termux_complete() {
  local cur=${COMP_WORDS[COMP_CWORD]} prev=${COMP_WORDS[COMP_CWORD-1]:-}
  local word action='' sub='' i=1 j pending backend operation choices canonical
  local -A used=()
  local -a candidates=()
  COMPREPLY=()
  while ((i < COMP_CWORD)); do
    word=${COMP_WORDS[i]}
    case $word in
      --wrapper-color|--wrapper-banner|--wrapper-output|--wrapper-config) i=$((i+2)); continue ;;
      --wrapper-no-config|--wrapper-no-update|--wrapper-debug|--wrapper-dry-run) i=$((i+1)); continue ;;
    esac
    action=$word; i=$((i+1)); break
  done
  case $prev in
    --wrapper-color|--wrapper-banner) [[ -z $action ]] || return 0; COMPREPLY=($(compgen -W 'auto always never' -- "$cur")); return ;;
    --wrapper-output) [[ -z $action ]] || return 0; COMPREPLY=($(compgen -W 'auto pretty raw' -- "$cur")); return ;;
    --wrapper-config) [[ -z $action ]] || return 0; mapfile -t COMPREPLY < <(compgen -f -- "$cur"); return ;;
  esac
  if [[ -z $action ]]; then
    COMPREPLY=($(compgen -W 'run chatgpt connect login login-api status logout doctor test setup manage completion help --help --version --wrapper-version --wrapper-info --wrapper-dry-run --wrapper-no-update --wrapper-color --wrapper-banner --wrapper-output --wrapper-config --wrapper-no-config --wrapper-debug' -- "$cur")); return
  fi
  if [[ $action == manage ]]; then
    if ((i == COMP_CWORD)); then COMPREPLY=($(compgen -W 'check auth-check server list switch delete remove rm update rollback self-update uninstall config help' -- "$cur")); return; fi
    sub=${COMP_WORDS[i]}
    case $sub in
      server)
        if ((i+1 == COMP_CWORD)); then
          COMPREPLY=($(compgen -W 'start status stop restart enable disable is-enabled logs check help' -- "$cur")); return
        fi
        operation=${COMP_WORDS[i+1]}; backend=''; pending=''; j=$((i+2))
        while ((j < COMP_CWORD)); do
          word=${COMP_WORDS[j]}
          case $word in -w) word=--wait ;; -n) word=--lines ;; -f) word=--follow ;; esac
          [[ -n $word ]] || return 0
          [[ -z ${used[$word]+yes} ]] || return 0
          used[$word]=1
          case $word in
            --backend|--auth|--port|--wait|--lines)
              if ((j+1 == COMP_CWORD)); then pending=$word; break; fi
              [[ $word != --backend ]] || backend=${COMP_WORDS[j+1]}
              j=$((j+2)) ;;
            --follow) j=$((j+1)) ;;
            *) return 0 ;;
          esac
        done
        choices='--backend --help'
        case $operation in
          start)
            [[ $backend == managed ]] || choices+=' --wait -w'
            [[ $backend == runit ]] || choices+=' --auth --port' ;;
          stop) [[ $backend == managed ]] || choices+=' --wait -w' ;;
          restart|enable|disable) choices+=' --wait -w' ;;
          logs) choices+=' --follow -f --lines -n' ;;
          status|is-enabled|check) ;;
          *) return 0 ;;
        esac
        if [[ $backend == managed && $operation != start && $operation != status && $operation != stop ]] ||
           [[ -n ${used[--backend]+yes} && $pending != --backend && $backend != managed && $backend != runit ]]; then choices='--help'; fi
        if [[ -n $pending ]]; then
          [[ " $choices " == *" $pending "* ]] || return 0
          case $pending in
            --backend) COMPREPLY=($(compgen -W 'runit managed' -- "$cur")) ;;
            --auth) COMPREPLY=($(compgen -W 'inherited chatgpt' -- "$cur")) ;;
          esac
          return 0
        fi
        for word in $choices; do
          canonical=$word
          case $word in -w) canonical=--wait ;; -n) canonical=--lines ;; -f) canonical=--follow ;; esac
          [[ -n ${used[$canonical]+yes} ]] || candidates+=("$word")
        done
        COMPREPLY=($(compgen -W "${candidates[*]}" -- "$cur")) ;;
      check|auth-check|list)
        ((i+1 == COMP_CWORD)) || return 0
        COMPREPLY=($(compgen -W '--json' -- "$cur")) ;;
      switch|delete|remove|rm)
        ((i+1 == COMP_CWORD)) || return 0
        _codex_termux_runtimes "$sub" "$cur" ;;
      update)
        for ((j=i+1; j<COMP_CWORD; j++)); do
          word=${COMP_WORDS[j]}
          case $word in
            --check|--json|--yes) ;;
            --version) ((++j < COMP_CWORD)) || return 0 ;;
            *) return 0 ;;
          esac
          [[ -z ${used[$word]+yes} ]] || return 0
          used[$word]=1
        done
        if [[ -n ${used[--check]+yes}${used[--json]+yes} ]]; then
          [[ -z ${used[--yes]+yes}${used[--version]+yes} ]] || return 0
          choices='--check --json'
        elif [[ -n ${used[--yes]+yes}${used[--version]+yes} ]]; then choices='--yes --version'
        else choices='--check --yes --version'; fi
        for word in $choices; do
          [[ -n ${used[$word]+yes} || $word != "$cur"* ]] || COMPREPLY+=("$word")
        done ;;
      rollback)
        ((i+1 == COMP_CWORD)) || return 0
        COMPREPLY=($(compgen -W '--yes' -- "$cur")) ;;
      self-update|uninstall)
        case $prev in
          --prefix|--source) mapfile -t COMPREPLY < <(compgen -d -- "$cur"); return ;;
          --version) return 0 ;;
          --output) COMPREPLY=($(compgen -W 'auto pretty raw' -- "$cur")); return ;;
          --color) COMPREPLY=($(compgen -W 'auto always never' -- "$cur")); return ;;
        esac
        if [[ $sub == self-update ]]; then
          COMPREPLY=($(compgen -W '--check --dry-run --yes --version --prefix --source --remote --repair --recover --color --output --help' -- "$cur"))
        else COMPREPLY=($(compgen -W '--dry-run --yes --prefix --color --output --help' -- "$cur")); fi ;;
      config) if ((i+1 == COMP_CWORD)); then COMPREPLY=($(compgen -W 'show example' -- "$cur")); fi ;;
    esac
  elif [[ $action == connect ]]; then
    while ((i < COMP_CWORD)); do
      word=${COMP_WORDS[i]}
      [[ -n $word ]] || return 0
      [[ -z ${used[$word]+yes} ]] || return 0
      used[$word]=1
      case $word in
        --chatgpt) i=$((i+1)) ;;
        --backend)
          if ((i+1 == COMP_CWORD)); then COMPREPLY=($(compgen -W 'runit managed' -- "$cur")); return; fi
          case ${COMP_WORDS[i+1]} in runit|managed) ;; *) return 0 ;; esac
          i=$((i+2)) ;;
        *) return 0 ;;
      esac
    done
    [[ -n ${used[--chatgpt]+yes} ]] || candidates+=(--chatgpt)
    [[ -n ${used[--backend]+yes} ]] || candidates+=(--backend)
    candidates+=(-- resume fork)
    COMPREPLY=($(compgen -W "${candidates[*]}" -- "$cur"))
  elif [[ $action == completion && $i == "$COMP_CWORD" ]]; then
    COMPREPLY=($(compgen -W 'bash zsh' -- "$cur"))
  elif [[ $action == setup ]]; then
    [[ $prev != --version ]] || return 0
    COMPREPLY=($(compgen -W '--yes --version' -- "$cur"))
  elif [[ $action == --wrapper-info ]]; then
    COMPREPLY=($(compgen -W '--json' -- "$cur"))
  fi
  return 0
}
complete -F _codex_termux_complete codex-termux
