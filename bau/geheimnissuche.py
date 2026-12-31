#!/usr/bin/env python3
"""Sucht nach Token, Passwoertern, privaten Schluesseln und Geraetekennungen.

  geheimnissuche.py --system <Ordner> ...   entpacktes System
  geheimnissuche.py --projekt <Ordner>      Quelltext des Projekts
Rueckgabe 0: nichts gefunden, 1: Fund. Ausgegeben wird nur der Ort, nie der Inhalt.
"""
import os
import re
import stat
import sys

INHALT = {
    "privater Schluessel": re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----\r?\n(?:[^\n]{1,80}\r?\n){0,3}[A-Za-z0-9+/=]{40,}"),
    "GitHub-Zugangsschluessel": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,})\b"),
    "Anmeldelink mit Token": re.compile(rb"#token=(?!geheim|tok|abc|xyz|test|\$|\{|<|\.\.\.|\\|\")[A-Za-z0-9._~+/-]{8,}", re.I),
}
KONFIG = {
    "ausgefuellter TOKEN": re.compile(rb"(?m)^[ \t]*TOKEN[ \t]*=[ \t]*[^\s#$\"'][^\r\n]{5,}"),
    "ausgefuellte BASIS_URL": re.compile(rb"(?m)^[ \t]*BASIS_URL[ \t]*=[ \t]*https?://"),
}
VERBOTEN = re.compile(r"(^|/)(ssh_host_[a-z0-9]+_key|id_(rsa|ed25519|ecdsa)|\.netrc|\.git-credentials|random-seed)$")
# Echte Infoscreen-Adressen gehoeren nicht ins Projekt; Wiki und Beispiel-Domains sind erlaubt
ADRESSE = re.compile(rb"https?://([a-z0-9.-]*(?:feuerwehr|notruf)[a-z0-9.-]*)", re.I)
ERLAUBT = {b"wiki.feuerwehr.gv.at"}


def dateien(wurzel):
    for ordner, unter, namen in os.walk(wurzel):
        unter[:] = [u for u in unter if u not in (".git", "ausgabe", "__pycache__")]
        for n in namen:
            p = os.path.join(ordner, n)
            try:
                m = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISREG(m.st_mode):
                yield p, os.path.relpath(p, wurzel), m.st_size


def paketdateien(wurzel):
    """Dateien aus unveraenderten Debian-Paketen, zum Beispiel oeffentliche Testschluessel."""
    menge, info = set(), os.path.join(wurzel, "var/lib/dpkg/info")
    if os.path.isdir(info):
        for n in os.listdir(info):
            if n.endswith(".list"):
                with open(os.path.join(info, n), encoding="utf-8", errors="replace") as f:
                    for z in f:
                        z = z.strip().lstrip("/")
                        menge.add(z)
                        if z.startswith(("lib/", "bin/", "sbin/")):
                            menge.add("usr/" + z)
    return menge


def pruefe_system(wurzel):
    funde, hinweise, eigen = [], [], paketdateien(wurzel)
    for p, r, groesse in dateien(wurzel):
        if VERBOTEN.search(r) and groesse:
            funde.append((r, "Schluessel oder Zufallswert, der auf jedem Geraet gleich waere"))
        with open(p, "rb") as f:
            d = f.read()
        muster = dict(INHALT)
        if r.endswith("lea.conf") or r.startswith("etc/lea/"):
            muster.update(KONFIG)
        for name, m in muster.items():
            if m.search(d):
                (hinweise if r in eigen else funde).append((r, name))
    p = os.path.join(wurzel, "etc/machine-id")
    if os.path.isfile(p) and os.path.getsize(p) > 0:
        funde.append(("etc/machine-id", "Geraetekennung ist nicht leer"))
    p = os.path.join(wurzel, "etc/shadow")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for z in f:
                name, wert, *_ = z.split(":")
                if not wert or wert[0] not in "*!":
                    funde.append(("etc/shadow", f"Benutzer {name} hat ein Passwort oder keinen Schutz"))
    for h in hinweise:
        print(f"Hinweis: {h[1]} in Paketdatei {h[0]} (oeffentlich, aus Debian)")
    return funde


def pruefe_projekt(wurzel):
    funde = []
    for p, r, _ in dateien(wurzel):
        with open(p, "rb") as f:
            d = f.read()
        muster = dict(INHALT)
        if r.endswith((".conf", ".env", ".yml", ".md", ".txt")):
            muster.update(KONFIG)
        for name, m in muster.items():
            if m.search(d):
                funde.append((r, name))
        for m in ADRESSE.finditer(d):
            if m.group(1).lower() not in ERLAUBT:
                funde.append((r, "echte Adresse eines Feuerwehr-Servers"))
    return funde


def main():
    a = sys.argv[1:]
    funde = []
    while a:
        art, ordner, a = a[0], a[1], a[2:]
        f = pruefe_system(ordner) if art == "--system" else pruefe_projekt(ordner)
        print(f"{art[2:]}: {len(f)} Fund(e)")
        funde += f
    for ort, name in funde:
        print(f"FUND: {name} in {ort}")
    sys.exit(bool(funde))


if __name__ == "__main__":
    main()
