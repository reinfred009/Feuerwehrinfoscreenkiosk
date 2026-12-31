#!/bin/bash
# Baut das Image im Container aus bau/Dockerfile (als root, mit --privileged).
#   KOMPRESSION=lz4|zstd   GERAET=igel-m340c   BAU=<Baunummer>
# Ergebnis im Ordner ausgabe/
set -euo pipefail
cd "$(dirname "$0")/.."
AUS=$PWD/ausgabe
KOMPRESSION=${KOMPRESSION:-lz4}
GERAET=${GERAET:-igel-m340c}
BAU=${BAU:-lokal}
SPIEGEL=${SPIEGEL:-http://deb.debian.org/debian}
SICHERHEIT=${SICHERHEIT:-http://security.debian.org/debian-security}
A=$(mktemp -d /tmp/lea-bau.XXXXXX)     # im Container, damit Rechte und Geraetedateien stimmen
W=$A/wurzel
I=$A/initramfs
schritt() { printf '\n==> %s\n' "$*"; }
fehler() { printf '::error::%s\n' "$*"; exit 1; }
export MTOOLS_SKIP_CHECK=1             # mtools bemaengelt sonst die ueblichen Groessen von mkfs.vfat
trap 'printf "::error::Abbruch in bau/bauen.sh, Zeile %s\n" "$LINENO"' ERR
mkdir -p "$AUS"
rm -f "${AUS:?}"/lea-* "${AUS:?}"/*.md "${AUS:?}"/SHA256SUMS.txt "${AUS:?}"/*.csv "${AUS:?}"/*.zip

# Mit einer Kopie arbeiten und Windows-Zeilenenden entfernen, falls beim Hochladen welche
# entstanden sind. Ausfuehrungsrechte, Verknuepfungen und leere Ordner entstehen erst hier.
mkdir "$A/projekt"
tar --exclude=./ausgabe --exclude=./.git -cf - . | tar -C "$A/projekt" -xf -
cd "$A/projekt"
find . -type f -exec sed -i 's/\r$//' {} +
[ -d "geraete/$GERAET" ] || fehler "Geraeteprofil geraete/$GERAET fehlt"
. bau/layout.env
. "geraete/$GERAET/geraet.env"
VERSION=$(head -n 1 VERSION)
[[ $VERSION =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || fehler "Datei VERSION muss eine Nummer wie v1.0.0 enthalten"

schritt "Debian 13 zusammenstellen"
pakete=$(sed -e 's/#.*//' -e '/^[[:space:]]*$/d' bau/pakete.txt | paste -sd,)
mmdebstrap --mode=root --variant=apt --architectures=amd64 --include="$pakete" \
    --aptopt='APT::Install-Recommends "false"' \
    --aptopt='Acquire::Retries "5"' \
    --dpkgopt='path-exclude=/usr/share/man/*' \
    --dpkgopt='path-exclude=/usr/share/info/*' \
    --dpkgopt='path-exclude=/usr/share/locale/*' \
    --dpkgopt='path-exclude=/usr/share/doc/*' \
    --dpkgopt='path-include=/usr/share/doc/*/copyright' \
    --dpkgopt='path-exclude=/usr/lib/chromium/locales/*' \
    --dpkgopt='path-include=/usr/lib/chromium/locales/de*' \
    --dpkgopt='path-include=/usr/lib/chromium/locales/en-US*' \
    trixie "$W" \
    "deb $SPIEGEL trixie main non-free-firmware" \
    "deb $SPIEGEL trixie-updates main non-free-firmware" \
    "deb $SICHERHEIT trixie-security main non-free-firmware"

KV=$(find "$W/usr/lib/modules" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort -V | tail -n 1)
[ -s "$W/boot/vmlinuz-$KV" ] || fehler "Kernel nicht gefunden"
for p in usr/bin/cage usr/bin/wlr-randr usr/lib/chromium/chromium usr/sbin/sshd usr/bin/loadkeys usr/sbin/mke2fs usr/sbin/e2fsck \
         usr/bin/mksquashfs usr/bin/apt-get usr/bin/flock usr/bin/chvt; do
    [ -x "$W/$p" ] || fehler "/$p fehlt im Image, der Paketaufbau hat sich geaendert"
done
SEATD=
for p in usr/sbin/seatd usr/bin/seatd; do [ -n "$SEATD" ] || [ ! -x "$W/$p" ] || SEATD=$p; done
[ -n "$SEATD" ] || fehler "seatd fehlt"

schritt "Eigene Dateien einspielen"
cp -r system/. "$W/"
sed -i "s|/usr/sbin/seatd|/$SEATD|" "$W/etc/systemd/system/lea-sitz.service"
# Beim Hochladen ueber die GitHub-Webseite gehen Ausfuehrungsrechte verloren, daher hier setzen
EIGENE=()
while IFS= read -r p; do EIGENE+=("$W/$p"); done < <(cd system && find . -type f | sed 's|^\./||')
chown 0:0 "${EIGENE[@]}"
chmod 0644 "${EIGENE[@]}"
chmod 0755 "$W"/usr/lib/lea/* "$W"/usr/sbin/lea-*
chmod 0644 "$W"/usr/lib/lea/*.sh
chown -R 0:0 "$W/usr/lib/lea" "$W/usr/share/lea"
chmod 0755 "$W/usr/lib/lea" "$W/usr/share/lea" "$W/usr/share/lea/cookies" "$W/etc/chromium" "$W/etc/chromium/policies" "$W/etc/chromium/policies/managed"
ln -s ../lib/lea/wartung "$W/usr/sbin/lea-wartung"
gcc -O2 -Wall -s -o "$W/usr/lib/lea/lea-seite" bau/lea-seite.c
python3 bau/beigaben.py "$W"
install -m 0644 konfiguration/lea.conf "$W/usr/share/lea/lea.conf"
ckbcomp -layout de -variant nodeadkeys >"$W/usr/share/lea/de.kmap"
[ -s "$W/usr/share/lea/de.kmap" ] || fehler "Tastaturbelegung fehlt"
mkdir -p "$W/etc/lea" "$W/daten" "$W/usr/share/doc/feuerwehrinfoscreenkiosk"
install -m 0644 "geraete/$GERAET/geraet.env" "$W/etc/lea/geraet.env"
install -m 0644 LICENSE "$W/usr/share/doc/feuerwehrinfoscreenkiosk/copyright"
CHROMIUM=$(chroot "$W" dpkg-query -W -f '${Version}' chromium)
CAGE=$(chroot "$W" dpkg-query -W -f '${Version}' cage)
printf 'LEA-Kiosk %s\nBAU=%s\nGERAET=%s\nKOMPRESSION=%s\nCHROMIUM=%s\nKERNEL=%s\n' \
    "$VERSION" "$BAU" "$GERAET" "$KOMPRESSION" "$CHROMIUM" "$KV" >"$W/etc/lea/version"
# Kleine Quellenliste fuer die taegliche Suche nach neuen Chromium-Versionen
echo "deb http://security.debian.org/debian-security trixie-security main" >"$W/etc/apt/lea-sicherheit.list"

schritt "System einrichten"
chroot "$W" groupadd -g 1000 kiosk
chroot "$W" useradd -u 1000 -g 1000 -M -d /run/kiosk -s /usr/sbin/nologin kiosk
for g in video render input; do
    chroot "$W" getent group "$g" >/dev/null || chroot "$W" groupadd -r "$g"
    chroot "$W" usermod -aG "$g" kiosk
done
sed -i 's/^root:[^:]*:/root:*:/' "$W/etc/shadow"
echo infoscreen >"$W/etc/hostname"      # jedes Geraet bekommt beim ersten Start einen eigenen Namen
printf '127.0.0.1 localhost\n::1 localhost\n' >"$W/etc/hosts"
: >"$W/etc/fstab"
: >"$W/etc/machine-id"
rm -f "${W:?}/var/lib/dbus/machine-id" "${W:?}/var/lib/systemd/random-seed" "${W:?}"/etc/ssh/ssh_host_* "${W:?}/etc/resolv.conf"
ln -s /run/systemd/resolve/stub-resolv.conf "$W/etc/resolv.conf"
ln -sf /usr/share/zoneinfo/Europe/Vienna "$W/etc/localtime"
echo Europe/Vienna >"$W/etc/timezone"
echo 'LANG=C.UTF-8' >"$W/etc/default/locale"
touch "$W/usr/lib/clock-epoch"         # Mindestuhrzeit bei leerer BIOS-Batterie
chroot "$W" systemctl set-default multi-user.target
DIENSTE=()
while IFS= read -r p; do DIENSTE+=("$p"); done < <(cd system/etc/systemd/system && grep -l '^\[Install\]' -- *.service)
chroot "$W" systemctl enable systemd-networkd.service systemd-resolved.service systemd-timesyncd.service "${DIENSTE[@]}"
chroot "$W" systemctl mask \
    apt-daily.timer apt-daily-upgrade.timer dpkg-db-backup.timer e2scrub_all.timer e2scrub_reap.service \
    fstrim.timer man-db.timer logrotate.timer systemd-tmpfiles-clean.timer \
    systemd-logind.service systemd-user-sessions.service systemd-update-utmp.service \
    systemd-update-utmp-runlevel.service systemd-journal-flush.service systemd-journal-catalog-update.service \
    systemd-random-seed.service systemd-machine-id-commit.service systemd-hwdb-update.service \
    systemd-firstboot.service systemd-sysusers.service systemd-networkd-wait-online.service \
    systemd-networkd-persistent-storage.service systemd-pstore.service systemd-binfmt.service \
    systemd-remount-fs.service systemd-update-done.service systemd-tpm2-setup.service systemd-tpm2-setup-early.service \
    systemd-ask-password-console.path systemd-ask-password-wall.path \
    proc-sys-fs-binfmt_misc.automount dev-hugepages.mount dev-mqueue.mount sys-kernel-debug.mount \
    sys-kernel-tracing.mount sys-fs-fuse-connections.mount sys-kernel-config.mount tmp.mount \
    ssh.service ssh.socket seatd.service dbus.service dbus.socket getty.target \
    keyboard-setup.service console-setup.service ldconfig.service
# systemd wuerde sonst von sich aus einen lokalen SSH-Zugang anlegen
mkdir -p "$W/etc/systemd/system-generators"
ln -s /dev/null "$W/etc/systemd/system-generators/systemd-ssh-generator"
[ -s "$W/etc/ld.so.cache" ] || fehler "ld.so.cache fehlt, der Dienst ldconfig ist aber abgeschaltet"

schritt "Kernelmodule verkleinern"
M=$W/usr/lib/modules/$KV
# Einmal entpacken: squashfs und initramfs komprimieren selbst, das spart Rechenzeit beim Start
find "$M" -name '*.ko.xz' -print0 | xargs -0 -r -P "$(nproc)" -n 32 xz -d
find "$M" -name '*.ko.zst' -print0 | xargs -0 -r -P "$(nproc)" -n 32 zstd -q -d --rm
# Diese Treiber samt allen Abhaengigkeiten bleiben auf jeden Fall erhalten. Beispiel: radeon
# braucht ueber drm_display_helper das Modul cec, das unter drivers/media liegt.
read -r -a START_PFLICHT <<<"$STARTMODULE_PFLICHT"
read -r -a START_OPTIONAL <<<"$STARTMODULE_OPTIONAL"
SCHUTZ=("$GRAFIK_STANDARD" "$GRAFIK_ALTERNATIVE" "${START_PFLICHT[@]}" "${START_OPTIONAL[@]}" virtio_gpu ahci sd_mod usb_storage uas usbhid hid_generic xhci_pci ehci_pci ohci_pci
        evdev igb e1000e virtio_net virtio_pci squashfs overlay ext4 vfat nls_cp437 nls_ascii
        nls_utf8 nls_iso8859-1 zram loop exfat k10temp fam15h_power acpi_cpufreq button)
abhaengigkeiten() { # Pfade unterhalb des Modulordners
    modprobe -d "$W" -S "$KV" --show-depends --ignore-install "$1" 2>/dev/null |
        awk '$1 == "insmod" { print $2 }' | sed "s|.*/modules/$KV/||"
}
depmod -b "$W" "$KV"
mkdir "$A/schutz"
for m in "${SCHUTZ[@]}"; do abhaengigkeiten "$m" || :; done | sort -u >"$A/schutz.liste"
grep -q "/$GRAFIK_STANDARD\.ko$" "$A/schutz.liste" || fehler "Grafiktreiber $GRAFIK_STANDARD nicht im Kernelpaket"
(cd "$M" && xargs -a "$A/schutz.liste" cp --parents -t "$A/schutz")
weg() { local p; for p in "$@"; do rm -rf "${M:?}/kernel/${p:?}"; done; }
weg sound arch/x86/kvm net/bluetooth net/wireless net/mac80211 net/batman-adv net/ceph net/sctp net/tipc \
    net/rds net/openvswitch net/can net/nfc net/l2tp net/sched
weg drivers/media drivers/infiniband drivers/isdn drivers/staging drivers/iio drivers/mtd drivers/nfc \
    drivers/gnss drivers/comedi drivers/edac drivers/target drivers/firewire drivers/thunderbolt drivers/accel \
    drivers/bluetooth drivers/md drivers/nvdimm drivers/parport drivers/pcmcia drivers/watchdog drivers/leds \
    drivers/net/wireless drivers/net/can drivers/net/fddi drivers/net/hamradio drivers/net/wwan \
    drivers/net/ieee802154 drivers/net/arcnet drivers/net/plip drivers/net/ppp drivers/net/slip \
    drivers/crypto drivers/usb/gadget drivers/usb/serial drivers/usb/atm drivers/usb/misc drivers/usb/typec
weg fs/btrfs fs/xfs fs/ocfs2 fs/gfs2 fs/ceph fs/nfs fs/nfsd fs/smb fs/f2fs fs/jfs fs/reiserfs fs/ubifs \
    fs/orangefs fs/afs fs/coda fs/dlm fs/bcachefs fs/ntfs3 fs/hfs fs/hfsplus fs/nilfs2 fs/jffs2 fs/minix fs/ufs fs/udf
find "$M/kernel/drivers/scsi" -mindepth 1 -maxdepth 1 -type d ! -name device_handler -exec rm -rf {} +
find "$M/kernel/drivers/gpu/drm" -mindepth 1 -maxdepth 1 -type d \
    ! -name radeon ! -name amd ! -name ttm ! -name scheduler ! -name display ! -name virtio ! -name tiny -exec rm -rf {} +
find "$M/kernel/drivers/net/ethernet" -mindepth 1 -maxdepth 1 \
    ! -name realtek ! -name intel ! -name broadcom ! -name amd ! -name atheros -exec rm -rf {} +
cp -r "$A/schutz/." "$M/"
depmod -b "$W" "$KV"
[ -s "$M/modules.dep" ] || fehler "modules.dep fehlt"

schritt "Firmware auf das Geraet beschraenken ($GERAET_NAME)"
F=$W/usr/lib/firmware
firmwareliste() { modinfo -F firmware "$(find "$M" -name "$1.ko" | head -n 1)"; }
{
    firmwareliste radeon | grep -iE "$FIRMWARE_RADEON" || :
    firmwareliste amdgpu | grep -iE "$FIRMWARE_AMDGPU" || :
    for m in $FIRMWARE_NETZ; do firmwareliste "$m"; done
} | sort -u >"$A/firmware.liste"
mkdir "$A/firmware"
while read -r f; do
    for g in "$F/$f" "$F/$f.xz" "$F/$f.zst"; do
        [ -e "$g" ] || continue
        mkdir -p "$A/firmware/$(dirname "$f")"
        case $g in
            *.xz) xz -dc "$g" >"$A/firmware/$f" ;;
            *.zst) zstd -dcq "$g" >"$A/firmware/$f" ;;
            *) cp -L "$g" "$A/firmware/$f" ;;
        esac
        break
    done
