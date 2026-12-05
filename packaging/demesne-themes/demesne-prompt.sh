# Demesne's terminal, shell side (bash).
#
# The prompt is the folder in the theme's blue, the git branch in grey and a
# quiet chevron: "demesne-linux main ›". Colours are the terminal's own ANSI
# blue and grey, so they follow the theme.
#
# Under a command, one quiet line appears only when it helps:
#   ✕ Failed  ·  why                               (the command failed)
#   ✓ Done in 4m 02s                               (it took a while)
# When a command changed files in your home, nothing is printed under it: the
# next prompt shows a small grey "3 changed · undo" at its right end, and it is
# gone at the command after.
# The actions are links (click them in COSMIC Terminal) and commands too:
#   why        ask Demesne why the last command failed
#   undo [N]   put back what the last (or Nth) command changed
#   changes    list recent changes; "changes N" shows one
#   ? text     a line starting with "?" goes to Demesne instead of the shell
#              (same as: ask text)
# Undo works from a snapper snapshot of /home taken just before each command
# (btrfs, instant; dropped again when nothing changed). Commands that only
# read (ls, cat, git status, ...) are not snapshotted.
#
# DEMESNE_TERM_UNDO=0 turns snapshots off; DEMESNE_KEEP_PROMPT=1 (or your own
# PS1 in ~/.bashrc) keeps Fedora's prompt and all of this off.

if [ -n "${BASH_VERSION:-}" ] && [ -n "${PS1:-}" ] && [ -z "${DEMESNE_KEEP_PROMPT:-}" ] \
   && [ -z "${__demesne_term_loaded:-}" ]; then
__demesne_term_loaded=1
__demesne_term=/usr/libexec/demesne-term

