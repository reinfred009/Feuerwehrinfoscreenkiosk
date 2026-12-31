#!/usr/bin/env python3
"""Listet alle Debian-Pakete des Images mit Version, Lizenzen und exakter Quelle auf.

Aufruf: paketliste.py <Wurzel> <liste.csv> <lizenztexte.zip> [Pakete der Bauumgebung ...]
Die zusaetzlichen Pakete (GRUB, busybox) landen nicht als Paket im Image, sondern als
einzelne Dateien auf der Startpartition und im Startsystem.
"""
import csv
import os
import re
import subprocess
import sys
import urllib.parse
import zipfile

FORMAT = r"${db:Status-Abbrev}|${Package}|${Version}|${Architecture}|${source:Package}|${source:Version}|${Homepage}\n"


def pakete(wurzel: str, auswahl=()):
    r = subprocess.run(["dpkg-query", f"--admindir={os.path.join(wurzel, 'var/lib/dpkg')}", "-W", "-f", FORMAT, *auswahl],
                       capture_output=True, text=True, check=True)
    for z in r.stdout.splitlines():
        status, *rest = z.split("|")
        if status.startswith("ii"):
            yield rest


def lizenzen(text: str) -> str:
    """Kurznamen aus copyright-Dateien im DEP-5-Format, sonst bekannte Lizenznamen im Text."""
    if re.search(r"(?mi)^Format:.*copyright-format", text):
        namen = {" ".join(n.split()) for n in re.findall(r"(?mi)^License:[ \t]*(\S.*)$", text)}
        if namen:
            return "; ".join(sorted(namen, key=str.lower))
    gefunden = sorted(set(re.findall(r"/usr/share/common-licenses/([A-Za-z0-9.+-]*[A-Za-z0-9])", text)))
    for muster, name in ((r"Permission is hereby granted, free of charge", "MIT/X11"),
                         (r"Redistribution and use in source and binary forms", "BSD"),
                         (r"public domain", "public-domain"), (r"Mozilla Public License", "MPL"),
                         (r"SIL Open Font License", "OFL"), (r"Apache License", "Apache")):
        if re.search(muster, re.sub(r"\s+", " ", text), re.I) and name not in gefunden:
            gefunden.append(name)
    return "; ".join(gefunden) or "siehe Lizenztext"


def lies_copyright(wurzel: str, paket: str) -> str:
    pfad = os.path.join(wurzel, "usr/share/doc", paket)
    # Der Ordner ist bei manchen Paketen eine Verknuepfung auf ein anderes Paket
    if os.path.islink(pfad):
        pfad = os.path.join(wurzel, "usr/share/doc", os.path.basename(os.readlink(pfad)))
    try:
        with open(os.path.join(pfad, "copyright"), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def main() -> None:
    wurzel, csv_datei, zip_datei, *extra = sys.argv[1:]
    zeilen, texte = [], {}
    for quelle, liste, ort in ((wurzel, pakete(wurzel), "Image"),
                               ("/", pakete("/", extra) if extra else (), "Startpartition und Startsystem")):
        for paket, version, arch, src, src_version, seite in liste:
            text = lies_copyright(quelle, paket)
            if text:
                texte[paket] = text
            url = "https://snapshot.debian.org/package/%s/%s/" % (urllib.parse.quote(src), urllib.parse.quote(src_version, safe=":~+"))
            zeilen.append([paket, version, arch, lizenzen(text), src, src_version, url, seite, ort])
    zeilen.sort()
    with open(csv_datei, "w", encoding="utf-8-sig", newline="") as f:      # so oeffnet Excel die Datei richtig
        w = csv.writer(f, delimiter=";")
        w.writerow(["Paket", "Version", "Architektur", "Lizenzen", "Quellpaket", "Quellversion", "Quellcode", "Projektseite", "Verwendet in"])
        w.writerows(zeilen)
    with zipfile.ZipFile(zip_datei, "w", zipfile.ZIP_DEFLATED) as z:
        for paket in sorted(texte):
            z.writestr(f"{paket}/copyright.txt", texte[paket])
        gemeinsam = os.path.join(wurzel, "usr/share/common-licenses")
        for n in sorted(os.listdir(gemeinsam)) if os.path.isdir(gemeinsam) else ():
            p = os.path.join(gemeinsam, n)
            if os.path.isfile(p) and not os.path.islink(p):
                z.write(p, f"_Lizenztexte/{n}.txt")
    ohne = [z[0] for z in zeilen if z[0] not in texte]
    print(f"{len(zeilen)} Pakete, {len(texte)} Lizenztexte" + (f", ohne Lizenztext: {', '.join(ohne)}" if ohne else ""))


if __name__ == "__main__":
    main()
