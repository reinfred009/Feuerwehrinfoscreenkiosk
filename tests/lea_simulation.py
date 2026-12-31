#!/usr/bin/env python3
"""Einfacher Ersatz fuer den LEA-Server, nur fuer Tests.

Bildet das im LEA-Wiki beschriebene Verhalten nach: Anmeldung ueber
<Basis-URL>/login#token=..., Token verschwindet aus der Adresszeile, Bindung an
genau ein Geraet (Browserprofil), Meldung "Infoscreen bereits geoeffnet" bei einem
zweiten Geraet. Die Seite meldet laufend ihre Groesse an diesen Server.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASIS = "/infoscreen/ff-test"

SEITE = """<!doctype html><html lang="de"><head><meta charset="utf-8"><title>LEA-Infoscreen</title>
<style>html,body{margin:0;height:100%;overflow:hidden;font:48px sans-serif;color:#fff}
#a{position:fixed;inset:0 50% 0 0;background:#c00000}#b{position:fixed;inset:0 0 0 50%;background:#0000c0}
#t{position:fixed;left:40px;top:40px}</style></head><body><div id="a"></div><div id="b"></div><div id="t"></div>
<script>
const basis="__BASIS__", t=document.getElementById("t");
const sende=(w,d)=>fetch(basis+"/api/"+w,{method:"POST",body:JSON.stringify(d)}).then(r=>r.json());
let geraet=localStorage.getItem("geraet");
if(!geraet){geraet=crypto.getRandomValues(new Uint32Array(4)).join("-");localStorage.setItem("geraet",geraet);}
const start=Math.random().toString(36).slice(2);
async function login(){
  const m=location.hash.match(/^#token=(.+)$/);
  if(!m){t.textContent="LEA-Infoscreen: Token eingeben und Aktivieren";return;}
  history.replaceState(null,"",basis+"/login");
  const r=await sende("anmelden",{token:m[1],geraet});
  if(r.ok){localStorage.setItem("sitzung",r.sitzung);location.replace(basis);}
  else t.textContent=r.text;
}
async function anzeige(){
  const r=await sende("pruefen",{sitzung:localStorage.getItem("sitzung"),geraet});
  if(!r.ok){location.replace(basis+"/login");return;}
  t.textContent="Infoscreen läuft";
  // Eingebettete fremde Seite wie im Infoscreen: abgeschottet, ohne Bedienung
  const f=document.createElement("iframe");f.setAttribute("sandbox","allow-scripts");
  f.style="position:fixed;left:40px;top:300px;width:600px;height:300px;border:0;pointer-events:none";f.src=basis+"/fremd";document.body.append(f);
  setInterval(()=>sende("melden",{geraet,start,breite:innerWidth,hoehe:innerHeight}).catch(()=>{}),500);
}
location.pathname.endsWith("/login")?login():anzeige();
</script></body></html>""".replace("__BASIS__", BASIS)


FREMD = """<!doctype html><meta charset=utf-8><body><div role=dialog style="position:fixed;left:10px;top:10px;background:#fff">
Diese Webseite verwendet Cookies <button>Ablehnen</button><button onclick="new Image().src='__BASIS__/cookies-bestaetigt?'+Math.random()">Alle akzeptieren</button></div>""".replace("__BASIS__", BASIS)


class Lea:
    def __init__(self, port: int, token: str, adresse: str = "0.0.0.0"):
        self.token = token
        self.sperre = threading.Lock()
        self.geraet = None
        self.anmeldungen = []       # erfolgreiche Token-Eingaben
        self.abgelehnt = []
        self.meldungen = []         # (Zeit, Geraet, Seitenkennung, Breite, Hoehe)
        self.offen = True
        self.cookies = 0            # bestaetigte Cookie-Hinweise der eingebetteten Seite
        aussen = self

        class Anfrage(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def antworte(self, code, inhalt, typ):
                self.send_response(code)
                self.send_header("Content-Type", typ)
                self.send_header("Content-Length", str(len(inhalt)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(inhalt)

            def do_GET(self):
                if not aussen.offen:
                    self.close_connection = True
                    return
                if self.path.split("?")[0].rstrip("/") in (BASIS, BASIS + "/login"):
                    self.antworte(200, SEITE.encode(), "text/html; charset=utf-8")
                elif self.path == BASIS + "/fremd":
                    self.antworte(200, FREMD.encode(), "text/html; charset=utf-8")
                elif self.path.startswith(BASIS + "/cookies-bestaetigt"):
                    aussen.cookies += 1
                    self.antworte(200, b"", "image/png")
                else:
                    self.antworte(404, b"", "text/plain")

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if not aussen.offen:
                    self.close_connection = True
                    return
                r = aussen.verarbeite(self.path.rsplit("/", 1)[-1], d)
                self.antworte(200, json.dumps(r).encode(), "application/json")

        self.server = ThreadingHTTPServer((adresse, port), Anfrage)
        self.server.daemon_threads = True
        self.server.handle_error = lambda *a: None      # abgebrochene Verbindungen gehoeren zum Test
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def verarbeite(self, was, d):
        with self.sperre:
            if was == "anmelden":
                if d.get("token") != self.token:
                    self.abgelehnt.append("token")
                    return {"ok": False, "text": "Der Token ist ungültig."}
                if self.geraet not in (None, d["geraet"]):
                    self.abgelehnt.append("geraet")
                    return {"ok": False, "text": "Infoscreen bereits geöffnet"}
                self.geraet = d["geraet"]
                self.anmeldungen.append((time.time(), d["geraet"]))
                return {"ok": True, "sitzung": "s-" + d["geraet"]}
            if was == "pruefen":
                return {"ok": self.geraet is not None and d.get("sitzung") == "s-" + self.geraet}
            if was == "melden":
                self.meldungen.append((time.time(), d["geraet"], d["start"], d["breite"], d["hoehe"]))
                return {"ok": True}
        return {"ok": False}

    def letzte(self, seit=0.0):
        with self.sperre:
            return self.meldungen[-1] if self.meldungen and self.meldungen[-1][0] >= seit else None

    def warte(self, frist, seit=None, groesse=None):
        """Wartet auf eine Meldung des angemeldeten Infoscreens, optional in bestimmter Groesse."""
        seit = time.time() if seit is None else seit
        ende = time.time() + frist
        while time.time() < ende:
            m = self.letzte(seit)
            if m and (groesse is None or m[3:5] == groesse):
                return m
            time.sleep(0.1)
        return None


if __name__ == "__main__":
    import sys
    lea = Lea(int(sys.argv[1]), sys.argv[2])
    print("bereit", flush=True)
    while True:
        time.sleep(60)
