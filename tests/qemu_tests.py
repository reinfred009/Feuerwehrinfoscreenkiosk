#!/usr/bin/env python3
"""Prueft das fertige Image in QEMU.

Aufruf: qemu_tests.py <lea-kiosk.img> <lea-kiosk.zip> <lea-update.tar>  (als root, im Container aus bau/Dockerfile)
Abnahmepruefungen muessen bestehen, sonst endet das Programm mit Fehler und es gibt
kein Release. Zusatzpruefungen werden nur im Bericht ausgewiesen.
"""
import glob
import json
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
import traceback
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lea_simulation import BASIS, Lea  # noqa: E402

IMG, ZIP, UPDATE = sys.argv[1:4]
AUS = os.path.dirname(os.path.abspath(IMG))
DIAG = os.path.join(AUS, "diagnose")
T = "/tmp/lea-qemu"
TOKEN = "TEST-" + os.urandom(16).hex()
PORT, SSH_PORT = 18080, 10022
KVM = os.access("/dev/kvm", os.R_OK | os.W_OK)
F = 1 if KVM else 8                       # Fristen ohne Hardwarebeschleunigung verlaengern
VOLL, HALB = (3840, 1080), (1920, 1080)
P1, P1_G, P2, P2_G, P3, P5 = 2048 * 512, 131072 * 512, 133120 * 512, 262144 * 512, 395264 * 512, 3274752 * 512
os.environ["MTOOLS_SKIP_CHECK"] = "1"
KENNUNGEN = "cat /etc/machine-id; ssh-keygen -lf /daten/ssh/ssh_host_ed25519_key | cut -d' ' -f2; hostname"
FREMD_ERLAUBT = ("debian.org", "univie.ac.at", "pool.ntp.org")     # Pakete und Uhrzeit
ergebnisse = []
notizen = []


def pruefe(name, ok, info="", zusatz=False):
    ergebnisse.append((name, bool(ok), info, zusatz))
    art = "OK     " if ok else ("HINWEIS" if zusatz else "FEHLER ")
    print(f"{art} {name}" + (f"  ({info})" if info else ""), flush=True)
    return ok


def sh(*b, **k):
    k.setdefault("check", True)
    return subprocess.run([str(x) for x in b], **k)


class Vnc:
    """Kleiner VNC-Client: aendert die Groesse eines virtuellen Monitors. 0x0 = abgesteckt."""

    def __init__(self, pfad):
        ende = time.time() + 20
        while True:
            try:
                self.s = socket.socket(socket.AF_UNIX)
                self.s.connect(pfad)
                break
            except OSError:
                self.s.close()
                if time.time() > ende:
                    raise
                time.sleep(0.1)
        self.s.settimeout(20)
        self._lies(12)
        self.s.sendall(b"RFB 003.008\n")
        arten = self._lies(self._lies(1)[0])
        if 1 not in arten:
            raise RuntimeError("VNC verlangt eine Anmeldung")
        self.s.sendall(b"\x01")
        self._lies(4)
        self.s.sendall(b"\x01")
        kopf = self._lies(24)
        self._lies(struct.unpack(">I", kopf[20:24])[0])
        self.s.sendall(struct.pack(">BxHii", 2, 2, 0, -308))   # Raw, ExtendedDesktopSize

    def _lies(self, n):
        b = b""
        while len(b) < n:
            t = self.s.recv(n - len(b))
            if not t:
                raise RuntimeError("VNC-Verbindung beendet")
            b += t
        return b

    def groesse(self, b, h):
        self.s.sendall(struct.pack(">BxHHBx", 251, b, h, 1) + struct.pack(">IHHHHI", 1, 0, 0, b, h, 0))


