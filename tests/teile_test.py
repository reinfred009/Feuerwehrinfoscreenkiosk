#!/usr/bin/env python3
"""Schnelle Tests einzelner Bausteine ohne Image und ohne Browser (Aufruf im Projektordner)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(PROJEKT, "system/usr/lib/lea")
GERAET = os.path.join(PROJEKT, "geraete/igel-m340c/geraet.env")
os.environ.update(LEA_LIB=LIB, LEA_GERAET=GERAET, PYTHONDONTWRITEBYTECODE="1")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(PROJEKT, "bau"))
import beigaben  # noqa: E402

SHELLS = [["dash"]] + ([["busybox", "ash"]] if shutil.which("busybox") else [])


def konfig(inhalt: bytes, shell):
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(inhalt)
    try:
        r = subprocess.run(
            shell + ["-c", f'. {GERAET}; . {LIB}/konfig.sh; konfig_laden "$1"; konfig_pruefen; '
                     'for n in BASIS_URL TOKEN MONITOR_LINKS MONITORE_ERZWINGEN IP_ADRESSE IP_DNS SSH SSH_SCHLUESSEL '
                     'WARTUNG GRAFIKTREIBER AUTO_UPDATE USB_UPDATE COOKIES_AKZEPTIEREN COOKIE_KNOPF ANZAHL; do eval "printf \'%s=%s\\n\' $n \\"\\$K_$n\\""; done; '
                     'printf "FEHLER=%s\\n" "$KONFIG_FEHLER"', "x", f.name],
            capture_output=True, text=True, check=True)
    finally:
        os.unlink(f.name)
    return dict(z.split("=", 1) for z in r.stdout.splitlines())


class Konfiguration(unittest.TestCase):
    def pruefe(self, inhalt, **soll):
        for shell in SHELLS:
            ist = konfig(inhalt if isinstance(inhalt, bytes) else inhalt.encode(), shell)
            for k, v in soll.items():
                self.assertEqual(ist[k], v, f"{k} mit {shell}")

    def test_vorlage(self):
        with open(os.path.join(PROJEKT, "konfiguration/lea.conf"), "rb") as f:
            v = f.read()
        self.assertNotRegex(v.decode("ascii"), r"(?m)^TOKEN=.+")
        self.pruefe(v, BASIS_URL="", TOKEN="", MONITOR_LINKS="DP", MONITORE_ERZWINGEN="nein", SSH="nein", WARTUNG="ja",
                    AUTO_UPDATE="ja", USB_UPDATE="ja", GRAFIKTREIBER="radeon", FEHLER="")

    def test_cookies(self):
        self.pruefe("TOKEN=x\n", COOKIES_AKZEPTIEREN="ja", COOKIE_KNOPF="")
        self.pruefe("COOKIES_AKZEPTIEREN=nein\r\nCOOKIE_KNOPF=Bestätigen, weiter\r\n", COOKIES_AKZEPTIEREN="nein", COOKIE_KNOPF="Bestätigen, weiter")
        self.pruefe('COOKIE_KNOPF=a"];alert(1)//\n', COOKIE_KNOPF="")

    def test_grafiktreiber(self):
        self.pruefe("GRAFIKTREIBER=amdgpu\n", GRAFIKTREIBER="amdgpu")
        self.pruefe("GRAFIKTREIBER=nvidia; reboot\n", GRAFIKTREIBER="radeon")

    def test_windows_zeilenenden(self):
        self.pruefe("BASIS_URL=https://lea.example/i/abc\r\nTOKEN=abc-123\r\nMONITOR_LINKS=DVI\r\nMONITORE_ERZWINGEN=Ja\r\n",
                    BASIS_URL="https://lea.example/i/abc", TOKEN="abc-123", MONITOR_LINKS="DVI", MONITORE_ERZWINGEN="ja")

    def test_bom_und_utf16(self):
        t = "TOKEN=abc-123\r\nBASIS_URL=https://lea.example/i\r\n"
        self.pruefe(b"\xef\xbb\xbf" + t.encode(), TOKEN="abc-123", BASIS_URL="https://lea.example/i")
        self.pruefe(b"\xff\xfe" + t.encode("utf-16-le"), TOKEN="abc-123", BASIS_URL="https://lea.example/i")

    def test_ganzer_link(self):
        self.pruefe("BASIS_URL = https://lea.example/i/abc/login#token=xyz.789_A \n",
                    BASIS_URL="https://lea.example/i/abc", TOKEN="xyz.789_A")
        self.pruefe("BASIS_URL=https://lea.example/i/login/\n", BASIS_URL="https://lea.example/i")

    def test_anfuehrungszeichen_und_kommentar(self):
        self.pruefe("TOKEN=\"abc\"\nMONITOR_LINKS=dvi   # rechts liegt DP\n", TOKEN="abc", MONITOR_LINKS="DVI")

    def test_schadhafte_werte(self):
        self.pruefe("BASIS_URL=https://x/$(reboot)\nTOKEN=a'b\nMONITOR_LINKS=HDMI\n",
                    BASIS_URL="", TOKEN="", MONITOR_LINKS="DP")
        self.pruefe("BASIS_URL=ftp://x\n", BASIS_URL="")
        ist = konfig(b"TOKEN=geheim'wert\n", ["dash"])
        self.assertNotIn("geheim", ist["FEHLER"])

    def test_ip(self):
        self.pruefe("IP_ADRESSE=192.168.1.50\nIP_DNS=192.168.1.1, 9.9.9.9\n",
                    IP_ADRESSE="192.168.1.50/24", IP_DNS="192.168.1.1, 9.9.9.9")
        self.pruefe("IP_ADRESSE=10.0.0.5/16\n", IP_ADRESSE="10.0.0.5/16")

    def test_letzte_zeile_ohne_umbruch(self):
        self.pruefe("BASIS_URL=https://a.example\nTOKEN=ende", TOKEN="ende")

    def test_ssh(self):
        self.pruefe("SSH=ja\nSSH_SCHLUESSEL=ssh-ed25519 AAAAC3Nz abc@pc\n", SSH="ja", SSH_SCHLUESSEL="ssh-ed25519 AAAAC3Nz abc@pc")


def sh(befehl, **env):
    return subprocess.run(["dash", "-c", befehl], capture_output=True, text=True, env={**os.environ, **env})


class Meldungen(unittest.TestCase):
    CODES = "kabel ip internet name adresse server uhr belegt ungueltig".split()

    def test_texte_und_json(self):
        import json
        for c in self.CODES:
            r = sh(f'. {LIB}/meldungen.sh; meldung {c}; printf "%s\\n--\\n%s" "$M_TITEL" "$M_SCHRITTE"')
            titel, schritte = r.stdout.split("\n--\n")
            self.assertTrue(titel and schritte, c)
            self.assertNotRegex(r.stdout, r'["\\\\<>]', f"{c}: Zeichen, die JSON stoeren")
        self.assertEqual(sh(f'. {LIB}/meldungen.sh; meldung unbekannt; printf "%s" "$M_TITEL"').stdout, "")
        # Funktion aus dem Waechter erzeugt gueltiges JSON
        with open(LIB + "/waechter", encoding="utf-8") as f:
            w = f.read()
        funktion = w[w.index("meldung_json() {"):w.index("warteseite() {")]
        for c in self.CODES:
            d = json.loads(sh(f". {LIB}/meldungen.sh\n{funktion}\nmeldung_json {c}").stdout)
            self.assertGreaterEqual(len(d["schritte"]), 2)
        self.assertEqual(sh(f". {LIB}/meldungen.sh\n{funktion}\nmeldung_json ok").stdout, "null")

    def diagnose(self, url, kabel=True, **attrappen):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/net/eth0")
            with open(d + "/net/eth0/carrier", "w") as f:
                f.write("1\n" if kabel else "0\n")
            teile = {"ip": "echo 2: eth0 inet 192.168.1.5/24", "getent": "exit 0", "curl": "printf 200"} | attrappen
            code = "".join(f"{n}() {{ ({b}) ; }}\n" for n, b in teile.items())
            return sh(f". {LIB}/meldungen.sh\n{code}netzdiagnose '{url}'", NETZ=d + "/net").stdout.strip()

    def test_netzdiagnose(self):
        u = "https://lea.example/i/abc"
        self.assertEqual(self.diagnose(u), "ok")
        self.assertEqual(self.diagnose(u, kabel=False), "kabel")
        self.assertEqual(self.diagnose(u, ip=":"), "ip")
        self.assertEqual(self.diagnose(u, getent="exit 2"), "internet")
        self.assertEqual(self.diagnose(u, getent='[ "$2" != lea.example ]'), "name")
        self.assertEqual(self.diagnose(u, curl="printf 404"), "adresse")
        self.assertEqual(self.diagnose(u, curl="printf 503"), "server")
        self.assertEqual(self.diagnose(u, curl="printf 000; exit 7"), "server")
        self.assertEqual(self.diagnose(u, curl="printf 000; exit 60"), "uhr")


class Unkenntlich(unittest.TestCase):
    def test_bericht(self):
        with open(PROJEKT + "/system/usr/sbin/lea-info", encoding="utf-8") as f:
            q = f.read()
        funktion = q[q.index("unkenntlich() {"):q.index('if [ "${1:-}" = --bericht ]')]
        with tempfile.TemporaryDirectory() as d:
            with open(d + "/token", "w") as f:
                f.write("a1b2.c3d4+geheim\n")
            ein = ("Token a1b2.c3d4+geheim und https://lea.example/i/meine-feuerwehr/login#" "token=a1b2.c3d4+geheim\n"
                   "Pfad /i/meine-feuerwehr auf lea.example, MAC 00:e0:c5:12:34:56, Adresse 192.168.17.23 und 2001:db8:1:2::5\n"
                   "Zeit 13:45:10, PCI 0000:00:01.0, Chromium 156.0.8078.79 bleibt\n")
            r = subprocess.run(["bash", "-c", f"LEA_ZUSTAND={d}; BASIS_URL=https://lea.example/i/meine-feuerwehr\n{funktion}\nunkenntlich"],
                               input=ein, capture_output=True, text=True, check=True).stdout
        for geheim in ("geheim", "meine-feuerwehr", "lea.example", "12:34:56", "17.23", "db8"):
            self.assertNotIn(geheim, r)
        for bleibt in ("13:45:10", "0000:00:01.0", "156.0.8078.79", "192.168.x.x"):
            self.assertIn(bleibt, r)


class SystemUpdate(unittest.TestCase):
    """lea-update mit nachgestellten Partitionen, auch mit Abbruch mitten im Schreiben."""

    def setUp(self):
        import hashlib
        self.d = d = tempfile.mkdtemp()
        for o in ("run", "daten/lea", "boot/boot/a", "boot/boot/b", "boot/boot/grub", "arch"):
            os.makedirs(f"{d}/{o}")
        shutil.copytree(LIB, d + "/lib")
        for f in os.listdir(d + "/lib"):
            os.chmod(f"{d}/lib/{f}", 0o755)
        with open(d + "/lib/gemeinsam.sh", "a", encoding="utf-8") as f:
            f.write(f"\nLEA_BOOT={d}/boot\nboot_ein() {{ :; }}\nboot_aus() {{ :; }}\npartition() {{ echo {d}/p$1; }}\n")
        for n, i in (("cmdline", "quiet lea.slot=a\n"), ("boot/boot/a/vmlinuz", "alt"), ("boot/boot/a/initrd.img", "alt"),
                     ("boot/boot/grub/grubenv", "# GRUB Environment Block\nlea_slot=a\nlea_probe=\nlea_extra=\nlea_zusatz=\n".ljust(1024, "#")),
                     ("daten/lea/token", "geheim"), ("arch/vmlinuz", "neuer Kern"), ("arch/initrd.img", "neues Startsystem"),
                     ("arch/VERSION", "LEA-Kiosk v1.0.1\nGERAET=igel-m340c\n")):
            with open(f"{d}/{n}", "w") as f:
                f.write(i)
        for p, g in (("p5", 12), ("p6", 12)):
            with open(f"{d}/{p}", "wb") as f:
                f.truncate(g << 20)
        with open(d + "/arch/wurzel.squashfs", "wb") as f:
            f.write(os.urandom(9 << 20))
        with open(d + "/arch/PRUEFSUMMEN", "w") as f:
            for n in ("vmlinuz", "initrd.img", "wurzel.squashfs"):
                with open(f"{d}/arch/{n}", "rb") as q:
                    b = q.read()
                f.write(f"{hashlib.sha256(b).hexdigest()}  {n}  {len(b)}\n")
        subprocess.run(["tar", "-C", d + "/arch", "-cf", d + "/neu.tar", "PRUEFSUMMEN", "VERSION", "vmlinuz", "initrd.img", "wurzel.squashfs"], check=True)

    def tearDown(self):
        shutil.rmtree(self.d)

    def lauf(self, datei, **env):
        with open(PROJEKT + "/system/usr/sbin/lea-update", encoding="utf-8") as f:
            q = f.read().replace('[ "$(id -u)" = 0 ]', "true")
        with open(self.d + "/lea-update", "w", encoding="utf-8") as f:
            f.write(q)
        return subprocess.run(["bash", self.d + "/lea-update", datei], capture_output=True, text=True, env={
            **os.environ, "LEA_LIB": self.d + "/lib", "LEA_RUN": self.d + "/run", "LEA_DATEN": self.d + "/daten",
            "LEA_CMDLINE": self.d + "/cmdline", **env})

    def env(self):
        with open(self.d + "/boot/boot/grub/grubenv") as f:
            t = f.read()
        self.assertEqual(len(t), 1024)
        return dict(z.split("=", 1) for z in t.splitlines() if "=" in z)

    def test_erfolg(self):
        r = self.lauf(self.d + "/neu.tar")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("LEA-Kiosk v1.0.1", r.stdout)
        self.assertEqual((self.env()["lea_slot"], self.env()["lea_probe"]), ("a", "b"))
        with open(self.d + "/p6", "rb") as a, open(self.d + "/arch/wurzel.squashfs", "rb") as b:
            self.assertEqual(a.read(9 << 20), b.read())
        with open(self.d + "/daten/lea/token") as f:
            self.assertEqual(f.read(), "geheim")

    def test_beschaedigte_datei(self):
        for name, aendern in (("gekuerzt", lambda b: b[:len(b) // 2]), ("veraendert", lambda b: b[:-(4 << 20)] + bytes([b[-(4 << 20)] ^ 1]) + b[-(4 << 20) + 1:])):
            with open(self.d + "/neu.tar", "rb") as f, open(f"{self.d}/{name}.tar", "wb") as g:
                g.write(aendern(f.read()))
            r = self.lauf(f"{self.d}/{name}.tar")
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn("Das bisherige System bleibt unver", r.stdout)
            self.assertEqual((self.env()["lea_slot"], self.env()["lea_probe"]), ("a", ""))

    def test_stromausfall_beim_schreiben(self):
        # dd durch einen Befehl ersetzen, der nach der Haelfte die ganze Gruppe toetet
        os.makedirs(self.d + "/stub")
        with open(self.d + "/stub/dd", "w") as f:
            f.write('#!/bin/sh\nfor a; do case $a in of=*/p6) head -c 4000000 | /usr/bin/dd of="${a#of=}" conv=notrunc; kill -9 0 ;; esac; done\nexec /usr/bin/dd "$@"\n')
        os.chmod(self.d + "/stub/dd", 0o755)
        with open(self.d + "/lib/gemeinsam.sh", "a") as f:
            f.write(f"PATH={self.d}/stub:$PATH\n")
        with open(self.d + "/boot/boot/grub/grubenv", "r+") as f:    # vorher wartete schon ein anderes Update
            t = f.read().replace("lea_probe=\n", "lea_probe=b\n")[:1024]
            f.seek(0)
            f.write(t)
        subprocess.run(["setsid", "-w", "bash", "-c", "true"], check=True)
        with open(PROJEKT + "/system/usr/sbin/lea-update", encoding="utf-8") as f, open(self.d + "/u", "w", encoding="utf-8") as g:
            g.write(f.read().replace('[ "$(id -u)" = 0 ]', "true"))
        subprocess.run(["setsid", "-w", "bash", self.d + "/u", self.d + "/neu.tar"], capture_output=True, env={
            **os.environ, "LEA_LIB": self.d + "/lib", "LEA_RUN": self.d + "/run", "LEA_DATEN": self.d + "/daten", "LEA_CMDLINE": self.d + "/cmdline"})
        self.assertEqual((self.env()["lea_slot"], self.env()["lea_probe"]), ("a", ""), "altes System muss starten")
        self.assertFalse(os.path.exists(self.d + "/daten/lea/update-laeuft"))
        shutil.rmtree(self.d + "/stub")
        r = self.lauf(self.d + "/neu.tar")
        self.assertEqual(r.returncode, 0, "zweiter Versuch gelingt: " + r.stdout + r.stderr)


class KioskStart(unittest.TestCase):
    """cage darf erst starten, wenn der Benutzer kiosk auch die 3D-Geraetedatei oeffnen darf."""

    def lauf(self, freigabe_nach, geduld=500):
        import socket
        import threading
        import time
        with tempfile.TemporaryDirectory() as d:
            for o in ("run/kiosk", "drm/karte/drm/renderD128", "treiber/radeon", "dri", "udev", "bin", "daten"):
                os.makedirs(f"{d}/{o}")
            os.makedirs(f"{d}/drm/card0")
            os.symlink(f"{d}/drm/karte", f"{d}/drm/card0/device")
            os.symlink(f"{d}/treiber/radeon", f"{d}/drm/karte/driver")
            for n, i in (("drm/card0/dev", "226:0\n"), ("dri/card0", ""), ("dri/renderD128", ""), ("udev/c226:0", ""), ("run/bootzeiten", ""),
                         ("run/einstellungen.sh", ""),
                         ("bin/cage", f"#!/bin/sh\n[ -w {d}/dri/renderD128 ] && r=ja || r=nein\necho \"$r $LEA_SOFTWARE $WLR_DRM_DEVICES $WLR_RENDERER\" >>{d}/run/cage\n")):
                with open(f"{d}/{n}", "w") as f:
                    f.write(i)
            shutil.copytree(LIB, d + "/lib")
            shutil.copy(GERAET, d + "/geraet.env")
            subprocess.run(["chmod", "-R", "a+rwX", d], check=True)
            os.chmod(f"{d}/bin/cage", 0o755)
            os.chmod(f"{d}/dri/renderD128", 0o600)      # so legt der Kernel die Datei an
            sitz = socket.socket(socket.AF_UNIX)
            sitz.bind(f"{d}/sitz")
            t = threading.Timer(freigabe_nach, os.chmod, (f"{d}/dri/renderD128", 0o666))
            t.start()
            beginn = time.time()
            r = subprocess.run(["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", "sh", d + "/lib/kiosk-start"], capture_output=True, text=True,
                               timeout=60, env={"CAGE": d + "/bin/cage", "LEA_LIB": d + "/lib", "LEA_RUN": d + "/run", "LEA_DATEN": d + "/daten",
                                                "LEA_GERAET": d + "/geraet.env", "DRM": d + "/drm", "DRI": d + "/dri", "UDEV": d + "/udev", "SITZ": d + "/sitz",
                                                "GEDULD": str(geduld)})
            dauer = time.time() - beginn
            t.cancel()
            sitz.close()
            self.assertTrue(os.path.exists(d + "/run/cage"), r.stdout + r.stderr)
            with open(d + "/run/cage") as f:
                return f.read().split(), dauer, d

    @unittest.skipUnless(os.geteuid() == 0, "braucht root")
    def test_wartet_auf_rechte(self):
        (darf, software, karte), dauer, d = self.lauf(1.5)
        self.assertEqual((darf, software, karte), ("ja", "nein", d + "/dri/card0"))
        self.assertGreaterEqual(dauer, 1.4)

    @unittest.skipUnless(os.geteuid() == 0, "braucht root")
    def test_ohne_rechte_mit_software(self):
        (darf, software, _, renderer), dauer, _ = self.lauf(30, geduld=25)
        self.assertEqual((darf, software, renderer), ("nein", "ja", "pixman"))
        self.assertLess(dauer, 10)


class Projektregeln(unittest.TestCase):
    """Bedingungen fuer das Hochladen ueber die GitHub-Webseite und fuer die Weitergabe."""

    def dateien(self):
        for ordner, unter, namen in os.walk(PROJEKT):
            unter[:] = [u for u in unter if u not in (".git", "ausgabe", "__pycache__")]
            yield ordner, unter, namen

    def test_hochladbar(self):
        alle = []
        for ordner, unter, namen in self.dateien():
            self.assertTrue(unter or namen, f"leerer Ordner {ordner}")
            alle += [os.path.join(ordner, n) for n in namen]
        self.assertLessEqual(len(alle), 100)
        for p in alle:
            self.assertFalse(os.path.islink(p), p)
            self.assertLess(os.path.getsize(p), 25 << 20)

    def test_version_und_aenderungen(self):
        with open(PROJEKT + "/VERSION") as f:
            v = f.readline().strip()
        self.assertRegex(v, r"^v\d+\.\d+\.\d+$")
        with open(PROJEKT + "/CHANGELOG.md", encoding="utf-8") as f:
            self.assertIn(f"## {v} ", f.read(), "CHANGELOG.md braucht einen Abschnitt zur Version")

    def test_keine_geheimnisse(self):
        r = subprocess.run([sys.executable, PROJEKT + "/bau/geheimnissuche.py", "--projekt", PROJEKT], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


class TokenLoeschen(unittest.TestCase):
    def loesche(self, inhalt: bytes, token: str) -> bytes:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lea.conf")
            with open(p, "wb") as f:
                f.write(inhalt)
            subprocess.run(["dash", "-c", '. "$LEA_LIB/gemeinsam.sh"; text_ausloeschen "$1" "$2"', "x", p, token],
                           env={**os.environ, "LEA_LIB": LIB, "LEA_RUN": d}, check=True)
            with open(p, "rb") as f:
                return f.read()

    def test_gleiche_laenge(self):
        t = "tok.EN-123+/="
        for i in (f"A=1\r\nTOKEN={t}\r\nB=2\r\n", f"TOKEN={t}", f"BASIS_URL=https://x/login#token={t}\nTOKEN={t}\n"):
            neu = self.loesche(i.encode(), t)
            self.assertEqual(len(neu), len(i))
            self.assertNotIn(t.encode(), neu)
            self.assertIn(b"TOKEN=", neu)

    def test_rest_bleibt(self):
        neu = self.loesche(b"# Kommentar \xc3\xa4\r\nTOKEN=abc123\r\nMONITOR_LINKS=DVI\r\n", "abc123")
        self.assertEqual(neu, b"# Kommentar \xc3\xa4\r\nTOKEN=      \r\nMONITOR_LINKS=DVI\r\n")

    def test_utf16(self):
        i = b"\xff\xfe" + "TOKEN=abc123\r\nMONITOR_LINKS=DVI\r\n".encode("utf-16-le")
        neu = self.loesche(i, "abc123")
        self.assertEqual(len(neu), len(i))
        self.assertNotIn(b"abc123", neu.replace(b"\0", b""))
        self.assertIn(b"MONITOR_LINKS=DVI", neu)


FALSCHES_RANDR = r"""#!/usr/bin/env python3
# Stellt cage nach: Zustand in einer JSON-Datei, Ausgabeformat wie wlr-randr
import json, os, sys
d = os.environ["LEA_TEST"]
z = json.load(open(d + "/randr.json"))
a = sys.argv[1:]
if not a:
    for n, o in z.items():
        print(f'{n} "ViewSonic Corporation VA3209"')
        print("  Make: ViewSonic\n  Enabled: " + ("yes" if o["an"] else "no") + "\n  Modes:")
        for m in o["modi"]:
            w, hz = m.split("@")
            zusatz = [x for x, t in (("preferred", m == o["modi"][0]), ("current", m == o["modus"])) if t]
            print(f"    {w} px, {hz} Hz" + (f" ({', '.join(zusatz)})" if zusatz else ""))
        if o["an"]:
            print(f"  Position: {o['pos']}\n  Transform: normal\n  Scale: 1.000000")
    sys.exit()