done <"$A/firmware.liste"
for t in $FIRMWARE_PFLICHT; do
    [ -n "$(find "$A/firmware/$GRAFIK_STANDARD" -iname "$t.bin")" ] || fehler "Firmware $t.bin fuer $GRAFIK_STANDARD fehlt"
done
rm -rf "${W:?}/usr/lib/firmware"
mv "$A/firmware" "$F"

schritt "Pakete, Lizenzen und Quellen auflisten"
python3 bau/paketliste.py "$W" "$AUS/lea-kiosk-pakete.csv" "$AUS/lea-kiosk-lizenztexte.zip" busybox-static grub-pc-bin grub-efi-amd64-bin

schritt "Dateisystem verkleinern"
rm -f "${W:?}"/boot/initrd* "${W:?}"/boot/System.map* "${W:?}"/boot/config*
leeren() { local p; for p in "$@"; do [ ! -d "$W/$p" ] || find "${W:?}/${p:?}" -mindepth 1 -delete; done; }
find "$W/usr/share/doc" -type f ! -name copyright -delete      # Lizenztexte bleiben im Image
leeren var/lib/apt/lists var/cache/apt var/log usr/share/man usr/share/info usr/share/locale \
    usr/share/lintian usr/share/bug
chroot "$W" fc-cache -fs >/dev/null
# Reihenfolge fuer das Vorablesen: Oberflaeche, Grafikbibliotheken, Browser
{
    chroot "$W" ldd /usr/bin/cage /usr/lib/chromium/chromium | sed -n 's/.*=> \(\/[^ ]*\) .*/\1/p'
    (cd "$W" && find usr/lib/x86_64-linux-gnu -maxdepth 2 \( -name 'libgallium*.so*' -o -name 'libLLVM*.so*' \
        -o -name '*dri_gbm.so' -o -name 'libEGL_mesa.so.0' -o -name 'libGLESv2.so.2' \) | sed 's|^|/|')
    for f in chromium icudtl.dat v8_context_snapshot.bin snapshot_blob.bin resources.pak \
             chrome_100_percent.pak locales/de.pak libEGL.so libGLESv2.so; do
        [ ! -f "$W/usr/lib/chromium/$f" ] || echo "/usr/lib/chromium/$f"
    done
} | while read -r f; do chroot "$W" readlink -f "$f"; done | awk '!da[$0]++' >"$W/usr/share/lea/vorlesen.liste"
[ "$(wc -l <"$W/usr/share/lea/vorlesen.liste")" -gt 20 ] || fehler "Vorleseliste unvollstaendig"

