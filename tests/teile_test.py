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
sys.path.insert(0, os.path.join(PROJEKT, "bau"))
import beigaben  # noqa: E402

SHELLS = [["dash"]] + ([["busybox", "ash"]] if shutil.which("busybox") else [])


def konfig(inhalt: bytes, shell):
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(inhalt)
    try:
        r = subprocess.run(
            shell + ["-c", f'. {LIB}/konfig.sh; konfig_laden "$1"; konfig_pruefen; '
                     'for n in BASIS_URL TOKEN MONITOR_LINKS MONITORE_ERZWINGEN IP_ADRESSE IP_DNS SSH SSH_SCHLUESSEL '
                     'WARTUNG GRAFIKTREIBER ANZAHL; do eval "printf \'%s=%s\\n\' $n \\"\\$K_$n\\""; done; '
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
        self.pruefe(v, BASIS_URL="", TOKEN="", MONITOR_LINKS="DP", MONITORE_ERZWINGEN="nein", SSH="nein", WARTUNG="ja", FEHLER="")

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
