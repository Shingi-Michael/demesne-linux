# Demesne's shell prompt in the Milky Way look: the folder in the theme's blue,
# then a quiet chevron ("~/Work ›"). The colours are the terminal's own ANSI
# blue and grey, so they follow the theme. Set DEMESNE_KEEP_PROMPT=1 (or your
# own PS1 in ~/.bashrc) to keep Fedora's prompt.
if [ -n "${BASH_VERSION:-}" ] && [ -n "${PS1:-}" ] && [ -z "${DEMESNE_KEEP_PROMPT:-}" ]; then
    PS1='\[\e[34m\]\w\[\e[0m\] \[\e[90m\]›\[\e[0m\] '
fi
