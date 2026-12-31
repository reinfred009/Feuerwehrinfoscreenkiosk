#!/usr/bin/env python3
"""Prueft die Erweiterung fuer Cookie-Hinweise mit einem echten Chrome/Chromium.

Aufruf: BROWSER=/pfad/zu/chrome python3 tests/cookie_test.py   (root, Xvfb, Benutzer "kiosk")
Fremde Seiten stecken wie im Infoscreen in abgeschotteten Rahmen ohne eigenen Speicher.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BROWSER = os.environ.get("BROWSER", "/usr/lib/chromium/chromium")
HAUPT, FREMD = 18090, 18091
MELDEN = "const m=w=>{new Image().src='/m?'+encodeURIComponent(w)+'&'+Math.random()};"
FEST = "position:fixed;left:5%;bottom:20px;width:80%;background:#fff;padding:20px;z-index:99"

# Name -> (Inhalt des <body>, soll bestaetigt werden?)
SEITEN = {
    "onetrust": (f"<div id=onetrust-banner-sdk style='{FEST}'>Wir verwenden Cookies <button id=onetrust-reject-all-handler onclick=\"m('FALSCH')\">Alle ablehnen</button>"
                 "<button id=onetrust-accept-btn-handler onclick=\"m('ok')\">Alle Cookies akzeptieren</button></div>", True),
    "usercentrics": ("<div id=usercentrics-root></div><script>const r=document.getElementById('usercentrics-root').attachShadow({mode:'open'});"
                     f"r.innerHTML=\"<div style='{FEST}'>Privatsphäre <button data-testid='uc-deny-all-button'>Ablehnen</button><button data-testid='uc-accept-all-button'>Alle akzeptieren</button></div>\";"
                     "r.querySelector('[data-testid=uc-accept-all-button]').onclick=()=>m('ok')</script>", True),
    "geschlossen": ("<cookie-hinweis></cookie-hinweis><script>const r=document.querySelector('cookie-hinweis').attachShadow({mode:'closed'});"
                    f"r.innerHTML=\"<div style='{FEST}'>Diese Seite nutzt Cookies <button>Einstellungen</button><button id=x>Alles akzeptieren</button></div>\";"
                    "r.getElementById('x').onclick=()=>m('ok')</script>", True),
    "allgemein": (f"<div style='{FEST}'><h2>Datenschutz</h2>Wir und unsere Partner nutzen Tracking. <a href='#' onclick=\"m('FALSCH')\">Mehr erfahren</a>"
                  "<button onclick=\"m('FALSCH')\">Nur notwendige Cookies akzeptieren</button><button onclick=\"m('ok')\"> Alle  akzeptieren </button></div>", True),
    "spaet": ("<script>setTimeout(()=>{const d=document.createElement('div');d.setAttribute('role','dialog');"
              f"d.style='{FEST}';d.innerHTML=\"Ihre Einwilligung zu Cookies <button aria-label='Zustimmen und weiter'><i></i></button>\";"
              "d.querySelector('button').style='width:60px;height:30px';d.querySelector('button').onclick=()=>m('ok');document.body.append(d)},3500)</script>", True),
    "englisch": (f"<dialog open class=x style='{FEST}'>We use cookies to improve this site <button onclick=\"m('FALSCH')\">Decline</button><button onclick=\"m('ok')\">Accept</button></dialog>", True),
    "nur-ok": (f"<div class=cookie-leiste style='{FEST}'>Diese Webseite verwendet Cookies. <a href='#' role=button onclick=\"m('ok')\">OK</a></div>", True),
    # Speichert nicht und laedt sich nach dem Zustimmen neu: darf keine Endlosschleife ergeben
    "schleife": (f"<div id=cookie-banner style='{FEST}'>Cookies <button onclick=\"m('ok');setTimeout(()=>location.reload(),200)\">Alle akzeptieren</button></div>"
                 "<script>m('geladen');setInterval(()=>{if(document.getElementById('cookie-banner').offsetHeight===0)m('ausgeblendet')},1000)</script>", True),
    # Scheitert am fehlenden Speicher und bleibt stehen: wird samt Abdunkelung ausgeblendet
    "bleibt-stehen": ("<div class=cookie-overlay id=dunkel style='position:fixed;inset:0;background:#000a'></div>"
                      f"<div id=hinweis style='{FEST}'>Cookies <button onclick=\"m('ok');localStorage.setItem('a','b');this.parentNode.remove()\">Alle akzeptieren</button></div>"
                      "<script>setInterval(()=>{if(!document.getElementById('hinweis').offsetHeight&&!document.getElementById('dunkel').offsetHeight)m('ausgeblendet')},1000)</script>", True),
    # Hinweis in einem Rahmen im Rahmen
    "verschachtelt": (f"<iframe style='position:fixed;inset:0;width:100%;height:100%' src='/s/innen'></iframe>", True),
    "innen": (f"<div role=dialog style='{FEST}'>Einwilligung für Cookies<button title='Alle akzeptieren' class=sp_choice_type_11 onclick=\"m('ok')\">Alle akzeptieren</button></div>", True),
    "eigener-text": (f"<div style='{FEST}'>Hier gibt es Kekse <button onclick=\"m('ok')\">Passt schon!</button></div>", True),
    # Diese Knoepfe duerfen nie gedrueckt werden
    "einsatz": (f"<div role=dialog style='{FEST}'>Einsatz B3 Wohnhausbrand <button onclick=\"m('FALSCH')\">Akzeptieren</button><button onclick=\"m('FALSCH')\">OK</button></div>"
                "<footer>Impressum Datenschutz Cookies</footer>", False),
    "formular": ("<main>Newsletter <button onclick=\"m('FALSCH')\">Zustimmen</button><button onclick=\"m('FALSCH')\">Alle zulassen</button></main>", False),
}
IM_INFOSCREEN = f"""<div style="position:fixed;inset:0;background:#123;color:#fff" class="app"><div role="dialog" style="position:fixed;top:10px;left:10px;background:#444">
Rückmeldung zum Einsatz <button onclick="m('FALSCH')">Zustimmen</button><button onclick="m('FALSCH')">Alle akzeptieren</button><button onclick="m('FALSCH')">OK</button></div>
<button onclick="m('FALSCH')">Bestätigen</button><p>Datenschutz Cookies Impressum</p></div>"""


def main():
    zaehler = {}
    sperre = threading.Lock()

    class S(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/m":
                quelle = self.headers.get("Referer", "")
                name = re.search(r"/s/([\w-]+)", quelle)
                # Abgeschottete Rahmen senden nur den Server als Herkunft, darum steht der Name in der Meldung
                was = urllib.parse.unquote(u.query.split("&")[0])
                with sperre:
                    zaehler.setdefault(was.split("|")[0], Counter())[was.split("|")[1]] += 1
                inhalt, typ = b"", "image/png"
            elif u.path.startswith("/s/"):
                name = u.path[3:]
                inhalt, typ = f"<!doctype html><meta charset=utf-8><body><script>{MELDEN.replace(chr(39) + '/m?' + chr(39) + '+encodeURIComponent(w)', chr(39) + '/m?' + chr(39) + '+encodeURIComponent(' + chr(39) + name + '|' + chr(39) + '+w)')}</script>{SEITEN[name][0]}</body>".encode(), "text/html; charset=utf-8"
            else:
                rahmen = "".join(f"<iframe sandbox='allow-scripts' style='width:600px;height:300px' src='http://127.0.0.1:{FREMD}/s/{n}'></iframe>"
                                 for n in SEITEN if n != "innen")
                m = MELDEN.replace("encodeURIComponent(w)", "encodeURIComponent('infoscreen|'+w)")
                inhalt, typ = f"<!doctype html><meta charset=utf-8><script>{m}</script>{IM_INFOSCREEN}<div style='position:absolute;top:200px;z-index:5'>{rahmen}</div>".encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(inhalt)))
            self.end_headers()
            self.wfile.write(inhalt)

    for port in (HAUPT, FREMD):
        s = ThreadingHTTPServer(("127.0.0.1", port), S)
        s.handle_error = lambda *a: None
        threading.Thread(target=s.serve_forever, daemon=True).start()

    d = tempfile.mkdtemp()
    erw = f"{d}/cookies"
    shutil.copytree(f"{PROJEKT}/system/usr/share/lea/cookies", erw)
    with open(f"{erw}/eigene-texte.js", "w", encoding="utf-8") as f:
        f.write('var leaEigeneTexte = ["Passt schon!"];\n')
    subprocess.run(["chmod", "-R", "a+rX", d], check=True)
    os.makedirs(f"{d}/profil")
    shutil.chown(f"{d}/profil", "kiosk")
    with open(f"{PROJEKT}/system/usr/lib/lea/browser-schleife", encoding="utf-8") as f:
        assert "--load-extension=" in f.read(), "Browserschleife laedt die Erweiterung nicht"
    x = subprocess.Popen(["Xvfb", ":79", "-screen", "0", "1920x2400x24"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    b = subprocess.Popen(["setpriv", "--reuid=kiosk", "--regid=kiosk", "--clear-groups", BROWSER, "--ozone-platform=x11", "--disable-gpu",
                          "--no-first-run", "--kiosk", "--window-size=1920,2400", f"--user-data-dir={d}/profil", f"--disable-extensions-except={erw}",
                          f"--load-extension={erw}", "--no-proxy-server", f"http://127.0.0.1:{HAUPT}/"],
                         env={"PATH": os.environ["PATH"], "DISPLAY": ":79", "HOME": f"{d}/profil"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(22)
        if os.environ.get("BILDER"):
            subprocess.run(["import", "-display", ":79", "-window", "root", f"{os.environ['BILDER']}/cookies.png"], check=False)
    finally:
        b.kill()
        b.wait()
        x.kill()
        shutil.rmtree(d, ignore_errors=True)
    fehler = 0
    with sperre:
        for name, (_, soll) in SEITEN.items():
            if name == "verschachtelt":
                continue
            z = zaehler.get(name, Counter())
            ok = (z["ok"] >= 1 if soll else z["ok"] == 0) and z["FALSCH"] == 0
            if name == "schleife":
                ok = ok and z["geladen"] <= 3 and z["ausgeblendet"] > 0
            if name == "bleibt-stehen":
                ok = ok and z["ok"] == 1 and z["ausgeblendet"] > 0
            fehler += not ok
            print(("OK      " if ok else "FEHLER  ") + name + "  " + (", ".join(f"{k}: {v}" for k, v in z.items()) or "kein Knopf gedrueckt"))
        z = zaehler.get("infoscreen", Counter())
        ok = not z
        fehler += not ok
        print(("OK      " if ok else "FEHLER  ") + "Knoepfe des Infoscreens bleiben unberuehrt  " + str(dict(z)))
    print("ALLE TESTS BESTANDEN" if not fehler else f"{fehler} FEHLGESCHLAGEN")
    sys.exit(bool(fehler))


if __name__ == "__main__":
    main()
