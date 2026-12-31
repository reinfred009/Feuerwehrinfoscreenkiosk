#!/usr/bin/env python3
"""Test der Anmelde- und Profillogik mit einem echten Chrome/Chromium, ohne QEMU.

Voraussetzungen: root, Xvfb, Benutzer "kiosk", Chrome oder Chromium.
Aufruf:  BROWSER=/pfad/zu/chrome python3 tests/browser_test.py [Anzahl Stromausfaelle]

Die Datenpartition ist ein echtes ext4 in einer Datei. Der Stromausfall wird mit
EXT4_IOC_SHUTDOWN (ohne Journal-Schreiben) nachgestellt: alles, was noch nicht auf
der Partition steht, ist verloren, genau wie beim Trennen der Steckdose.
"""
import fcntl
import glob
import json
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import time
import urllib.request

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJEKT, "tests"))
from lea_simulation import BASIS, Lea  # noqa: E402

BROWSER = os.environ.get("BROWSER", "/usr/lib/chromium/chromium")
RUNDEN = int(sys.argv[1]) if len(sys.argv) > 1 else 20
PORT, DEBUG = 18080, 9222
TOKEN = "tEsT-" + os.urandom(12).hex()
D, R = "/daten", "/run/lea"
BILD = "/tmp/lea-test-daten.img"
FAT = "/tmp/lea-test-fat"
EXT4_IOC_SHUTDOWN = 0x8004587D
WAECHTER = {"NEUVERSUCH": "6", "DIAGNOSE_AB": "3"}
prozesse = []
fehler = []


def sh(*b, **k):
    return subprocess.run(b, check=k.pop("check", True), **k)


def pruefe(name, ok, info=""):
    print(("OK      " if ok else "FEHLER  ") + name + (f"  ({info})" if info else ""), flush=True)
    if not ok:
        fehler.append(name)
    return ok


def einrichten():
    """Kopiert die Skripte an ihren Platz und ersetzt nur das Einbinden der FAT32-Partition."""
    shutil.rmtree("/usr/lib/lea", ignore_errors=True)
    shutil.copytree(f"{PROJEKT}/system/usr/lib/lea", "/usr/lib/lea")
    for f in glob.glob("/usr/lib/lea/*"):
        os.chmod(f, 0o755)
    os.makedirs("/usr/share/lea", exist_ok=True)
    os.makedirs("/etc/lea", exist_ok=True)
    shutil.copy(f"{PROJEKT}/geraete/igel-m340c/geraet.env", "/etc/lea/")
    chromium_version("100.0.0.0")
    shutil.copy(f"{PROJEKT}/system/usr/share/lea/warten.html", "/usr/share/lea/")
    shutil.copytree(f"{PROJEKT}/system/usr/share/lea/cookies", "/usr/share/lea/cookies", dirs_exist_ok=True)
    sh("gcc", "-O2", "-o", "/usr/lib/lea/lea-seite", f"{PROJEKT}/bau/lea-seite.c")
    with open("/usr/lib/lea/gemeinsam.sh", "a", encoding="utf-8") as f:
        f.write(f"\nLEA_FAT={FAT}\nfat_ein() {{ :; }}\nfat_aus() {{ sync; }}\n")
        if not shutil.which("ip"):
            f.write("ip() { echo '2: eth0 inet 192.168.1.5/24'; }\n")
    with open("/usr/lib/lea/bootenv", "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\nexit 0\n")
    os.makedirs(D, exist_ok=True)
    os.makedirs(FAT, exist_ok=True)
    sh("truncate", "-s", "700M", BILD)
    sh("mke2fs", "-q", "-F", "-t", "ext4", "-J", "size=16", BILD)


def chromium_version(v):
    with open("/etc/lea/version", "w", encoding="utf-8") as f:
        f.write(f"LEA-Kiosk v0.0.0\nCHROMIUM={v}-1~deb13u1\n")


def einbinden():
    sh("mount", "-o", "loop,noatime,errors=remount-ro", BILD, D)


def start_vorbereitung():
    shutil.rmtree(R, ignore_errors=True)
    os.makedirs(R)
    with open(f"{R}/bootzeiten", "w", encoding="ascii") as f:
        f.write("0.10 startsystem\n")
    shutil.copy(f"{FAT}/lea.conf", f"{R}/lea.conf.roh")
    sh("/usr/lib/lea/vorbereitung")