open(d + "/befehle", "a").write(" ".join(a) + "\n")
o = None
i = 0
while i < len(a):
    if a[i] == "--output": o = z[a[i + 1]]; i += 2
    elif a[i] == "--on": o["an"] = True; i += 1
    elif a[i] == "--pos": o["pos"] = a[i + 1]; i += 2
    elif a[i] == "--mode":
        m = a[i + 1].removesuffix("Hz")
        if m not in o["modi"]: sys.exit("unknown mode")
        o["modus"] = m; i += 2
    elif a[i] == "--custom-mode": o["modus"] = "1920x1080@60.000000"; o["modi"].append(o["modus"]); i += 2
    else: sys.exit("unbekannt " + a[i])
json.dump(z, open(d + "/randr.json", "w"))
"""
M60, M75 = "1920x1080@60.000000", "1920x1080@74.973000"


class Monitore(unittest.TestCase):
    """Laesst lea-monitore gegen nachgestellte Ausgaenge laufen."""

    def setUp(self):
        import socket
        self.d = tempfile.mkdtemp()
        for o in ("run/kiosk", "daten/lea", "daten/edid", "drm", "xdg"):
            os.makedirs(f"{self.d}/{o}")
        self.schreibe("run/kiosk/grafik", "/dev/dri/card1 radeon nein\n")
        self.schreibe("randr.py", FALSCHES_RANDR)
        os.chmod(f"{self.d}/randr.py", 0o755)
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.bind(f"{self.d}/xdg/wayland-0")

    def tearDown(self):
        self.sock.close()
        shutil.rmtree(self.d)

    def schreibe(self, name, inhalt, art="w"):
        with open(f"{self.d}/{name}", art) as f:
            f.write(inhalt)

    def lies(self, name):
        with open(f"{self.d}/{name}") as f:
            return f.read()

    def ausgang(self, name, status, edid=True):
        os.makedirs(f"{self.d}/drm/card1-{name}", exist_ok=True)
        self.schreibe(f"drm/card1-{name}/status", status + "\n")
        self.schreibe(f"drm/card1-{name}/edid", beigaben.ersatz_edid() if edid else b"", "wb")

    def randr(self, **z):
        import json
        self.schreibe("randr.json", json.dumps({k.replace("_", "-"): v for k, v in z.items()}))

    def lauf(self, links="DP", mal=3):
        import json
        self.schreibe("run/einstellungen.sh", f"MONITOR_LINKS='{links}'\nMONITORE_ERZWINGEN='nein'\nAUSGANG_DP=''\nAUSGANG_DVI=''\n")
        os.makedirs(f"{self.d}/drm/card1", exist_ok=True)
        for _ in range(mal):
            r = subprocess.run(["bash", LIB + "/monitore"], capture_output=True, text=True, timeout=20, env={
                **os.environ, "LEA_LIB": LIB, "LEA_RUN": self.d + "/run", "LEA_DATEN": self.d + "/daten", "DRM": self.d + "/drm",
                "RANDR": self.d + "/randr.py", "XDG_RUNTIME_DIR": self.d + "/xdg", "EINMAL": "ja", "LEA_TEST": self.d})
            self.assertEqual(r.returncode, 0, r.stderr)
        return {k: (v["an"], v["pos"], v["modus"]) for k, v in json.loads(self.lies("randr.json")).items()}

    def beide(self, **k):
        self.ausgang("DP-1", "connected")
        self.ausgang("DVI-I-1", "connected")
        self.randr(DVI_I_1=dict(an=True, pos="0,0", modi=[M60, M75], modus=k.get("dvi", M60)),
                   DP_1=dict(an=True, pos="1920,0", modi=[M60, M75], modus=k.get("dp", M60)))

    def test_reihenfolge(self):
        self.beide()
        self.assertEqual(self.lauf("DP"), {"DP-1": (True, "0,0", M60), "DVI-I-1": (True, "1920,0", M60)})
        self.assertEqual(self.lies("befehle").count("\n"), 1, "stehende Anordnung darf nicht erneut gesetzt werden")
        self.assertEqual(self.lies("daten/lea/ausgaenge"), "DP=DP-1\nDVI=DVI-I-1\n")
        self.assertTrue(os.path.getsize(f"{self.d}/daten/edid/DP-1.bin") == 128)
        self.assertEqual(self.lauf("DVI"), {"DVI-I-1": (True, "0,0", M60), "DP-1": (True, "1920,0", M60)})

    def test_60_hertz(self):
        self.beide(dvi=M75, dp=M75)
        self.assertEqual({v[2] for v in self.lauf().values()}, {M60})

    def test_ein_monitor_fehlt(self):
        self.ausgang("DP-1", "disconnected", edid=False)
        self.ausgang("DVI-I-1", "connected")
        self.randr(DVI_I_1=dict(an=True, pos="1920,0", modi=[M60], modus=M60))
        self.assertEqual(self.lauf(), {"DVI-I-1": (True, "0,0", M60)})
        self.assertEqual(self.lies("drm/card1-DP-1/status").strip(), "detect", "fehlender Ausgang wird neu abgefragt")
        # Monitor kommt spaeter dazu und wird von cage zuerst rechts angehaengt
        self.beide()
        self.assertEqual(self.lauf()["DP-1"][1], "0,0")

    def test_nur_ein_monitor(self):
        for name in ("DP-1", "DVI-I-1"):
            with self.subTest(name):
                self.ausgang("DP-1", "disconnected", edid=False)
                self.ausgang("DVI-I-1", "disconnected", edid=False)
                self.ausgang(name, "connected")
                self.randr(**{name.replace("-", "_"): dict(an=True, pos="0,0", modi=[M60], modus=M60)})
                self.assertEqual(self.lauf(mal=2), {name: (True, "0,0", M60)})
                self.assertFalse(os.path.exists(self.d + "/befehle"), "bei einem Monitor ist nichts umzustellen")

    def test_kein_monitor(self):
        self.ausgang("DP-1", "disconnected", edid=False)
        self.ausgang("DVI-I-1", "disconnected", edid=False)
        self.randr()
        self.assertEqual(self.lauf(), {})

    def test_andere_anschlussnamen(self):
        self.ausgang("DP-2", "connected")
        self.ausgang("HDMI-A-1", "connected")
        self.randr(HDMI_A_1=dict(an=True, pos="0,0", modi=[M60], modus=M60), DP_2=dict(an=True, pos="1920,0", modi=[M60], modus=M60))
        self.assertEqual(self.lauf()["DP-2"][1], "0,0")

    def test_cage_kennt_ausgang_noch_nicht(self):
        self.beide()
        self.randr(DP_1=dict(an=True, pos="0,0", modi=[M60], modus=M60))
        self.lauf(mal=1)
        self.assertRegex(self.lies("drm/card1/uevent"), r"^change [0-9a-f-]{36} LEA=1\n$")


class Beigaben(unittest.TestCase):
    def test_edid(self):
        e = beigaben.ersatz_edid()
        self.assertEqual(len(e), 128)
        self.assertEqual(sum(e) % 256, 0)
        d = e[54:72]
        takt = (d[0] | d[1] << 8) * 10000
        ha, hb = d[2] | (d[4] >> 4) << 8, d[3] | (d[4] & 15) << 8
        va, vb = d[5] | (d[7] >> 4) << 8, d[6] | (d[7] & 15) << 8
        self.assertEqual((ha, va), (1920, 1080))
        self.assertAlmostEqual(takt / ((ha + hb) * (va + vb)), 60.0, places=3)

    def test_zeiger(self):
        z = beigaben.leerer_zeiger()
        self.assertEqual(z[:4], b"Xcur")
        self.assertEqual(len(z), 28 + 36 + 4)
        self.assertEqual(z[-4:], b"\0\0\0\0")


class Syntax(unittest.TestCase):
    def test_shell(self):
        for ordner, _, dateien in os.walk(PROJEKT):
            if ".git" in ordner.split(os.sep) or "ausgabe" in ordner.split(os.sep):
                continue
            for n in dateien:
                p = os.path.join(ordner, n)
                with open(p, "rb") as f:
                    k = f.readline()
                if k.startswith(b"#!") and k.strip().endswith((b"sh", b"bash")):
                    s = "bash" if k.strip().endswith(b"bash") else "dash"
                    self.assertEqual(subprocess.run([s, "-n", p]).returncode, 0, p)

    def test_erweiterung(self):
        import json
        d = PROJEKT + "/system/usr/share/lea/cookies/"
        with open(d + "manifest.json", encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(m["manifest_version"], 3)
        self.assertNotIn("permissions", m, "die Erweiterung braucht keine Rechte")
        for j in m["content_scripts"][0]["js"]:
            self.assertTrue(os.path.getsize(d + j))

    def test_startsystem(self):
        for s in SHELLS:
            self.assertEqual(subprocess.run(s + ["-n", PROJEKT + "/initramfs/init"]).returncode, 0)

    def test_layout(self):
        r = subprocess.run(["bash", "-c", f". {PROJEKT}/bau/layout.env; echo $GRENZE_BYTE $SEKTOREN "
                            "$P1_START $P1_GROESSE $P2_START $P2_GROESSE $P3_START $P3_GROESSE "
                            "$P4_START $P4_GROESSE $P5_START $P5_GROESSE $P6_START $P6_GROESSE"],
                           capture_output=True, text=True, check=True)
        grenze, ges, *p = map(int, r.stdout.split())
        self.assertLessEqual(ges * 512, grenze)
        teile = list(zip(p[::2], p[1::2]))
        for (a, n), (b, _) in zip(teile[:3], teile[1:4]):
            self.assertEqual(a + n, b)
        self.assertEqual(sum(teile[3]), ges)
        self.assertGreater(teile[4][0], teile[3][0])
        self.assertGreater(teile[5][0], sum(teile[4]))
        self.assertLessEqual(sum(teile[5]), ges)
        self.assertTrue(all(a % 2048 == 0 for a, _ in teile))


if __name__ == "__main__":
    unittest.main(verbosity=1)
