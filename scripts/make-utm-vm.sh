#!/usr/bin/env bash
# Make a UTM virtual machine for the Demesne desktop image, with GPU
# acceleration (virtio-gpu-gl: guest OpenGL is drawn by the Mac's GPU through
# UTM's virglrenderer + ANGLE/Metal). Homebrew's QEMU has no GPU support, so the
# plain QEMU window renders everything on the CPU and is slow.
#
#   brew install --cask utm
#   scripts/make-utm-vm.sh [image.raw]     # creates mkosi.output/Demesne.utm
#   scripts/run-desktop-mac.sh             # opens it in UTM (see that script)
#
# The VM gets its own copy of the image (qcow2, inside the bundle), so the built
# image is never modified and rebuilding doesn't disturb a running VM.
# Re-run to start again from first boot (the old bundle is replaced).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/mkosi.output"
IMAGE="${1:-$OUT/demesne-desktop}"
NAME="${UTM_NAME:-Demesne}"          # bundle and shared-folder name (no spaces)
TITLE="${UTM_TITLE:-$NAME}"          # name shown in UTM
BUNDLE="$OUT/$NAME.utm"
CPUS="${CPUS:-4}"
# SERIAL_PORT=4555 adds a serial console on that local TCP port (for automated tests).
MEM_MIB="${MEM_MIB:-4096}"
QEMU_IMG=/Applications/UTM.app/Contents/Frameworks/qemu-img.framework/Versions/A/qemu-img
command -v qemu-img >/dev/null && QEMU_IMG="$(command -v qemu-img)"

[[ -f "$IMAGE" ]] || { echo "No image at $IMAGE" >&2; exit 1; }
[[ -d /Applications/UTM.app ]] || { echo "Install UTM first: brew install --cask utm" >&2; exit 1; }

if command -v utmctl >/dev/null && utmctl status "$TITLE" 2>/dev/null | grep -qx started; then
    echo "$NAME is running in UTM; stop it first (utmctl stop $NAME)." >&2
    exit 1
fi

# Keep the shared folder's contents if the VM is being recreated.
if [[ -d "$BUNDLE/Shared" ]]; then mv "$BUNDLE/Shared" "$OUT/.$NAME-Shared.keep"; fi
rm -rf "$BUNDLE"
mkdir -p "$BUNDLE/Data"
if [[ -d "$OUT/.$NAME-Shared.keep" ]]; then mv "$OUT/.$NAME-Shared.keep" "$BUNDLE/Shared"; else mkdir -p "$BUNDLE/Shared"; fi
ln -sfn "$BUNDLE/Shared" "$HOME/${NAME}Shared"
echo "Copying image into $BUNDLE (sparse qcow2)..."
if [[ "$IMAGE" == *.qcow2 ]]; then
    cp -c "$IMAGE" "$BUNDLE/Data/demesne.qcow2" 2>/dev/null || cp "$IMAGE" "$BUNDLE/Data/demesne.qcow2"   # APFS clone: no extra space
else
    "$QEMU_IMG" convert -p -O qcow2 -f raw "$IMAGE" "$BUNDLE/Data/demesne.qcow2"
fi
"$QEMU_IMG" resize -q "$BUNDLE/Data/demesne.qcow2" 32G

uuid() { uuidgen | tr '[:lower:]' '[:upper:]'; }
mac="$(printf '52:54:00:%02X:%02X:%02X' $((RANDOM % 256)) $((RANDOM % 256)) $((RANDOM % 256)))"