class Maschine:
    nummer = 0

    def __init__(self, platte, uefi=False, ram=2048, monitor1=True, monitor2=True, stick=None):
        Maschine.nummer += 1
        self.d = f"{T}/vm{Maschine.nummer}"
        os.makedirs(self.d)
        self.serie = f"{self.d}/konsole.log"
        cmd = ["qemu-system-x86_64", "-machine", "q35", "-accel", "kvm" if KVM else "tcg", "-cpu", "max",
               "-smp", "4", "-m", str(ram), "-nodefaults", "-no-user-config", "-display", "none",
               "-drive", f"file={platte},if=none,id=ssd,format=raw", "-device", "ide-hd,drive=ssd,bus=ide.0,bootindex=0",
               "-device", "virtio-vga,id=gpu0,max_outputs=2,xres=1920,yres=1080",
               "-vnc", f"unix:{self.d}/vnc0,display=gpu0,head=0", "-vnc", f"unix:{self.d}/vnc1,display=gpu0,head=1",
               "-netdev", f"user,id=n0,hostfwd=tcp:127.0.0.1:{SSH_PORT}-:22", "-device", "e1000e,netdev=n0",
               "-object", f"filter-dump,id=mitschnitt,netdev=n0,file={self.d}/netz.pcap",
               "-device", "qemu-xhci,id=xhci", "-device", "usb-kbd", "-device", "usb-tablet",
               "-serial", f"file:{self.serie}", "-qmp", f"unix:{self.d}/qmp,server=on,wait=off", "-rtc", "base=utc"]
        if stick:       # liegt bereit und wird erst mit stick_anstecken() sichtbar
            cmd += ["-drive", f"file={stick},if=none,id=stick,format=raw"]
        if uefi:
            code = next(p for p in ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_CODE.fd") if os.path.exists(p))
            shutil.copy(code.replace("CODE", "VARS"), f"{self.d}/vars.fd")
            cmd += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}",
                    "-drive", f"if=pflash,format=raw,file={self.d}/vars.fd"]
        self.fehlerausgabe = open(f"{self.d}/qemu.log", "w", encoding="utf-8")
        self.start = time.time()
        self.p = subprocess.Popen(cmd, stdout=self.fehlerausgabe, stderr=self.fehlerausgabe)
        self.vnc = []
        try:
            self.vnc = [Vnc(f"{self.d}/vnc{i}") for i in range(2)]
            if monitor1:
                self.vnc[0].groesse(1920, 1080)
            else:
                self.vnc[0].groesse(1024, 768)      # erst eine andere Groesse, damit QEMU die 0 weitergibt
                self.vnc[0].groesse(0, 0)
            if monitor2:
                self.vnc[1].groesse(1920, 1080)
        except Exception:
            with open(f"{self.d}/qemu.log", encoding="utf-8") as f:
                print("QEMU:", f.read())
            raise

    def qmp(self, befehl, **arg):
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(30)
        s.connect(f"{self.d}/qmp")
        f = s.makefile("rw")
        f.readline()
        for b in ({"execute": "qmp_capabilities"}, {"execute": befehl, "arguments": arg}):
            f.write(json.dumps(b) + "\n")
            f.flush()
            while True:
                a = json.loads(f.readline())
                if "return" in a or "error" in a:
                    break
        s.close()
        return a

    def stick_anstecken(self):
        a = self.qmp("device_add", driver="usb-storage", drive="stick", id="usbstick", bus="xhci.0")
        return "return" in a

    def ssh_antwortet(self):
        """Kommt auf dem SSH-Anschluss eine Begruessung?"""
        try:
            with socket.create_connection(("127.0.0.1", SSH_PORT), timeout=5) as s:
                return s.recv(4) == b"SSH-"
        except OSError:
            return False

    def dns_namen(self):
        """Namen aller DNS-Anfragen aus dem Netzwerkmitschnitt."""
        with open(f"{self.d}/netz.pcap", "rb") as f:
            d = f.read()
        namen, i = set(), 24
        while i + 16 <= len(d):
            n = struct.unpack("<I", d[i + 8:i + 12])[0]
            p, i = d[i + 16:i + 16 + n], i + 16 + n
            if len(p) < 55 or p[12:14] != b"\x08\x00" or p[23] != 17:
                continue
            u = 14 + (p[14] & 15) * 4
            if struct.unpack(">H", p[u + 2:u + 4])[0] != 53:
                continue
            q, teile = u + 8 + 12, []
            while q < len(p) and p[q]:
                teile.append(p[q + 1:q + 1 + p[q]].decode("ascii", "replace"))
                q += 1 + p[q]
            namen.add(".".join(teile).lower())
        return namen

    def ssh(self, befehl, frist=60):
        return subprocess.run(["ssh", "-i", f"{T}/key", "-p", str(SSH_PORT), "-o", "BatchMode=yes", "-o", "LogLevel=ERROR",
                               "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                               "-o", "ConnectTimeout=5", "root@127.0.0.1", befehl],
                              capture_output=True, text=True, timeout=frist * F).stdout.strip()

    def warte_ssh(self, frist=90):
        ende = time.time() + frist * F
        while time.time() < ende:
            try:
                if self.ssh("echo da", 10) == "da":
                    return True
            except subprocess.TimeoutExpired:
                pass
            time.sleep(1)
        return False

    def status(self, nr):
        return self.ssh(f"cat /sys/class/drm/card*-Virtual-{nr + 1}/status")

    def monitor(self, nr, an):
        """Steckt einen virtuellen Monitor an oder ab. Liefert das verwendete Verfahren."""
        soll = "connected" if an else "disconnected"
        self.vnc[nr].groesse(*((1920, 1080) if an else (0, 0)))
        for _ in range(8):
            if self.status(nr) == soll:
                return "QEMU"
            time.sleep(0.5)
        # Ersatz, falls QEMU die Aenderung nicht weitergibt: Ausgang im Gast umschalten
        for wert in (("detect", "on") if an else ("off",)):
            self.ssh(f"""for k in /sys/class/drm/card[0-9]; do
                [ -e $k-Virtual-{nr + 1}/status ] || continue
                echo {wert} >$k-Virtual-{nr + 1}/status
                echo "change $(cat /proc/sys/kernel/random/uuid) LEA=1" >$k/uevent
            done""")
            if self.status(nr) == soll:
                break
        return "Ersatzverfahren im Gast"

    def bild(self, nr, name=None):
        """Bildschirmfoto eines Monitors, liefert (Breite, Hoehe, Farbe rechts unten)."""
        datei = f"{self.d}/bild{nr}.ppm"
        a = self.qmp("screendump", filename=datei, device="gpu0", head=nr)
        if "error" in a:
            return (0, 0, str(a["error"]))
        for _ in range(50):
            if os.path.exists(datei) and os.path.getsize(datei) > 1000:
                break
            time.sleep(0.1)
        time.sleep(0.3)
        with open(datei, "rb") as f:
            d = f.read()
        kopf = d.split(b"\n", 3)
        b, h = map(int, kopf[1].split())
        px = kopf[3]
        i = ((h - 100) * b + b - 100) * 3
        if name:
            os.makedirs(DIAG, exist_ok=True)
            png_schreiben(f"{DIAG}/{name}-monitor{nr + 1}.png", b, h, px)
        return (b, h, tuple(px[i:i + 3]))

    def strom_aus(self):
        if self.p.poll() is None:
            self.p.send_signal(signal.SIGKILL)
        self.p.wait()
        for v in self.vnc:
            v.s.close()
        self.fehlerausgabe.close()

    def diagnose(self, name):
        ziel = f"{DIAG}/{name}"
        os.makedirs(ziel, exist_ok=True)
        try:
            for i in range(2):
                self.bild(i, name)
        except Exception as e:  # noqa: BLE001
            print("kein Bildschirmfoto:", e)
        try:
            if self.warte_ssh(5):
                for datei, b in (("journal.txt", "journalctl -b --no-pager -o short-monotonic"), ("lea-info.txt", "lea-info"),
                                 ("dienste.txt", "systemctl --failed --no-pager; systemctl list-jobs --no-pager; ps axf"),
                                 ("kernel.txt", "dmesg")):
                    with open(f"{ziel}/{datei}", "w", encoding="utf-8") as f:
                        f.write(self.ssh(b))
        except Exception as e:  # noqa: BLE001
            print("keine Diagnose ueber SSH:", e)
        for f in (self.serie, f"{self.d}/qemu.log"):
            if os.path.exists(f):
                shutil.copy(f, ziel)
        for wurzel, _, dateien in os.walk(ziel):
            for f in dateien:
                p = os.path.join(wurzel, f)
                with open(p, "rb") as h:
                    d = h.read()
                if TOKEN.encode() in d:
                    with open(p, "wb") as h:
                        h.write(d.replace(TOKEN.encode(), b"<TOKEN>"))


def png_schreiben(ziel, b, h, rgb):
    def teil(art, d):
        return struct.pack(">I", len(d)) + art + d + struct.pack(">I", zlib.crc32(art + d))
    zeilen = b"".join(b"\0" + rgb[i * b * 3:(i + 1) * b * 3] for i in range(h))
    with open(ziel, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 2, 0, 0, 0))
                + teil(b"IDAT", zlib.compress(zeilen, 6)) + teil(b"IEND", b""))