schritt "Startsystem (initramfs)"
mkdir -p "$I"/{bin,dev,proc,sys,run,lib/firmware,usr}
ln -s bin "$I/sbin"
ln -s ../lib "$I/usr/lib"
cp /bin/busybox "$I/bin/busybox"
BEFEHLE=$(busybox --list)
for a in sh mount umount mkdir cat dd hexdump modprobe ip usleep tr mv rm chroot switch_root sleep; do
    grep -qx "$a" <<<"$BEFEHLE" || fehler "busybox ohne $a"
    ln -s busybox "$I/bin/$a"
done
mknod -m 600 "$I/dev/console" c 5 1
mknod -m 666 "$I/dev/null" c 1 3
install -m 0755 initramfs/init "$I/init"
mkdir -p "$I/lib/modules/$KV"
modul() { # $1 Name, $2 pflicht|optional; kopiert das Modul samt Abhaengigkeiten
    if ! modprobe -d "$W" -S "$KV" --show-depends --ignore-install "$1" >"$A/modul.txt" 2>/dev/null; then
        [ "$2" = optional ] || fehler "Kernelmodul $1 fehlt"
        return 0
    fi
    abhaengigkeiten "$1" >"$A/modul.txt"        # leer, wenn der Treiber fest im Kernel steckt
    (cd "$M" && xargs -r -a "$A/modul.txt" cp --parents -t "$I/lib/modules/$KV")
}
for m in ahci sd_mod squashfs overlay ext4 vfat "${START_PFLICHT[@]}"; do modul "$m" pflicht; done
for m in "${START_OPTIONAL[@]}" nls_cp437 nls_ascii nls_utf8 nls_iso8859-1 crc32c_generic crc32c-intel e1000e \
         xhci_pci ehci_pci ohci_pci usb_storage uas; do modul "$m" optional; done