cat > "$BUNDLE/config.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Backend</key><string>QEMU</string>
	<key>ConfigurationVersion</key><integer>4</integer>
	<key>Information</key>
	<dict>
		<key>Name</key><string>$TITLE</string>
		<key>UUID</key><string>$(uuid)</string>
		<key>Icon</key><string>linux</string>
		<key>IconCustom</key><false/>
		<key>Notes</key><string>Demesne desktop (built from $(basename "$IMAGE")). Created by scripts/make-utm-vm.sh.</string>
	</dict>
	<key>System</key>
	<dict>
		<key>Architecture</key><string>aarch64</string>
		<key>Target</key><string>virt</string>
		<key>CPU</key><string>default</string>
		<key>CPUFlagsAdd</key><array/>
		<key>CPUFlagsRemove</key><array/>
		<key>CPUCount</key><integer>$CPUS</integer>
		<key>ForceMulticore</key><false/>
		<key>MemorySize</key><integer>$MEM_MIB</integer>
		<key>JITCacheSize</key><integer>0</integer>
	</dict>
	<key>QEMU</key>
	<dict>
		<key>DebugLog</key><false/>
		<key>UEFIBoot</key><true/>
		<key>RNGDevice</key><true/>
		<key>BalloonDevice</key><false/>
		<key>TPMDevice</key><false/>
		<key>Hypervisor</key><true/>
		<key>TSO</key><false/>
		<key>RTCLocalTime</key><false/>
		<key>PS2Controller</key><false/>
		<key>AdditionalArguments</key>
		<array>
			<!-- Shared folder: mkosi.output/$NAME.utm/Shared on the Mac (also linked as
			     ~/DemesneShared) appears as ~/Shared in Demesne (demesne-shared-folder.service).
			     Kept inside the bundle because UTM's sandbox can reach it there. -->
			<string>-fsdev</string>
			<string>local,id=demesneshare,path=$BUNDLE/Shared,security_model=mapped-xattr</string>
			<string>-device</string>
			<string>virtio-9p-pci,fsdev=demesneshare,mount_tag=share</string>
		</array>
	</dict>
	<key>Input</key>
	<dict>
		<key>UsbBusSupport</key><string>3.0</string>
		<key>UsbSharing</key><false/>
		<key>MaximumUsbShare</key><integer>3</integer>
	</dict>
	<key>Sharing</key>
	<dict>
		<key>DirectoryShareMode</key><string>None</string>
		<key>DirectoryShareReadOnly</key><false/>
		<key>ClipboardSharing</key><true/>
	</dict>
	<key>Display</key>
	<array>
		<dict>
			<key>Hardware</key><string>virtio-gpu-gl-pci</string>
			<key>DynamicResolution</key><true/>
			<key>NativeResolution</key><false/>
			<key>UpscalingFilter</key><string>Linear</string>
			<key>DownscalingFilter</key><string>Linear</string>
		</dict>
	</array>
	<key>Drive</key>
	<array>
		<dict>
			<key>Identifier</key><string>$(uuid)</string>
			<key>ImageName</key><string>demesne.qcow2</string>
			<key>ImageType</key><string>Disk</string>
			<key>Interface</key><string>VirtIO</string>
			<key>InterfaceVersion</key><integer>1</integer>
			<key>ReadOnly</key><false/>
		</dict>
	</array>
	<key>Network</key>
	<array>
		<dict>
			<key>Mode</key><string>Shared</string>
			<key>Hardware</key><string>virtio-net-pci</string>
			<key>MacAddress</key><string>$mac</string>
			<key>IsolateFromHost</key><false/>
			<key>PortForward</key><array/>
		</dict>
	</array>
	<key>Serial</key>
$(if [[ -n "${SERIAL_PORT:-}" ]]; then cat <<SERIAL
	<array>
		<!-- Test VMs only: serial console on 127.0.0.1:$SERIAL_PORT (SERIAL_PORT=...). -->
		<dict>
			<key>Mode</key><string>TcpServer</string>
			<key>Target</key><string>Auto</string>
			<key>TcpPort</key><integer>$SERIAL_PORT</integer>
			<key>WaitForConnection</key><false/>
			<key>RemoteConnectionAllowed</key><false/>
		</dict>
	</array>
SERIAL
else echo "	<array/>"; fi)
	<key>Sound</key><array/>
</dict>
</plist>
PLIST
plutil -lint "$BUNDLE/config.plist" >/dev/null
echo "Created $BUNDLE (shared folder: ~/${NAME}Shared <-> ~/Shared in Demesne)"
