#!/bin/bash
# demesne-boot-image: a new boot image is tried for one start before it
# replaces the one that works. Stand-ins replace kernel-install, bootctl and
# lsinitrd; nothing here touches a real EFI system partition.
set -u
here=$(cd "$(dirname "$0")/../.." && pwd)
tool=$here/packaging/demesne-desktop/demesne-boot-image
plugin=$here/packaging/demesne-desktop/05-demesne-esp.install
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails+1)); }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

mkdir -p "$t/bin" "$t/esp/EFI/Linux" "$t/mod/9.9/" "$t/state"
touch "$t/mod/9.9/vmlinuz"
echo old > "$t/esp/EFI/Linux/demesne-desktop-9.9.efi"
cat > "$t/bin/kernel-install" <<'S'
#!/bin/sh
# kernel-install add VERSION IMAGE, honouring BOOT_ROOT like the real one.
[ "$1" = add ] || exit 1
[ -n "$FAIL_BUILD" ] && exit 0
echo "new for $2" > "$BOOT_ROOT/EFI/Linux/demesne-desktop-$2.efi"
S
cat > "$t/bin/bootctl" <<S
#!/bin/sh
echo "\$*" >> "$t/bootctl.log"
S
cat > "$t/bin/lsinitrd" <<'S'
#!/bin/sh
echo "-rwxr-xr-x 1 root root 1 usr/sbin/plymouthd"
# A real listing goes on for thousands of lines after the match.
i=0; while [ $i -lt 20000 ]; do echo "-rw-r--r-- 1 root root 1 usr/lib/modules/x/file$i.ko"; i=$((i+1)); done
S
cat > "$t/bin/ukify" <<'S'
#!/bin/sh
exit 0
S
chmod +x "$t"/bin/*
export PATH="$t/bin:$PATH" DEMESNE_KERNEL=9.9 DEMESNE_BOOT_AS_ROOT=1 DEMESNE_BOOT_ESP="$t/esp" \
       DEMESNE_BOOT_STATE="$t/state" DEMESNE_BOOT_MODULES="$t/mod" DEMESNE_BOOT_SELECTED="$t/selected" \
       DEMESNE_BOOT_KCONF="$t/kconf" DEMESNE_BOOT_CMDLINE="$t/running"
echo "initrd=\\x.img systemd.firstboot=no quiet splash console=hvc0 console=tty0" > "$t/running"
selected() { printf '\006\000\000\000' > "$t/selected"; printf '%s' "$1" | iconv -t UTF-16LE >> "$t/selected"; }

out=$("$tool" build "$t/scratch" 2>&1)
check "build writes only into the folder given" '[ -s "$t/scratch/EFI/Linux/demesne-desktop-9.9.efi" ] && [ "$(cat "$t/esp/EFI/Linux/demesne-desktop-9.9.efi")" = old ]'
check "build says the splash is in it" 'echo "$out" | grep -q "boot splash is in it"'
check "the command line is written down with serial consoles ignored" \
      '[ "$(cat "$t/kconf/cmdline")" = "systemd.firstboot=no quiet splash console=hvc0 console=tty0 plymouth.ignore-serial-consoles" ]'
"$tool" build "$t/scratch" >/dev/null 2>&1
check "a second build does not add the word twice" '[ "$(grep -o ignore-serial "$t/kconf/cmdline" | wc -l)" = 1 ]'
echo "root=/dev/x quiet" > "$t/kconf/cmdline"; "$tool" build "$t/scratch" >/dev/null 2>&1
check "a command line with no splash is left alone" '[ "$(cat "$t/kconf/cmdline")" = "root=/dev/x quiet" ]'
rm -f "$t/kconf/cmdline"

out=$("$tool" try 2>&1)
check "try adds a second entry" '[ -s "$t/esp/EFI/Linux/demesne-try.efi" ]'
check "try leaves the working image alone" '[ "$(cat "$t/esp/EFI/Linux/demesne-desktop-9.9.efi")" = old ]'
check "try boots the new one once only" 'grep -qx "set-oneshot demesne-try.efi" "$t/bootctl.log"'

selected demesne-desktop-9.9.efi
out=$("$tool" keep 2>&1); rc=$?
check "keep refuses when the trial image was not the one started" '[ $rc -ne 0 ] && [ "$(cat "$t/esp/EFI/Linux/demesne-desktop-9.9.efi")" = old ]'

selected demesne-try.efi
out=$("$tool" keep 2>&1); rc=$?
check "keep after a good trial start replaces the image" '[ $rc -eq 0 ] && [ "$(cat "$t/esp/EFI/Linux/demesne-desktop-9.9.efi")" = "new for 9.9" ] && [ ! -e "$t/esp/EFI/Linux/demesne-try.efi" ]'

"$tool" try >/dev/null 2>&1; "$tool" drop >/dev/null 2>&1
check "drop removes the trial entry" '[ ! -e "$t/esp/EFI/Linux/demesne-try.efi" ] && [ ! -e "$t/state/boot-try" ]'

out=$(FAIL_BUILD=1 "$tool" try 2>&1); rc=$?
check "a build that makes nothing changes nothing" '[ $rc -ne 0 ] && [ ! -e "$t/esp/EFI/Linux/demesne-try.efi" ]'

unset DEMESNE_BOOT_AS_ROOT
if [ "$(id -u)" != 0 ]; then
    out=$("$tool" try 2>&1); rc=$?
    check "try needs sudo" '[ $rc -ne 0 ] && echo "$out" | grep -q sudo'
fi

# The kernel-install plugin: only stops an install into an unmounted /efi.
check "plugin ignores removals" '"$plugin" remove 9.9'
check "plugin ignores other layouts" 'KERNEL_INSTALL_LAYOUT=bls KERNEL_INSTALL_BOOT_ROOT=/efi "$plugin" add 9.9'
check "plugin ignores other places" 'KERNEL_INSTALL_LAYOUT=uki KERNEL_INSTALL_BOOT_ROOT=/tmp/x "$plugin" add 9.9'
if ! mountpoint -q /efi; then
    check "plugin stops an install into an unmounted /efi" '! KERNEL_INSTALL_LAYOUT=uki KERNEL_INSTALL_BOOT_ROOT=/efi "$plugin" add 9.9 2>/dev/null'
fi

[ $fails -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