def start_dienste(stabil=12):
    log = open("/tmp/lea-test.log", "a", encoding="utf-8")
    env = {**os.environ, "DISPLAY": ":77", "BROWSER": BROWSER, "ZUSATZ": "--ozone-platform=x11 --disable-gpu --window-size=3840,1080 --window-position=0,0",
           "HOME": f"{R}/kiosk", "LEA_SOFTWARE": "ja", "LANG": "C.UTF-8", "LANGUAGE": "de", "TZ": "Europe/Vienna"}
    prozesse.append(subprocess.Popen(["setpriv", "--reuid=kiosk", "--regid=kiosk", "--clear-groups",
                                      "/usr/lib/lea/browser-schleife"], env=env, stdout=log, stderr=log,
                                     start_new_session=True))
    prozesse.append(subprocess.Popen(["/usr/lib/lea/waechter"], env={**os.environ, "STABIL": str(stabil), "TAKT": "2", **WAECHTER},
                                     stdout=log, stderr=log, start_new_session=True))


def alles_beenden():
    for p in prozesse:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
    prozesse.clear()
    sh("pkill", "-KILL", "-u", "kiosk", check=False)
    for _ in range(50):
        if sh("pgrep", "-u", "kiosk", check=False, stdout=subprocess.DEVNULL).returncode:
            break
        time.sleep(0.05)


def stromausfall():
    """Erst das Dateisystem hart abschalten, dann die Prozesse, nie umgekehrt."""
    fd = os.open(D, os.O_RDONLY)
    fcntl.ioctl(fd, EXT4_IOC_SHUTDOWN, struct.pack("I", 2))
    os.close(fd)
    alles_beenden()
    for _ in range(50):
        if sh("umount", D, check=False, stderr=subprocess.DEVNULL).returncode == 0:
            return
        time.sleep(0.1)
    raise RuntimeError("Datenpartition laesst sich nicht loesen")


def speicherdateien():
    d = f"{D}/profil/aktuell/Default"
    return glob.glob(f"{d}/LocalStorage*") + glob.glob(f"{d}/Local Storage/leveldb/*")


def seiten():
    with urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}/json/list", timeout=5) as r:
        return json.load(r)


def titel():
    """Ueberschrift des Hinweises, der gerade auf dem Bildschirm steht."""
    r = subprocess.run(["/usr/lib/lea/lea-seite", str(DEBUG), "3000", "abfrage"], capture_output=True, text=True, check=False,
                       input='location.protocol==="file:"&&document.querySelector("h1")?document.querySelector("h1").textContent:""')
    return json.loads(f'"{r.stdout.strip()}"')


def bild(name):
    if os.environ.get("BILDER"):
        subprocess.run(["import", "-display", ":77", "-window", "root", "-resize", "1920x", f"{os.environ['BILDER']}/{name}.png"], check=False)


def warte_bis(f, frist):
    ende = time.time() + frist
    while time.time() < ende:
        if f():
            return True
        time.sleep(0.2)
    return False


