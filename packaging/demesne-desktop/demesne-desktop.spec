# Demesne desktop integration: first-boot account creation (Demesne's hello).
Name:           demesne-desktop
Version:        0.1
Release:        9
Summary:        Demesne desktop defaults and first-boot setup
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Source0:        demesne-greeter-select
Source1:        greetd-initial-setup.toml
Source2:        cosmic-greeter-demesne.conf
Source3:        demesne-initial-setup.sysusers
Source4:        demesne-initial-setup.tmpfiles
Source5:        demesne-shared-folder
Source6:        demesne-shared-folder-check
Source7:        demesne-shared-folder.service
Source8:        80-demesne-desktop.preset
Source9:        recovery-shell.conf
Source10:       demesne-first-boot
Source11:       50-demesne-first-boot.rules
Source12:       no-sleep-in-vm.conf
Source13:       kernel-install-demesne.conf
Source14:       dracut-demesne.conf
Source15:       05-demesne-esp.install
Source16:       demesne-boot-image
Source17:       efi.mount
Source18:       efi.automount

BuildRequires:  systemd-rpm-macros
Requires:       cosmic-greeter
Requires:       cosmic-initial-setup
Requires:       greetd
Requires:       accountsservice
Requires:       dbus-daemon
Requires:       bindfs
Requires:       polkit
# An installed system builds its own boot image (kernel-install, uki layout).
Requires:       dracut
Requires:       systemd-ukify
Requires:       binutils
Requires:       plymouth
# Demesne's hello makes the first account; COSMIC Initial Setup is the fallback.
Recommends:     demesne-apps >= 0.3-6
%{?sysusers_requires_compat}
%{?systemd_requires}

%description
First boot on the Demesne desktop says hello in the composer's look and makes
your account (no default passwords), then the sign-in screen takes over. If
Demesne's hello is missing or fails, COSMIC Initial Setup makes the account.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_libexecdir}/demesne-greeter-select
install -Dm0644 %{SOURCE1} %{buildroot}%{_datadir}/demesne/greetd-initial-setup.toml
install -Dm0755 %{SOURCE10} %{buildroot}%{_libexecdir}/demesne-first-boot
install -Dm0644 %{SOURCE11} %{buildroot}%{_datadir}/polkit-1/rules.d/50-demesne-first-boot.rules
# Demesne's tour replaces COSMIC's own in-session setup pages for new accounts.
install -d %{buildroot}%{_sysconfdir}/skel/.config
touch %{buildroot}%{_sysconfdir}/skel/.config/cosmic-initial-setup-done
install -Dm0644 %{SOURCE2} %{buildroot}%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
for u in emergency rescue; do
    install -Dm0644 %{SOURCE9} %{buildroot}%{_unitdir}/$u.service.d/50-demesne-recovery.conf
done
for u in suspend hibernate hybrid-sleep suspend-then-hibernate; do
    install -Dm0644 %{SOURCE12} %{buildroot}%{_unitdir}/systemd-$u.service.d/50-demesne-vm.conf
done
install -Dm0644 %{SOURCE3} %{buildroot}%{_sysusersdir}/demesne-initial-setup.conf
install -Dm0644 %{SOURCE4} %{buildroot}%{_tmpfilesdir}/demesne-initial-setup.conf
install -Dm0755 %{SOURCE5} %{buildroot}%{_libexecdir}/demesne-shared-folder
install -Dm0755 %{SOURCE6} %{buildroot}%{_libexecdir}/demesne-shared-folder-check
install -Dm0644 %{SOURCE7} %{buildroot}%{_unitdir}/demesne-shared-folder.service
install -Dm0644 %{SOURCE8} %{buildroot}%{_presetdir}/80-demesne-desktop.preset
install -Dm0644 %{SOURCE13} %{buildroot}%{_prefix}/lib/kernel/install.conf.d/50-demesne.conf
install -Dm0644 %{SOURCE14} %{buildroot}%{_prefix}/lib/dracut/dracut.conf.d/50-demesne.conf
install -Dm0755 %{SOURCE15} %{buildroot}%{_prefix}/lib/kernel/install.d/05-demesne-esp.install
install -Dm0755 %{SOURCE16} %{buildroot}%{_sbindir}/demesne-boot-image
install -Dm0644 %{SOURCE17} %{buildroot}%{_unitdir}/efi.mount
install -Dm0644 %{SOURCE18} %{buildroot}%{_unitdir}/efi.automount
# Pulled in directly (not a preset) so machines that update get it too.
install -d %{buildroot}%{_unitdir}/local-fs.target.wants
ln -s ../efi.automount %{buildroot}%{_unitdir}/local-fs.target.wants/efi.automount

%pre
%sysusers_create_compat %{SOURCE3}