# ---------------------------------------------------------------- prompt
__demesne_branch() {   # the git branch, read from .git/HEAD without running git
    local d=$PWD head
    while [[ -n "$d" ]]; do
        if [[ -f "$d/.git/HEAD" ]]; then
            read -r head <"$d/.git/HEAD"
            if [[ "$head" == "ref: refs/heads/"* ]]; then
                __demesne_br=" ${head#ref: refs/heads/}"
            else
                __demesne_br=" ${head:0:7}"
            fi
            return
        elif [[ -f "$d/.git" ]]; then   # worktree or submodule
            local gd; read -r gd <"$d/.git"; gd=${gd#gitdir: }
            [[ "$gd" != /* ]] && gd="$d/$gd"
            if [[ -f "$gd/HEAD" ]]; then
                read -r head <"$gd/HEAD"
                __demesne_br=" ${head#ref: refs/heads/}"
                [[ "$head" == ref:* ]] || __demesne_br=" ${head:0:7}"
            fi
            return
        fi
        d=${d%/*}
    done
    __demesne_br=""
}
PS1='\[\e[1;34m\]\W\[\e[0;90m\]${__demesne_br}\[\e[0m\] \[\e[90m\]›\[\e[0m\] '

# --------------------------------------------------------- command hooks
__demesne_readonly() {   # true for commands that only read, so need no snapshot
    [[ "$1" == *'>'* || "$1" == *'tee '* ]] && return 1   # writes through a redirect
    local w=($1)
    case "${w[0]}" in
        ls|ll|la|l|cd|pwd|cat|less|more|head|tail|grep|egrep|rg|fd|find|tree|bat|man|info|help|\
        echo|printf|clear|reset|history|which|type|whereis|file|stat|wc|du|df|free|top|htop|btop|\
        ps|pgrep|journalctl|uptime|whoami|id|env|printenv|date|cal|jq|ping|ip|ss|exit|true|false|\
        sleep|why|undo|changes|ask|demesne-term|z|pushd|popd|dirs|alias|unalias|source|.|export|\
        set|unset|fg|bg|jobs|kill|ssh|lsblk|lscpu|lspci|lsusb|hostnamectl|uname|neofetch|fastfetch)
            return 0 ;;
        git)
            case "${w[1]}" in
                status|log|diff|show|branch|remote|fetch|blame|grep|ls-files|rev-parse|describe|shortlog|reflog) return 0 ;;
            esac ;;
        systemctl)
            case "${w[1]}" in status|list-units|list-timers|is-active|is-enabled|cat|show) return 0 ;; esac ;;
        sudo|dnf|rpm|flatpak) return 0 ;;   # system changes: "demesne undo" covers updates
    esac
    return 1
}

__demesne_preexec() {
    [[ -n "${__demesne_armed:-}" && -z "${__demesne_inprompt:-}" ]] || return 0
    [[ -n "${COMP_LINE:-}" ]] && return 0
    case "$BASH_COMMAND" in __demesne_*) return 0 ;; esac
    __demesne_armed=
    local line
    line=$(HISTTIMEFORMAT='' builtin history 1)
    line=${line#*[0-9]  }
    [[ -n "$line" ]] || line=$BASH_COMMAND
    __demesne_cmd=$line
    __demesne_start=$EPOCHSECONDS
    __demesne_pre=
    if [[ "${DEMESNE_TERM_UNDO:-1}" != 0 && -x "$__demesne_term" \
          && ( "$PWD" == "$HOME" || "$PWD" == "$HOME"/* ) ]] && ! __demesne_readonly "$line"; then
        __demesne_pre=$("$__demesne_term" pre 2>/dev/null)
    fi
    return 0
}

__demesne_link() {   # OSC 8 link: text, url[, colour: blue, or 90 for grey]
    printf '\e]8;;%s\e\\\e[%sm%s\e[0m\e]8;;\e\\' "$2" "${3:-34}" "$1"
}

__demesne_fmt() {
    local s=$1
    if (( s < 60 )); then printf '%ss' "$s"
    elif (( s < 3600 )); then printf '%dm %02ds' $((s / 60)) $((s % 60))
    else printf '%dh %02dm' $((s / 3600)) $((s % 3600 / 60)); fi
}

__demesne_precmd() {
    local code=$?
    __demesne_inprompt=1
    __demesne_branch
    [[ -n "${__demesne_cmd:-}" ]] || return 0
    local cmd=$__demesne_cmd secs=$(( EPOCHSECONDS - ${__demesne_start:-$EPOCHSECONDS} ))
    __demesne_cmd=
    local parts=() sep=$'  \e[90m·\e[0m  ' tok hint= hintw=0
    case "$cmd" in why|why\ *|undo|undo\ *|changes|changes\ *|ask\ *|clear|reset) ;;   # no line under these
    *)
        if (( code != 0 && code != 130 && code != 148 )); then
            tok=$("$__demesne_term" fail "$code" "$secs" "$PWD" "$cmd" 2>/dev/null)
            local after=; (( secs >= 10 )) && after=" after $(__demesne_fmt "$secs")"
            parts+=($'\e[31m✕ Failed'"$after"$'\e[0m')
            parts+=("$(__demesne_link 'why' "demesne-term:why?t=$tok")")
        fi
        if [[ -n "${__demesne_pre:-}" ]]; then
            local id n
            read -r id tok n < <("$__demesne_term" post "$__demesne_pre" "$code" "$secs" "$PWD" "$cmd" 2>/dev/null)
            if [[ -n "${n:-}" ]]; then
                # No line for it: a quiet hint at the right end of the next prompt.
                hint=$'\e[90m'"$n changed · "$'\e[0m'"$(__demesne_link 'undo' "demesne-term:undo?id=$id&t=$tok" 90)"
                hintw=$(( ${#n} + 15 ))
            fi
        fi
        if (( ${#parts[@]} == 0 && code == 0 && secs >= 30 )); then
            parts+=($'\e[32m✓ Done in '"$(__demesne_fmt "$secs")"$'\e[0m')
        fi ;;
    esac
    __demesne_pre=
    if (( ${#parts[@]} )); then
        local out=${parts[0]} i
        for (( i = 1; i < ${#parts[@]}; i++ )); do out+="$sep${parts[i]}"; done
        printf '%s\n' "$out"
    fi
    # a blank line before the next prompt keeps commands apart
    case "$cmd" in clear|reset) ;; *) printf '\n' ;; esac
    # the hint is drawn first at the right end of the line; the prompt then
    # draws over the start of the same line
    if [[ -n "$hint" ]] && (( ${COLUMNS:-0} > hintw + 30 )); then
        printf '\e[%dG%s\r' $(( COLUMNS - hintw )) "$hint"
    fi
}
__demesne_arm() { __demesne_inprompt=; __demesne_armed=1; }

# -------------------------------------------------------------- commands
why()     { "$__demesne_term" why && printf '\e[90mAsked Demesne why. The answer comes up in the composer.\e[0m\n'; }
undo()    { "$__demesne_term" undo "$@"; }
changes() { if [[ -n "${1:-}" ]]; then "$__demesne_term" diff "$1"; else "$__demesne_term" list; fi; }
ask() {
    [[ $# -gt 0 ]] || { echo "ask: what should Demesne do? (e.g. ask why is the build slow)"; return 2; }
    local text="$*"
    if command -v demesne-composer >/dev/null; then
        ( demesne-composer --ask "$text" --from Terminal --about "$PWD" >/dev/null 2>&1 & )
        printf '\e[90mSent to Demesne. It answers in the composer.\e[0m\n'
    else
        echo "ask: the composer isn't installed" >&2; return 1
    fi
}

# "? text" at the start of a line goes to ask, quoted, so apostrophes and
# globs in a sentence are safe.
__demesne_qline() {
    if [[ "$READLINE_LINE" == '?' || "$READLINE_LINE" == '? '* ]]; then
        local t=${READLINE_LINE#\?}; t=${t# }
        if [[ -n "$t" ]]; then READLINE_LINE="ask '${t//\'/\'\\\'\'}'"; else READLINE_LINE="ask"; fi
        READLINE_POINT=${#READLINE_LINE}
    fi
}
if [[ $- == *i* ]]; then
    bind -x '"\C-x\C-q": __demesne_qline' 2>/dev/null
    bind '"\C-x\C-j": accept-line' 2>/dev/null
    bind '"\C-m": "\C-x\C-q\C-x\C-j"' 2>/dev/null
    bind '"\C-j": "\C-x\C-q\C-x\C-j"' 2>/dev/null
fi

trap '__demesne_preexec' DEBUG
if [[ "$(declare -p PROMPT_COMMAND 2>/dev/null)" == "declare -a"* ]]; then
    PROMPT_COMMAND=(__demesne_precmd "${PROMPT_COMMAND[@]}" __demesne_arm)
else
    PROMPT_COMMAND=(__demesne_precmd ${PROMPT_COMMAND:+"$PROMPT_COMMAND"} __demesne_arm)
fi
__demesne_armed=1
fi