def log_text():
    with open("/tmp/lea-test.log", encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    for f in ("/tmp/lea-test.log",):
        if os.path.exists(f):
            os.unlink(f)
    einrichten()
    einbinden()
    xvfb = subprocess.Popen(["Xvfb", ":77", "-screen", "0", "3840x1080x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        with open(f"{FAT}/lea.conf", "w", encoding="ascii", newline="") as f:
            f.write(f"BASIS_URL=http://127.0.0.1:{PORT}{BASIS}\r\nTOKEN={TOKEN}\r\nMONITOR_LINKS=DP\r\n")
        start_vorbereitung()
        t = os.stat(f"{D}/lea/token")
        pruefe("Token liegt mit Rechten 0600 auf der Datenpartition", t.st_mode & 0o777 == 0o600)
        with open(f"{FAT}/lea.conf", encoding="ascii") as f:
            pruefe("Token ist in lea.conf geloescht", TOKEN not in f.read())
        pruefe("Rohdatei im RAM ist entfernt", not os.path.exists(f"{R}/lea.conf.roh"))
        pruefe("Kein Token in den Einstellungen der Dienste",
               TOKEN not in open(f"{R}/einstellungen.sh", encoding="utf-8").read())

        # Browser startet, bevor der Server erreichbar ist
        start_dienste()
        pruefe("Warteseite erscheint ohne Server",
               warte_bis(lambda: _seite_ist("file:"), 40))
        cmd = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
        pruefe("Token steht nicht in der Prozessliste", TOKEN not in cmd)
        lea = Lea(PORT, TOKEN, "127.0.0.1")
        t0 = time.time()
        m = lea.warte(40, seit=0)
        pruefe("Warteseite leitet weiter und meldet mit Token an", m is not None and len(lea.anmeldungen) == 1,
               f"{time.time() - t0:.1f} s nach dem Erscheinen des Servers")
        if not m:
            print(log_text()[-3000:])
            return
        geraet = m[1]
        # Ohne Fenstermanager macht Chrome sein X11-Fenster 1 Pixel kleiner als den Bildschirm.
        # Die genaue Groesse unter cage prueft qemu_tests.py.
        pruefe("Browserfenster reicht ueber beide Monitore", m[3] >= 3839 and m[4] >= 1079, f"{m[3]}x{m[4]}")
        pruefe("Cookie-Hinweis einer eingebetteten Webseite wird automatisch bestaetigt", warte_bis(lambda: lea.cookies > 0, 10))
        adresse = next(x["url"] for x in seiten() if x["type"] == "page")
        pruefe("Token ist aus der Adresse verschwunden", TOKEN not in adresse)
        pruefe("Sicherung nach erfolgreicher Anmeldung",
               warte_bis(lambda: os.path.exists(f"{D}/profil/sicherung/.vollstaendig"), 60))
        pruefe("Browser laeuft nach der Sicherung weiter", lea.warte(10) is not None)
        g = subprocess.run(["du", "-sm", f"{D}/profil/sicherung"], capture_output=True, text=True).stdout.split()[0]
        print(f"        Groesse der Sicherung: {g} MB")
        with open(f"{R}/kiosk/start.js", encoding="utf-8") as f:
            pruefe("Token nach der Anmeldung aus der Startdatei entfernt", TOKEN not in f.read())

        # Browser-Absturz
        pid = int(open(f"{R}/kiosk/browser.pid").read())
        os.kill(pid, signal.SIGKILL)
        time.sleep(1)
        m2 = lea.warte(40, seit=time.time())
        pruefe("Nach Browser-Absturz automatischer Neustart ohne Token",
               m2 is not None and m2[1] == geraet and len(lea.anmeldungen) == 1)

        # Harte Stromtrennungen
        random.seed(4711)
        gut = 0
        for i in range(1, RUNDEN + 1):
            mitten_im_start = i % 4 == 0
            if mitten_im_start:
                stromausfall()
                einbinden()
                start_vorbereitung()
                start_dienste()
                time.sleep(random.uniform(0.3, 3.0))
            else:
                time.sleep(random.uniform(0.0, 4.0))
            stromausfall()
            einbinden()
            start_vorbereitung()
            t0 = time.time()
            start_dienste()
            m = lea.warte(40, seit=t0)
            ok = m is not None and m[1] == geraet and len(lea.anmeldungen) == 1 and m[3] >= 3839
            gut += ok
            print(f"        Stromausfall {i:2d}: {'ok' if ok else 'FEHLER'}"
                  f"{' (waehrend des Starts)' if mitten_im_start else ''}", flush=True)
            if not ok:
                print(m, geraet, len(lea.anmeldungen), lea.abgelehnt, log_text()[-1500:])
        pruefe(f"{RUNDEN} harte Stromtrennungen ohne Datenverlust", gut == RUNDEN, f"{gut} von {RUNDEN}")
        pruefe("Token wurde insgesamt nur einmal verwendet", len(lea.anmeldungen) == 1 and not lea.abgelehnt)

        # Nach dem letzten Stromausfall darf keine Meldung ueber der Seite liegen:
        # die rechte Bildhaelfte der Testseite ist vollstaendig einfarbig
        time.sleep(3)
        farben = subprocess.run("import -display :77 -window root -crop 1900x1070+1930+0 -format %c histogram:info:-",
                                shell=True, capture_output=True, text=True).stdout.strip().splitlines()
        pruefe("Keine Meldung 'nicht richtig beendet' ueber der Seite", len(farben) == 1 and "0000C0" in farben[0],
               f"{len(farben)} Farbe(n)")

        # Beschaedigtes Profil
        stromausfall()
        einbinden()
        speicher = speicherdateien()
        print("        Lokaler Speicher: " + ", ".join(os.path.relpath(f, f"{D}/profil/aktuell") for f in speicher))
        for f in speicher:
            with open(f, "wb") as h:
                h.write(b"\0" * 100)
        start_vorbereitung()
        t0 = time.time()
        start_dienste()
        m = lea.warte(60, seit=t0)
        pruefe("Beschaedigtes Profil wird aus der Sicherung wiederhergestellt",
               m is not None and m[1] == geraet and len(lea.anmeldungen) == 1)

        # Sitzung verloren, Dateien aber formal in Ordnung: der Waechter muss es an der
        # Loginseite erkennen und die Sicherung zurueckspielen
        warte_bis(lambda: False, 8)
        alles_beenden()
        for f in speicherdateien():
            with open(f, "rb") as h:
                kopf = h.read(16)
            if kopf.startswith(b"SQLite format"):
                with open(f, "wb") as h:
                    h.write(kopf + b"\xff" * 4080)
            elif f.endswith(("-wal", "-shm", ".log", ".ldb")):
                os.unlink(f)
        t0 = time.time()
        start_dienste()
        m = lea.warte(70, seit=t0)
        pruefe("Verlorene Sitzung wird vom Waechter erkannt und wiederhergestellt",
               m is not None and m[1] == geraet and len(lea.anmeldungen) == 1)

        # Netzausfall beim Laden: Fehlerseite des Browsers darf nicht stehen bleiben
        lea.offen = False
        alles_beenden()
        start_dienste()
        time.sleep(6)
        sh("/usr/lib/lea/lea-seite", str(DEBUG), "5000", "oeffne", input=f"http://127.0.0.1:{PORT}{BASIS}".encode(), check=False)
        time.sleep(3)
        lea.offen = True
        m = lea.warte(40)
        pruefe("Fehlerseite wird durch die Warteseite ersetzt", m is not None and m[1] == geraet)

        # Token-Wechsel
        alles_beenden()
        lea.token = TOKEN + "-neu"
        lea.geraet = None
        with open(f"{FAT}/lea.conf", "w", encoding="ascii", newline="") as f:
            f.write(f"BASIS_URL=http://127.0.0.1:{PORT}{BASIS}/login#token={TOKEN}-neu\r\nCOOKIES_AKZEPTIEREN=nein\r\n")
        start_vorbereitung()
        cookies_vorher = lea.cookies
        with open(f"{FAT}/lea.conf", encoding="ascii") as f:
            pruefe("Token wird auch aus einem ganzen Anmeldelink geloescht", TOKEN not in f.read())
        t0 = time.time()
        start_dienste()
        m = lea.warte(40, seit=t0)
        pruefe("Neuer Token fuehrt zu neuer Anmeldung mit frischem Profil",
               m is not None and m[1] != geraet and len(lea.anmeldungen) == 2)

        time.sleep(6)
        pruefe("Mit COOKIES_AKZEPTIEREN=nein bleibt der Cookie-Hinweis stehen", lea.cookies == cookies_vorher)

        # Aufgehaengte Seite
        pid1 = open(f"{R}/kiosk/browser.pid").read()
        time.sleep(14)
        os.kill(int(pid1), signal.SIGSTOP)
        ok = warte_bis(lambda: open(f"{R}/kiosk/browser.pid").read() != pid1, 90)
        pruefe("Haengender Browser wird neu gestartet", ok and lea.warte(40) is not None)

        # Anderes Geraet hat den Infoscreen uebernommen: Hinweis, nach "Geraet abmelden" geht es von selbst weiter
        geraet = lea.letzte()[1]
        with lea.sperre:
            lea.geraet = "anderes-geraet"
        alles_beenden()
        start_dienste()
        pruefe("Belegter Infoscreen: verstaendlicher Hinweis auf dem Bildschirm",
               warte_bis(lambda: "auf einem anderen Gerät" in titel(), 60), titel())
        bild("belegt")
        with lea.sperre:
            lea.geraet = None
        t0 = time.time()
        m = lea.warte(60, seit=t0)
        pruefe("Nach dem Abmelden im Portal meldet sich der Bildschirm von selbst an", m is not None, f"{time.time() - t0:.0f} s")

        # Token abgelehnt
        alles_beenden()
        with lea.sperre:
            lea.geraet, lea.token = None, "ein-anderer"
        os.unlink(f"{D}/lea/angemeldet") if os.path.exists(f"{D}/lea/angemeldet") else None
        start_dienste()
        pruefe("Abgelehnter Token: verstaendlicher Hinweis", warte_bis(lambda: "Token abgelehnt" in titel(), 60), titel())
        bild("ungueltig")
        with lea.sperre:
            lea.token = TOKEN + "-neu"
        pruefe("Danach neuer Versuch ohne Eingriff", lea.warte(60, seit=time.time()) is not None)

        # Falsche Adresse: Server antwortet, Seite gibt es nicht
        alles_beenden()
        einstellungen = open(f"{R}/einstellungen.sh", encoding="utf-8").read()
        with open(f"{R}/einstellungen.sh", "w", encoding="utf-8") as f:
            f.write(einstellungen + f"BASIS_URL='http://127.0.0.1:{PORT}/gibt/es/nicht'\n")
        start_dienste()
        pruefe("Falsche Adresse: verstaendlicher Hinweis", warte_bis(lambda: "Infoscreen nicht gefunden" in titel(), 60), titel())
        bild("adresse")
        # Server nicht erreichbar: Ursache erscheint auf der Warteseite
        alles_beenden()
        with open(f"{R}/einstellungen.sh", "w", encoding="utf-8") as f:
            f.write(einstellungen + "BASIS_URL='http://127.0.0.1:9/infoscreen'\n")
        start_dienste()
        pruefe("Server nicht erreichbar: Ursache steht auf der Warteseite", warte_bis(lambda: titel() != "", 60), titel())
        bild("server")
        with open(f"{R}/einstellungen.sh", "w", encoding="utf-8") as f:
            f.write(einstellungen)

        # Chromium-Update und Rueckfall auf die alte Version
        alles_beenden()
        start_dienste()
        geraet = (lea.warte(60) or [0, None])[1]
        time.sleep(16)
        alles_beenden()
        with open(f"{D}/profil/aktuell/Last Version", encoding="utf-8") as f:
            echt = f.read().strip()
        chromium_version("999.0.0.0")
        start_dienste()
        m = lea.warte(60, seit=time.time())
        pruefe("Vor einer neueren Chromium-Version wird das Profil kopiert",
               m is not None and m[1] == geraet and os.path.exists(f"{D}/profil/vor-update/.vollstaendig"))
        alles_beenden()
        with open(f"{D}/profil/aktuell/Last Version", "w", encoding="utf-8") as f:
            f.write("999.0.0.0")
        shutil.rmtree(f"{D}/profil/sicherung", ignore_errors=True)
        chromium_version(echt)
        start_dienste()
        m = lea.warte(60, seit=time.time())
        pruefe("Beim Rueckfall auf die alte Version wird die passende Kopie verwendet",
               m is not None and m[1] == geraet and "ist aelter als das Profil" in log_text())

        pruefe("Token kommt im Protokoll nicht vor", TOKEN not in log_text())
        if os.path.exists(f"{D}/protokoll/bootzeiten.csv"):
            print("        Letzte Zeile bootzeiten.csv: " + open(f"{D}/protokoll/bootzeiten.csv").read().splitlines()[-1])
    finally:
        alles_beenden()
        xvfb.kill()
        sh("umount", D, check=False)
    print(f"\n{'ALLE TESTS BESTANDEN' if not fehler else 'FEHLGESCHLAGEN: ' + ', '.join(fehler)}")
    sys.exit(bool(fehler))


def _seite_ist(anfang):
    try:
        return any(s["url"].startswith(anfang) for s in seiten() if s["type"] == "page")
    except OSError:
        return False


if __name__ == "__main__":
    main()