%post
%systemd_post demesne-shared-folder.service
# Have /efi there without a restart (it is only mounted when used).
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload || :
    systemctl start efi.automount || :
fi

%preun
%systemd_preun demesne-shared-folder.service

%files
%{_libexecdir}/demesne-greeter-select
%dir %{_datadir}/demesne
%{_datadir}/demesne/greetd-initial-setup.toml
%{_libexecdir}/demesne-first-boot
%{_datadir}/polkit-1/rules.d/50-demesne-first-boot.rules
%dir %{_sysconfdir}/skel/.config
%{_sysconfdir}/skel/.config/cosmic-initial-setup-done
%dir %{_unitdir}/cosmic-greeter.service.d
%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
%dir %{_unitdir}/emergency.service.d
%{_unitdir}/emergency.service.d/50-demesne-recovery.conf
%dir %{_unitdir}/rescue.service.d
%{_unitdir}/rescue.service.d/50-demesne-recovery.conf
%dir %{_unitdir}/systemd-suspend.service.d
%{_unitdir}/systemd-suspend.service.d/50-demesne-vm.conf
%dir %{_unitdir}/systemd-hibernate.service.d
%{_unitdir}/systemd-hibernate.service.d/50-demesne-vm.conf
%dir %{_unitdir}/systemd-hybrid-sleep.service.d
%{_unitdir}/systemd-hybrid-sleep.service.d/50-demesne-vm.conf
%dir %{_unitdir}/systemd-suspend-then-hibernate.service.d
%{_unitdir}/systemd-suspend-then-hibernate.service.d/50-demesne-vm.conf
%{_sysusersdir}/demesne-initial-setup.conf
%{_tmpfilesdir}/demesne-initial-setup.conf
%{_libexecdir}/demesne-shared-folder
%{_libexecdir}/demesne-shared-folder-check
%{_unitdir}/demesne-shared-folder.service
%{_presetdir}/80-demesne-desktop.preset
%dir %{_prefix}/lib/kernel/install.conf.d
%{_prefix}/lib/kernel/install.conf.d/50-demesne.conf
%{_prefix}/lib/dracut/dracut.conf.d/50-demesne.conf
%{_prefix}/lib/kernel/install.d/05-demesne-esp.install
%{_sbindir}/demesne-boot-image
%{_unitdir}/efi.mount
%{_unitdir}/efi.automount
%{_unitdir}/local-fs.target.wants/efi.automount

%changelog
* Thu Dec 03 2026 Demesne Developers - 0.1-9
- Boot splash in a VM: Plymouth draws nothing when the kernel command line
  names a serial console, so new boot images are built with
  plymouth.ignore-serial-consoles (written to /etc/kernel/cmdline).

* Thu Dec 03 2026 Demesne Developers - 0.1-8
- demesne-boot-image no longer says the boot splash is missing when it is
  there (the check stopped reading the listing too early).

* Thu Dec 03 2026 Demesne Developers - 0.1-7
- An installed system builds its own boot image: kernel-install makes a
  unified kernel image with dracut and ukify, boot splash in the initrd, and
  puts it in the EFI system partition. Before this a kernel update was never
  booted and the splash only reached machines made from a new disk image.
- The EFI system partition is mounted at /efi on demand; it was not mounted
  at all, so there was nowhere to put a boot image.
- demesne-boot-image: rebuild the boot image and try it for one start before
  keeping it (build, try, keep, drop, status).

* Wed Dec 02 2026 Demesne Developers - 0.1-6
- In a virtual machine, sleep does nothing: a VM that suspends when idle often
  cannot wake (black screen under UTM until restarted). Real hardware sleeps
  as before.

* Tue Dec 01 2026 Demesne Developers - 0.1-5
- First boot runs Demesne's hello (demesne-hello, from demesne-apps): the
  composer asks your name, a password and checks the language, keyboard, time
  zone and network, then makes the account. COSMIC Initial Setup takes over if
  it is missing or fails. A polkit rule lets the setup user restart the
  greeter, so the sign-in screen comes up as soon as the account exists.
- New accounts skip COSMIC's in-session setup pages; Demesne's tour runs
  instead.

* Sun Nov 29 2026 Demesne Developers - 0.1-4
- Emergency and rescue mode open a shell even though root is locked, so a
  machine that fails to boot (e.g. a full disk) can still be repaired.

* Sun Nov 29 2026 Demesne Developers - 0.1-3
- Show the Mac's UTM shared folder as ~/Shared (9p + bindfs owner mapping)

* Sun Nov 29 2026 Demesne Developers - 0.1-2
- Start greetd directly (choose its config in ExecStartPre) so SELinux runs it
  as xdm_t; through a wrapper it stayed unconfined and user logins failed

* Sat Nov 28 2026 Demesne Developers - 0.1-1
- First boot runs COSMIC Initial Setup instead of shipping a test account