def fat_lesen(img, start, name):
    return sh("mcopy", "-n", "-i", f"{img}@@{start}", f"::{name}", "-", capture_output=True).stdout


def fat_schreiben(img, start, name, inhalt: bytes):
    with open(f"{T}/fatdatei", "wb") as f:
        f.write(inhalt)
    sh("mcopy", "-o", "-i", f"{img}@@{start}", f"{T}/fatdatei", f"::{name}")


def platte_neu(name, **einstellungen):
    ziel = f"{T}/{name}.img"
    sh("cp", "--sparse=always", IMG, ziel)
    conf = fat_lesen(ziel, P1, "lea.conf").decode("ascii")
    werte = {"BASIS_URL": f"http://10.0.2.2:{PORT}{BASIS}", "TOKEN": TOKEN, "SSH": "ja",
             "SSH_SCHLUESSEL": open(f"{T}/key.pub", encoding="ascii").read().strip(), **einstellungen}
    zeilen = [z for z in conf.split("\r\n") if z.split("=")[0] not in werte]
    zeilen += [f"{k}={v}" for k, v in werte.items()] + ["AUSGANG_DP=Virtual-1", "AUSGANG_DVI=Virtual-2", ""]
    fat_schreiben(ziel, P1, "lea.conf", "\r\n".join(zeilen).encode())
    env = fat_lesen(ziel, P2, "boot/grub/grubenv").decode("ascii").rstrip("#")
    env = env.replace("lea_zusatz=\n", "lea_zusatz=console=tty0 console=ttyS0,115200 loglevel=5 "
                      "systemd.journald.forward_to_console=1 systemd.journald.max_level_console=info\n")
    fat_schreiben(ziel, P2, "boot/grub/grubenv", env.ljust(1024, "#").encode())
    return ziel