cp "$M"/modules.builtin "$M"/modules.builtin.modinfo "$M"/modules.order "$I/lib/modules/$KV/"
depmod -b "$I" "$KV"
rm -f "${I:?}/lib/modules/$KV"/*.bin
[ -s "$I/lib/modules/$KV/modules.dep" ] || fehler "modules.dep im Startsystem fehlt"
cp -r "$F/$GRAFIK_STANDARD" "$I/lib/firmware/"
[ ! -d "$F/rtl_nic" ] || cp -r "$F/rtl_nic" "$I/lib/firmware/"
mkdir -p "$A/boot"
(cd "$I" && find . -print0 | LC_ALL=C sort -z | cpio --quiet -0 -o -H newc) | lz4 -l -9 -q -c >"$A/boot/initrd.img"
mv "$W/boot/vmlinuz-$KV" "$A/boot/vmlinuz"

schritt "Suche nach Token, Passwoertern und privaten Schluesseln"
python3 bau/geheimnissuche.py --system "$W" --system "$I" --projekt . || fehler "Image oder Projekt enthaelt Geheimnisse"

schritt "Kompression vergleichen (lz4 und zstd)"
bash bau/kompression-vergleich.sh "$W" "$AUS/kompression.md" || echo "Vergleich nicht moeglich, der Bau laeuft weiter"

schritt "Wurzeldateisystem packen ($KOMPRESSION)"
case $KOMPRESSION in
    lz4) opt=(-comp lz4 -Xhc) ;;
    zstd) opt=(-comp zstd -Xcompression-level 15) ;;
    *) fehler "KOMPRESSION muss lz4 oder zstd sein" ;;
esac
mksquashfs "$W" "$A/boot/wurzel.squashfs" "${opt[@]}" -b 131072 -noappend -no-progress -quiet
g=$(stat -c %s "$A/boot/wurzel.squashfs")
[ "$g" -le $((P5_GROESSE * 512)) ] || fehler "System zu gross: $g Byte, Platz fuer $((P5_GROESSE * 512)) Byte"

schritt "Partitionen erzeugen"
truncate -s $((P1_GROESSE * 512)) "$A/p1.img"
mkfs.vfat -F 32 -s 1 -h "$P1_START" -n LEA-CONFIG "$A/p1.img" >/dev/null
sed 's/$/\r/' konfiguration/lea.conf >"$A/lea.conf"
sed 's/$/\r/' konfiguration/LIESMICH.txt >"$A/LIESMICH.txt"
mcopy -i "$A/p1.img" "$A/lea.conf" "$A/LIESMICH.txt" ::/
# Startpartition mit GRUB, Kernel und Startsystem
B=$A/start
mkdir -p "$B/boot/a" "$B/boot/b" "$B/boot/grub" "$B/EFI/BOOT"
cp "$A/boot/vmlinuz" "$A/boot/initrd.img" "$B/boot/a/"
sed "s/@KERNELPARAMETER@/$KERNELPARAMETER/" bau/grub.cfg >"$B/boot/grub/grub.cfg"
python3 - "$B/boot/grub/grubenv" <<'EOF'
import sys
t = "# GRUB Environment Block\nlea_slot=a\nlea_probe=\nlea_extra=\nlea_zusatz=\n"
open(sys.argv[1], "w").write(t.ljust(1024, "#"))
EOF
grub-script-check "$B/boot/grub/grub.cfg"
MODULE=(part_msdos fat normal linux loadenv test echo keystatus sleep reboot halt)
grub-mkimage -O x86_64-efi -p /boot/grub -o "$B/EFI/BOOT/BOOTX64.EFI" "${MODULE[@]}"
grub-mkimage -O i386-pc -p '(,msdos2)/boot/grub' -o "$A/core.img" biosdisk "${MODULE[@]}"
[ "$(stat -c %s "$A/core.img")" -le $(((P1_START - 1) * 512)) ] || fehler "GRUB-Kern zu gross"
truncate -s $((P2_GROESSE * 512)) "$A/p2.img"
mkfs.vfat -F 32 -s 1 -h "$P2_START" -n LEA-START "$A/p2.img" >/dev/null
mcopy -s -i "$A/p2.img" "$B"/* ::/
# Datenpartition: kleines Journal fuer schnelles Einbinden nach einem Stromausfall
truncate -s $((P3_GROESSE * 512)) "$A/p3.img"
mke2fs -q -F -t ext4 -L LEA-DATEN -m 1 -J size=16 -E lazy_itable_init=0,lazy_journal_init=0 "$A/p3.img"

schritt "Image zusammensetzen"
IMG=$AUS/lea-kiosk.img
truncate -s $((SEKTOREN * 512)) "$IMG"
sfdisk --quiet "$IMG" <<EOF
label: dos
label-id: $KENNUNG
unit: sectors

1 : start=$P1_START, size=$P1_GROESSE, type=c
2 : start=$P2_START, size=$P2_GROESSE, type=ef, bootable
3 : start=$P3_START, size=$P3_GROESSE, type=83
4 : start=$P4_START, size=$P4_GROESSE, type=f
5 : start=$P5_START, size=$P5_GROESSE, type=83
6 : start=$P6_START, size=$P6_GROESSE, type=83
EOF
ablegen() { dd if="$1" of="$IMG" bs=1M seek="$(($2 * 512))" oflag=seek_bytes conv=notrunc,sparse status=none; }
ablegen "$A/p1.img" "$P1_START"
ablegen "$A/p2.img" "$P2_START"
ablegen "$A/p3.img" "$P3_START"
ablegen "$A/boot/wurzel.squashfs" "$P5_START"
# GRUB fuer Legacy-BIOS: boot.img in den MBR, core.img in die Luecke davor
cp /usr/lib/grub/i386-pc/boot.img "$A/boot.img"
if [ "$(od -An -tx1 -j102 -N1 "$A/boot.img" | tr -d ' ')" = eb ]; then
    # Wie grub-bios-setup: Umgehung fuer BIOSe, die die Laufwerksnummer falsch uebergeben
    printf '\220\220' | dd of="$A/boot.img" bs=1 seek=102 conv=notrunc status=none
fi
dd if="$A/boot.img" of="$IMG" bs=440 count=1 conv=notrunc status=none
dd if="$A/core.img" of="$IMG" bs=512 seek=1 conv=notrunc status=none
sfdisk --quiet --verify "$IMG"
g=$(stat -c %s "$IMG")
[ "$g" -le "$GRENZE_BYTE" ] || fehler "Image zu gross: $g Byte"

schritt "Dateien fuer das Release"
(cd "$A/boot"
 for f in vmlinuz initrd.img wurzel.squashfs; do
     printf '%s  %s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$f" "$(stat -c %s "$f")"
 done >PRUEFSUMMEN
 cp "$W/etc/lea/version" VERSION
 tar --owner=0 --group=0 -cf "$AUS/lea-update.tar" PRUEFSUMMEN VERSION vmlinuz initrd.img wurzel.squashfs)
(cd "$AUS" && zip -q -1 lea-kiosk.zip lea-kiosk.img)
g=$(stat -c %s "$AUS/lea-kiosk.zip")
[ "$g" -lt 2147483648 ] || fehler "lea-kiosk.zip ist mit $g Byte zu gross"
[ "$(unzip -Z1 "$AUS/lea-kiosk.zip")" = lea-kiosk.img ] || fehler "ZIP enthaelt nicht genau eine Image-Datei"
(cd "$AUS" && sha256sum lea-kiosk.zip lea-kiosk.img lea-update.tar lea-kiosk-pakete.csv lea-kiosk-lizenztexte.zip >SHA256SUMS.txt)
cat >"$AUS/bau.md" <<EOF
| Bestandteil | Wert |
|---|---|
| Version | $VERSION (Bau $BAU) |
| Gerät | $GERAET_NAME |
| Chromium | $CHROMIUM |
| Kernel | $KV |
| cage | $CAGE |
| Image | $(stat -c %s "$IMG") Byte (Grenze $GRENZE_BYTE) |
| ZIP | $g Byte |
| System ($KOMPRESSION) | $(stat -c %s "$A/boot/wurzel.squashfs") Byte |
| Startsystem | $(stat -c %s "$A/boot/initrd.img") Byte |
| Suche nach Geheimnissen | keine Token, Passwörter oder privaten Schlüssel |
EOF
chmod -R a+rX "$AUS"
cat "$AUS/bau.md"