def naechste_version():
    """Baut aus der Update-Datei eine Version v99.0.0, also ein echtes Update auf die naechste Version."""
    d = f"{T}/naechste"
    os.makedirs(d)
    sh("tar", "-xf", UPDATE, "-C", d)
    sh("unsquashfs", "-quiet", "-no-progress", "-d", f"{d}/wurzel", f"{d}/wurzel.squashfs", stdout=subprocess.DEVNULL)
    for f in (f"{d}/wurzel/etc/lea/version", f"{d}/VERSION"):
        with open(f, encoding="utf-8") as h:
            zeilen = h.read().splitlines()
        with open(f, "w", encoding="utf-8") as h:
            h.write("\n".join(["LEA-Kiosk v99.0.0", *zeilen[1:]]) + "\n")
    os.unlink(f"{d}/wurzel.squashfs")
    sh("mksquashfs", f"{d}/wurzel", f"{d}/wurzel.squashfs", "-comp", "lz4", "-noappend", "-quiet", "-no-progress", stdout=subprocess.DEVNULL)
    shutil.rmtree(f"{d}/wurzel")
    with open(f"{d}/PRUEFSUMMEN", "w", encoding="ascii") as h:
        for n in ("vmlinuz", "initrd.img", "wurzel.squashfs"):
            summe = sh("sha256sum", f"{d}/{n}", capture_output=True, text=True).stdout.split()[0]
            h.write(f"{summe}  {n}  {os.path.getsize(f'{d}/{n}')}\n")
    sh("tar", "-C", d, "--owner=0", "--group=0", "-cf", f"{d}/lea-update.tar", "PRUEFSUMMEN", "VERSION", "vmlinuz", "initrd.img", "wurzel.squashfs")
    stick = f"{T}/stick.img"
    with open(stick, "wb") as f:
        f.truncate((os.path.getsize(f"{d}/lea-update.tar") // (1 << 20) + 80) << 20)
    sh("mkfs.vfat", "-F", "32", "-n", "STICK", stick, stdout=subprocess.DEVNULL)
    sh("mcopy", "-i", stick, f"{d}/lea-update.tar", "::/")
    shutil.rmtree(d)
    return stick


def enthaelt(datei, start, laenge, texte):
    """Durchsucht einen Bereich der Platte roh, auch freie Bloecke."""
    laengster = max(len(t) for t in texte)
    with open(datei, "rb") as f:
        f.seek(start)
        rest = b""
        while laenge > 0:
            b = f.read(min(laenge, 1 << 24))
            if not b:
                break
            laenge -= len(b)
            d = rest + b
            if any(t in d for t in texte):
                return True
            rest = d[-laengster:]
    return False


def bootzeiten(vm, name):
    z = [x.split() for x in vm.ssh("cat /run/lea/bootzeiten").splitlines()]
    d = {x[1]: float(x[0]) for x in z if len(x) == 2}
    if "infoscreen_sichtbar" in d:
        notizen.append((name, d))
    return d


def pruefe_image():
    g = os.path.getsize(IMG)
    pruefe("Image hoechstens 3.600.000.000 Byte", g <= 3_600_000_000, f"{g} Byte")
    with zipfile.ZipFile(ZIP) as z:
        pruefe("ZIP enthaelt genau eine .img-Datei", [i.filename for i in z.infolist()] == ["lea-kiosk.img"])
    pruefe("ZIP kleiner als 2 GiB", os.path.getsize(ZIP) < 2 ** 31, f"{os.path.getsize(ZIP)} Byte")
    conf = fat_lesen(IMG, P1, "lea.conf").decode("ascii")
    pruefe("Kein Token im Image", "\r\nTOKEN=\r\n" in conf and "\r\nBASIS_URL=\r\n" in conf)


def warte_anzeige(lea, vm, frist, groesse=VOLL):
    ende = vm.start + frist * F
    while time.time() < ende and vm.p.poll() is None:
        m = lea.letzte(vm.start)
        if m and (groesse is None or m[3:5] == groesse):
            return m
        time.sleep(0.1)
    return None


def main():
    shutil.rmtree(T, ignore_errors=True)
    shutil.rmtree(DIAG, ignore_errors=True)
    os.makedirs(T)
    sh("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", f"{T}/key")
    print("Hardwarebeschleunigung (KVM):", "ja" if KVM else "nein", flush=True)
    pruefe_image()
    lea = Lea(PORT, TOKEN)
    geheim = [TOKEN.encode(), TOKEN.encode("utf-16-le")]
    vm = None
    abschnitt = "start"
    try:
        # --- Erster Start mit Legacy-BIOS und 2 GB RAM
        abschnitt = "erster-start"
        platte = platte_neu("haupt")
        vm = Maschine(platte)
        m = warte_anzeige(lea, vm, 180)
        klein = m or warte_anzeige(lea, vm, 181, None)
        if not pruefe("Startet mit Legacy-BIOS und 2 GB RAM und meldet sich mit dem Token an", klein is not None):
            raise RuntimeError("Der Infoscreen ist nicht erschienen, weitere Tests sind sinnlos")
        geraet = klein[1]
        pruefe("Browserfenster deckt beide Monitore ab (3840x1080)", m is not None, f"{klein[3]}x{klein[4]}")
        time.sleep(3)
        b0, b1 = vm.bild(0, "erster-start"), vm.bild(1, "erster-start")
        pruefe("Linker Monitor zeigt die linke Bildhaelfte", b0 == (1920, 1080, (0xC0, 0, 0)), str(b0))
        pruefe("Rechter Monitor zeigt die rechte Bildhaelfte", b1 == (1920, 1080, (0, 0, 0xC0)), str(b1))
        pruefe("Cookie-Hinweis einer eingebetteten Webseite wird automatisch bestaetigt", lea.cookies > 0, zusatz=True)
        if not pruefe("SSH mit Schluessel (lea.conf)", vm.warte_ssh()):
            raise RuntimeError("Ohne SSH sind die weiteren Pruefungen nicht moeglich")
        kennung1 = vm.ssh(KENNUNGEN).split("\n")
        # Nur Anschluesse, die von aussen erreichbar sind; DHCP und Uhrzeitabfrage sind keine Dienste
        offen = "; ".join(z for z in vm.ssh("ss -H -lntup").splitlines()
                          if not z.split()[4].startswith(("127.", "[::1]", "[::ffff:127."))
                          and not z.split()[4].endswith((":22", ":68", ":546")) and "systemd-timesyn" not in z)
        pruefe("Keine offenen Netzwerkdienste (ausser dem hier freigegebenen SSH)", offen == "", offen)
        bootzeiten(vm, "Legacy-BIOS, erster Start")
        print(vm.ssh("lea-info"))
        randr = vm.ssh("XDG_RUNTIME_DIR=/run/kiosk WAYLAND_DISPLAY=wayland-0 wlr-randr")
        hz = [z.split()[2] for z in randr.splitlines() if "current" in z]
        pruefe("Beide Ausgaenge laufen mit 1920x1080 bei 60 Hz", len(hz) == 2 and all(59.4 < float(h) < 60.6 for h in hz),
               ", ".join(hz), zusatz=True)
        pruefe("cage startet beim ersten Versuch", vm.ssh("systemctl show -P NRestarts lea-kiosk.service") == "0",
               vm.ssh("journalctl -b --no-pager -u lea-kiosk.service | grep -E 'cage beendet|ERROR..*render' | tail -n 3").replace("\n", "; "), zusatz=True)
        pruefe("Nicht gewaehlter Grafiktreiber ist gesperrt",
               vm.ssh("modprobe -c | grep -c '^blacklist amdgpu'; grep -c ^amdgpu /proc/modules").split() == ["1", "0"], zusatz=True)
        pruefe("Kein Dienst fehlgeschlagen", vm.ssh("systemctl --failed --no-legend --plain") == "",
               vm.ssh("systemctl --failed --no-legend --plain").replace("\n", "; "), zusatz=True)
        ende = time.time() + 150 * F
        while time.time() < ende and vm.ssh("ls /daten/profil/sicherung/.vollstaendig 2>/dev/null") == "":
            time.sleep(3)
        pruefe("Profil nach der Anmeldung gesichert", vm.ssh("ls /daten/profil/sicherung/.vollstaendig") != "")
        pruefe("Token nur auf der Datenpartition, Rechte 0600", vm.ssh("stat -c %a /daten/lea/token") == "600")
        pruefe("Token nicht in Protokoll und Prozessliste",
               vm.ssh(f"journalctl -b --no-pager | grep -cF {TOKEN[:12]}; ps axww | grep -F {TOKEN[:12]} | grep -vc grep").split() == ["0", "0"])

        # --- Monitore fallen aus und kommen wieder
        abschnitt = "monitorausfall"
        pids = "pgrep -o -u kiosk -f lib/chromium/chromium; pgrep -x cage"
        vorher, kennung = vm.ssh(pids), lea.letzte()[2]
        weg = vm.monitor(1, False)
        a = lea.warte(20 * F, groesse=HALB)
        time.sleep(3)
        weg2 = vm.monitor(1, True)
        b = lea.warte(30 * F, groesse=VOLL)
        pruefe("Ein Monitor faellt kurz aus: Fenster passt sich an", a is not None and b is not None, f"{weg}, {weg2}")
        for nr in (0, 1):
            vm.monitor(nr, False)
        time.sleep(15)
        for nr in (1, 0):
            vm.monitor(nr, True)
        c = lea.warte(40 * F, groesse=VOLL)
        nachher = vm.ssh(pids)
        pruefe("Beide Monitore gleichzeitig weg und wieder da (Betriebsart: nur Monitore schalten)", c is not None)
        pruefe("Browser und cage laufen dabei ohne Neustart weiter",
               nachher == vorher and c is not None and c[2] == kennung, f"{vorher.split()} / {nachher.split()}")
        time.sleep(4)
        b0, b1 = vm.bild(0), vm.bild(1)
        pruefe("Reihenfolge der Monitore stimmt danach wieder", b0[2] == (0xC0, 0, 0) and b1[2] == (0, 0, 0xC0), f"{b0} {b1}")

        # --- Browser-Absturz
        abschnitt = "browserabsturz"
        vm.ssh("pkill -KILL -u kiosk -f lib/chromium/chromium")
        time.sleep(2)
        m = lea.warte(60 * F, groesse=VOLL)
        pruefe("Browser startet nach einem Absturz von selbst neu", m is not None and m[1] == geraet)
        vm.ssh("sync")
        vm.strom_aus()
        fremd = sorted(n for n in vm.dns_namen() if not n.endswith(FREMD_ERLAUBT))
        pruefe("Keine Verbindung zu fremden Servern", not fremd, ", ".join(fremd), zusatz=True)
        with open(vm.serie, "rb") as f:
            pruefe("Token nicht auf der Konsole", TOKEN.encode() not in f.read())
        pruefe("Token restlos aus LEA-CONFIG geloescht (auch in freien Bloecken)",
               not enthaelt(platte, P1, P1_G, geheim) and not enthaelt(platte, P2, P2_G, geheim))

        # --- Zweiter Monitor erscheint verspaetet
        abschnitt = "verspaeteter-monitor"
        vm = Maschine(platte, monitor2=False)
        m = warte_anzeige(lea, vm, 120, HALB)
        pruefe("Nur ein Monitor am ersten Anschluss: Bild erscheint sofort und fuellt ihn", m is not None and m[1] == geraet)
        vm.warte_ssh()
        time.sleep(5)
        weg = vm.monitor(1, True)
        m2 = lea.warte(40 * F, groesse=VOLL)
        pruefe("Verspaeteter zweiter Monitor: Fenster waechst ohne Neustart",
               m is not None and m2 is not None and m2[2] == m[2], weg)
        # --- Monitore tauschen
        vm.ssh("/usr/lib/lea/konfig-setzen MONITOR_LINKS DVI")
        vm.strom_aus()
        abschnitt = "tauschen"
        vm = Maschine(platte)
        warte_anzeige(lea, vm, 120)
        time.sleep(8)
        b0, b1 = vm.bild(0), vm.bild(1)
        pruefe("MONITOR_LINKS=DVI tauscht die Monitore", b0[2] == (0, 0, 0xC0) and b1[2] == (0xC0, 0, 0), f"{b0} {b1}")
        vm.warte_ssh()
        vm.ssh("/usr/lib/lea/konfig-setzen MONITOR_LINKS DP")
        vm.strom_aus()

        # --- Betrieb mit nur einem Monitor, hier am zweiten Anschluss (DVI)
        abschnitt = "nur-dvi"
        vm = Maschine(platte, monitor1=False)
        m = warte_anzeige(lea, vm, 120, HALB)
        time.sleep(5)
        a, b1 = lea.letzte(time.time() - 3), vm.bild(1)
        pruefe("Nur ein Monitor am zweiten Anschluss: Fenster fuellt ihn vollstaendig",
               m is not None and a is not None and a[3:5] == HALB and b1 == (1920, 1080, (0, 0, 0xC0)), f"{m and m[3:5]} {b1}")
        vm.strom_aus()

        # --- 20 harte Stromtrennungen
        abschnitt = "stromtrennung"
        random.seed(20)
        gut = 0
        for i in range(1, 21):
            if i % 4 == 0:                # zusaetzlich mitten im Start trennen
                vm = Maschine(platte)
                time.sleep(random.uniform(2, 12) * F)
                vm.strom_aus()
            vm = Maschine(platte)
            m = warte_anzeige(lea, vm, 120)
            ok = m is not None and m[1] == geraet and len(lea.anmeldungen) == 1
            gut += ok
            print(f"        Stromtrennung {i:2d}: {'ok' if ok else 'FEHLER'}, Infoscreen nach "
                  f"{(m[0] - vm.start) if m else float('nan'):.1f} s ab Einschalten der VM", flush=True)
            if not ok:
                vm.diagnose(f"stromtrennung-{i}")
            time.sleep(random.uniform(0, 15))
            if i == 20 and vm.warte_ssh():
                bootzeiten(vm, "Legacy-BIOS, wiederholter Start")
            vm.strom_aus()
        pruefe("20 harte Stromtrennungen ohne Datenverlust", gut == 20, f"{gut} von 20")
        pruefe("Token nur ein einziges Mal verwendet", len(lea.anmeldungen) == 1 and not lea.abgelehnt,
               f"{len(lea.anmeldungen)} Anmeldung(en), abgelehnt: {lea.abgelehnt}")

        # --- UEFI und andere RAM-Groessen mit derselben Platte
        for name, uefi, ram in (("UEFI und 2 GB RAM", True, 2048), ("Legacy-BIOS und 4 GB RAM", False, 4096),
                                ("UEFI und 8 GB RAM", True, 8192)):
            abschnitt = name.replace(" ", "-").lower()
            vm = Maschine(platte, uefi=uefi, ram=ram)
            m = warte_anzeige(lea, vm, 150)
            ok = pruefe(f"Startet mit {name}", m is not None and m[1] == geraet)
            if uefi and vm.warte_ssh():
                pruefe(f"Startmodus ist wirklich UEFI ({ram // 1024} GB)", vm.ssh("[ -d /sys/firmware/efi ] && echo ja") == "ja")
                bootzeiten(vm, name)
            if not ok:
                vm.diagnose(abschnitt)
            vm.strom_aus()

        # --- Beschaedigtes Profil
        abschnitt = "profil"
        vm = Maschine(platte)
        warte_anzeige(lea, vm, 120)
        vm.warte_ssh()
        vm.ssh("cd /daten/profil/aktuell/Default && for f in LocalStorage* Cookies 'Local Storage/leveldb/'*; do "
               "[ -f \"$f\" ] && head -c 100 /dev/zero >\"$f\"; done; sync")
        vm.strom_aus()
        vm = Maschine(platte)
        m = warte_anzeige(lea, vm, 150)
        ok = pruefe("Beschaedigtes Browserprofil wird automatisch wiederhergestellt",
                    m is not None and m[1] == geraet and len(lea.anmeldungen) == 1)
        if not ok:
            vm.diagnose(abschnitt)

        vm.warte_ssh()
        # --- Update auf die naechste Version, zuerst mit Stromausfall mittendrin
        abschnitt = "update-stromausfall"
        vm.ssh("/usr/lib/lea/konfig-setzen MONITOR_LINKS DVI")          # eine Einstellung, die erhalten bleiben muss
        alt = vm.ssh("head -n 1 /etc/lea/version; cat /etc/machine-id; sha256sum </daten/lea/token")
        vm.strom_aus()
        stick = naechste_version()
        vm = Maschine(platte, stick=stick)
        warte_anzeige(lea, vm, 120)
        vm.warte_ssh()
        pruefe("USB-Stick wird angesteckt", vm.stick_anstecken())
        ende = time.time() + 180 * F
        while time.time() < ende and "2/4" not in vm.ssh("journalctl -b --no-pager | grep -F 2/4 | tail -n 1"):
            time.sleep(0.5)
        time.sleep(1)
        vm.strom_aus()
        vm = Maschine(platte, stick=stick)
        m = warte_anzeige(lea, vm, 150)
        vm.warte_ssh()
        stand = vm.ssh("head -n 1 /etc/lea/version; cat /etc/machine-id; sha256sum </daten/lea/token")
        pruefe("Stromausfall waehrend des Updates: altes System startet, Anmeldung bleibt",
               m is not None and m[1] == geraet and stand == alt and len(lea.anmeldungen) == 1, stand.split("\n")[0])
        abschnitt = "update"
        vm.stick_anstecken()
        ende = time.time() + 420 * F
        neu = ""
        while time.time() < ende and "v99.0.0" not in neu:
            time.sleep(5)
            try:
                neu = vm.ssh("head -n 1 /etc/lea/version", 10)
            except subprocess.TimeoutExpired:
                neu = ""
        m = lea.warte(150 * F)
        time.sleep(30)                      # Bestaetigung des neuen Systems abwarten
        zustand = vm.ssh("cat /etc/machine-id; sha256sum </daten/lea/token; grep -c '^MONITOR_LINKS=DVI' /daten/lea/lea.conf")
        pruefe("Update per USB-Stick ohne Tastatur auf die naechste Version", "v99.0.0" in neu, neu)
        pruefe("Token, Anmeldung und Einstellungen bleiben beim Update erhalten",
               m is not None and m[1] == geraet and len(lea.anmeldungen) == 1 and zustand.split("\n") == alt.split("\n")[1:] + ["1"])
        vm.strom_aus()
        vm = Maschine(platte)
        m = warte_anzeige(lea, vm, 150)
        vm.warte_ssh()
        pruefe("Neue Version bleibt nach dem naechsten Einschalten aktiv",
               m is not None and "v99.0.0" in vm.ssh("head -n 1 /etc/lea/version") and "lea.slot=b" in vm.ssh("cat /proc/cmdline"))
        vm.ssh("/usr/lib/lea/konfig-setzen MONITOR_LINKS DP")

        # --- Zusatzpruefungen: haengen von fremden Servern oder von QEMU ab
        try:
            abschnitt = "chromium-update"
            print(vm.ssh("/usr/lib/lea/browser-update erneuern 2>&1", 1500))
            vm.ssh("sync")
            vm.strom_aus()
            vm = Maschine(platte)
            m = warte_anzeige(lea, vm, 150)
            vm.warte_ssh()
            time.sleep(25)
            stand = vm.ssh("grep -o 'lea.slot=.' /proc/cmdline; grep ^CHROMIUM= /etc/lea/version; ls /daten/lea/update-laeuft 2>/dev/null")
            pruefe("Automatisches Chromium-Update direkt von Debian, Anmeldung bleibt erhalten",
                   "lea.slot=a" in stand and "update-laeuft" not in stand and m is not None and m[1] == geraet,
                   stand.replace("\n", " "), zusatz=True)
            if "lea.slot=a" not in stand:
                vm.diagnose(abschnitt)
            abschnitt = "erzwingen"
            vm.ssh("/usr/lib/lea/konfig-setzen MONITORE_ERZWINGEN ja")
            vm.strom_aus()
            vm = Maschine(platte, monitor2=False)
            m = warte_anzeige(lea, vm, 200)
            pruefe("MONITORE_ERZWINGEN=ja schaltet beide Ausgaenge ohne erkannten zweiten Monitor ein", m is not None, zusatz=True)
            if m is None:
                vm.diagnose(abschnitt)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            pruefe(f"Zusatzpruefung {abschnitt}", False, str(e), zusatz=True)
        vm.strom_aus()
        pruefe("Token am Ende weiterhin nur auf der Datenpartition",
               not enthaelt(platte, P1, P1_G, geheim) and enthaelt(platte, P3, 2877440 * 512, geheim[:1]))

        # --- Zweites Geraet aus demselben Image
        abschnitt = "zweites-geraet"
        zweite = platte_neu("zweites")
        abgelehnt = len(lea.abgelehnt)
        vm = Maschine(zweite)
        vm.warte_ssh()
        kennung2 = vm.ssh(KENNUNGEN).split("\n")
        pruefe("Zwei Geraete haben verschiedene Kennung, SSH-Schluessel und Rechnernamen",
               len(kennung1) == len(kennung2) == 3 and all(kennung1) and all(kennung2) and not set(kennung1) & set(kennung2),
               f"{kennung1[2]} / {kennung2[2]}")
        ende = time.time() + 90 * F
        hinweis = ""
        while time.time() < ende and not hinweis:
            time.sleep(2)
            hinweis = vm.ssh("journalctl -b --no-pager | grep -o 'Hinweis auf dem Bildschirm: belegt' | head -n 1")
        time.sleep(5)
        vm.bild(0, "infoscreen-belegt")
        pruefe("Zweites Geraet mit demselben Token zeigt einen verstaendlichen Hinweis", hinweis != "")
        vm.ssh("/usr/lib/lea/konfig-setzen SSH nein")
        vm.strom_aus()
        abgelehnt = len(lea.abgelehnt)
        vm = Maschine(zweite)
        ende = time.time() + 120 * F
        while time.time() < ende and len(lea.abgelehnt) == abgelehnt:
            time.sleep(1)
        time.sleep(10)
        pruefe("SSH ist ohne Freigabe nicht erreichbar", len(lea.abgelehnt) > abgelehnt and not vm.ssh_antwortet())
        vm.strom_aus()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        pruefe(f"Ablauf ohne Abbruch ({abschnitt})", False, str(e))
    finally:
        schlecht = [e for e in ergebnisse if not e[1] and not e[3]]
        if vm:
            if schlecht and vm.p.poll() is None:
                vm.diagnose(abschnitt)
            vm.strom_aus()
        if schlecht:
            os.makedirs(DIAG, exist_ok=True)
            for f in sorted(glob.glob(f"{T}/vm*/konsole.log"), key=os.path.getmtime)[-3:]:
                with open(f, "rb") as h:
                    d = h.read().replace(TOKEN.encode(), b"<TOKEN>")
                with open(f"{DIAG}/{os.path.basename(os.path.dirname(f))}-konsole.log", "wb") as h:
                    h.write(d)
        bericht()
        sh("chmod", "-R", "a+rwX", AUS, check=False)
    print("\n" + ("ABNAHME BESTANDEN" if not schlecht else "ABNAHME NICHT BESTANDEN: " + "; ".join(e[0] for e in schlecht)))
    sys.exit(bool(schlecht))


def bericht():
    with open(f"{AUS}/tests.md", "w", encoding="utf-8") as f:
        f.write(f"### Prüfungen in QEMU ({'mit' if KVM else 'ohne'} KVM)\n\n| Ergebnis | Prüfung | Angabe |\n|---|---|---|\n")
        for n, ok, i, zusatz in ergebnisse:
            f.write(f"| {'✅' if ok else ('⚠️ Hinweis' if zusatz else '❌')} | {n}{' *(Zusatzprüfung)*' if zusatz else ''} | {i} |\n")
        if notizen:
            f.write("\n### Startzeiten in QEMU\n\nSekunden ab Kernelstart. **Diese Werte gelten nur für den GitHub-Rechner "
                    "und nicht für den IGEL.**\n\n| Start | " + " | ".join(notizen[0][1]) + " |\n|---|" + "---|" * len(notizen[0][1]) + "\n")
            for n, d in notizen:
                f.write(f"| {n} | " + " | ".join(f"{d[k]:.1f}" if k in d else "–" for k in notizen[0][1]) + " |\n")


if __name__ == "__main__":
    main()
