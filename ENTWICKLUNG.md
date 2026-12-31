# Entwicklung

Diese Datei richtet sich an alle, die das Image selbst bauen, eine neue Version veröffentlichen oder das Projekt erweitern wollen. Vorkenntnisse mit GitHub sind nicht nötig.

1. [Projekt hochladen](#1-projekt-hochladen)
2. [Image bauen](#2-image-bauen)
3. [Am echten Gerät testen](#3-am-echten-gerät-testen)
4. [Version freigeben](#4-version-freigeben)
5. [Nächste Version erstellen](#5-nächste-version-erstellen)
6. [Technik und Begründungen](#6-technik-und-begründungen)
7. [Weiteres Gerät ergänzen](#7-weiteres-gerät-ergänzen)
8. [Tests](#8-tests)

---

## 1. Projekt hochladen

Sie brauchen nur einen Browser und ein GitHub-Konto.

**Repository anlegen** (überspringen, wenn es schon da ist): Auf <https://github.com> oben rechts **+ › New repository** wählen, Namen eintragen, **Public** wählen und **Create repository** klicken. Öffentlich ist sinnvoll, weil andere Feuerwehren die Downloads sonst nicht sehen und GitHub öffentliche Projekte kostenlos baut.

**Dateien hochladen:**

1. `lea-kiosk-quellen.zip` unter Windows entpacken.
2. Den Ordner `Feuerwehrinfoscreenkiosk` öffnen und **alles darin** markieren, auch den Ordner `.github`.
3. Im Repository **Add file › Upload files** wählen und die markierten Dateien ins Fenster ziehen.
4. Unten **Commit changes** klicken. Vorhandene Dateien mit gleichem Namen werden ersetzt, auch README und LICENSE.
5. Prüfen, ob der Ordner `.github/workflows` mit `build.yml` im Repository steht.

Fehlt `.github`? Dann **Add file › Create new file** wählen, als Namen `.github/workflows/build.yml` eintippen und den Inhalt aus der entpackten Datei einfügen. Mit den beiden Dateien in `.github/ISSUE_TEMPLATE` ebenso verfahren.

> Vor jedem Hochladen kurz prüfen: Ist in `konfiguration/lea.conf` wirklich nichts ausgefüllt? Der Bau bricht sonst ab, aber die Datei wäre schon öffentlich.

---

## 2. Image bauen

1. Oben auf **Actions** klicken. Falls GitHub nachfragt, Workflows aktivieren.
2. Links **Image bauen und testen** wählen, rechts **Run workflow** und dann den grünen Knopf.
3. Warten. Ich schätze ein bis zwei Stunden, gemessen ist das noch nicht.

**Grüner Haken:** Unter **Releases** liegt eine Vorabversion (Pre-release) mit diesen Dateien:

| Datei | Zweck |
|---|---|
| `lea-kiosk.zip` | Neu einrichten: mit balenaEtcher auf die SSD schreiben |
| `lea-update.tar` | Vorhandenes Gerät per USB-Stick aktualisieren |
| `SHA256SUMS.txt` | Prüfsummen |
| `lea-kiosk-pakete.csv` | Alle Debian-Pakete mit Version, Lizenz und Link zum Quellcode |
| `lea-kiosk-lizenztexte.zip` | Lizenztexte der Pakete |

**Rotes Kreuz:** Es gibt absichtlich kein Release. Den Lauf anklicken. Unter **Summary** steht, welche Prüfung nicht bestanden wurde. Unter **Artifacts** liegt `diagnose-…` mit Protokollen und Bildschirmfotos. Die Tests verwenden nur erfundene Zugangsdaten.

| Fehlermeldung | Abhilfe |
|---|---|
| „Version … gibt es schon“ | Nummer in `VERSION` erhöhen, siehe Abschnitt 5 |
| Fehler 403 beim Veröffentlichen | **Settings › Actions › General › Workflow permissions** auf **Read and write permissions** stellen |
| Einzelne Prüfung in QEMU rot | Diagnosepaket ansehen. Tritt der Fehler beim zweiten Lauf nicht mehr auf, war der GitHub-Rechner überlastet |

---

## 3. Am echten Gerät testen

Eine Version wird erst freigegeben, wenn diese Liste am IGEL M340C abgearbeitet ist. Ergebnisse in die Tabelle „Getestete Geräte“ der README eintragen.

| Nr. | Prüfung | Erwartet | Ergebnis v1.1.1 (leer: offen) |
|---|---|---|---|
| 1 | Wartungsmenü, Taste 1: CPU, BIOS, Startmodus | notieren | GX-412HC, 2 GB RAM, BIOS 3.4.13, Legacy |
| 2 | Grafiktreiber und Ausgangsnamen | `radeon`, `DP-1` und `HDMI-A-1` (DVI) | ✅ |
| 3 | Bild auf beiden Ausgängen | je 1920x1080 bei 60 Hz | ✅ DisplayPort, DVI offen |
| 4 | Richtige Reihenfolge | linke Bildhälfte links | |
| 5 | Einschalten bei Stromzufuhr | startet ohne Tastendruck | |
| 6 | 20 Kaltstarts mit beiden Monitoren, vorher je mindestens 30 Sekunden stromlos | 20-mal beide Bilder, keine neue Anmeldung | |
| 7 | Aufwachen aus dem Standby: Monitore einschlafen lassen, dann IGEL einschalten | beide wachen auf | |
| 8 | Ein Monitorkabel im Betrieb ziehen und wieder anstecken | Bild kommt zurück, Browser startet nicht neu | |
| 9 | Nur die Monitore stromlos machen, nach 1 Minute wieder einschalten | Bild und Reihenfolge stimmen | |
| 10 | Betrieb mit nur einem Monitor, einmal an DP und einmal an DVI | Bild füllt den Monitor, keine Verzögerung | ✅ DisplayPort, DVI offen |
| 11 | Netzwerkkabel vor dem Start abziehen, nach 1 Minute anstecken | Hinweis, danach von selbst der Infoscreen | |
| 12 | Startzeit, 5 Starts, Zeile `infoscreen_sichtbar` | höchstens 25 s, angestrebt 15 s | 1 Start: 11 bis 12 s |
| 13 | Gesamtzeit mit der Stoppuhr | notieren | |
| 14 | Rückfallstufe (Taste 4) | beide Monitore zeigen ein Bild | |
| 15 | Update per USB-Stick von der vorigen Version | Anmeldung und Einstellungen bleiben | ✅ von v1.1.0 |
| 16 | Browser-Update (Taste 8), Dauer notieren | nach Neustart neue Version, Anmeldung bleibt | Suche ✅ („Chromium ist aktuell“), Einspielen offen |
| 17 | Dauerlauf 24 Stunden | Infoscreen aktuell, Browser nicht neu gestartet | |

Startzeiten: Wartungsmenü, Taste **7**. Die Werte zählen ab Kernelstart, die Zeit des BIOS kommt dazu.

---

## 4. Version freigeben

1. Auf **Releases** klicken und bei der Vorabversion den Stift (**Edit**) wählen.
2. Den Haken bei **Set as a pre-release** entfernen.
3. Den Haken bei **Set as the latest release** setzen.
4. **Update release** klicken.

Die Dateien bleiben dabei dieselben, die Sie getestet haben. Es wird nichts neu gebaut.

Hat der Test einen Fehler gezeigt, bleibt die Version eine Vorabversion. Den Fehler beheben und mit der nächsten Nummer neu bauen.

---

## 5. Nächste Version erstellen

1. `VERSION` öffnen, auf den Stift klicken und die Nummer erhöhen:

   | Änderung | Beispiel |
   |---|---|
   | Fehler behoben oder nur Debian-Pakete erneuert | v1.0.0 wird v1.0.1 |
   | Neue Funktion | v1.0.1 wird v1.1.0 |
   | Neue Einrichtung am Gerät nötig | v1.1.0 wird v2.0.0 |

2. In `CHANGELOG.md` oben einen Abschnitt `## v1.0.1 – Datum` mit den Änderungen ergänzen. Ohne ihn bricht der Bau ab.
3. Workflow starten (Abschnitt 2), testen (Abschnitt 3), freigeben (Abschnitt 4).

Auch ohne eigene Änderungen lohnt sich etwa zweimal im Jahr eine neue Version. Sie enthält dann die aktuellen Debian-Sicherheitsupdates für das ganze System.

---

## 6. Technik und Begründungen

### Aufbau der SSD

Das Image hat 3.565.158.400 Byte, erlaubt sind 3.600.000.000.

| Partition | Größe | Inhalt |
|---|---|---|
| 1, FAT32 `LEA-CONFIG` | 64 MiB | `lea.conf`, unter Windows sichtbar |
| 2, FAT32 | 128 MiB | GRUB für BIOS und UEFI, Kernel und Startsystem für beide Plätze |
| 3, ext4 | 1405 MiB | Token, Browserprofil mit Sicherung, Cache, Arbeitsbereich für Updates |
| 5 und 6, squashfs | je 900 MiB | Systemplätze a und b, schreibgeschützt |

Zwei vollständige Systemplätze passen auf 4 GB. Darum kann jedes Update in den freien Platz geschrieben werden, während das laufende System unberührt bleibt.

### Entscheidungen

- **Debian 13, cage, Chromium:** cage spannt ein Fenster über alle Monitore. Ab Version 0.2.0 beendet es sich nicht mehr zwingend, wenn der letzte Monitor wegfällt. Debian 13 liefert genau diese Version. Eine messbar schnellere Alternative ist nicht bekannt, gemessen wurde keine.
- **Eigenes Startsystem** statt initramfs-tools: lädt SSD, Grafik und Netzwerkkarte gleichzeitig und enthält nur die nötige Firmware.
- **MBR statt GPT:** Legacy-BIOS ist Pflicht, und manche ältere BIOS starten nicht von GPT. UEFI startet auch von MBR.
- **lz4 als Standard:** braucht zum Entpacken deutlich weniger Rechenzeit als zstd. Ob das auf der SSD des M340C überwiegt, zeigt nur der Vergleich am Gerät. Der Workflow bietet beides an und nennt im Release beide Messwerte.
- **Grafikspeicher 128 MB:** Ein Bild mit 3840x1080 belegt rund 16 MB. Zwei Ausgänge mit je drei Bildpuffern brauchen rund 50 MB im reservierten Speicher.
- **Eigene Erweiterung für Cookie-Hinweise** (`system/usr/share/lea/cookies`): Eingebettete Seiten laufen im Infoscreen abgeschottet. Niemand kann dort klicken, und die Zustimmung wird nicht gespeichert, der Hinweis käme also bei jedem Laden wieder. Die Erweiterung drückt bekannte Knöpfe und passende Beschriftungen, aber nur in Fenstern, die erkennbar von Cookies handeln. Knöpfe des Infoscreens bleiben unberührt. Sie braucht keine Rechte und keine Verbindung nach außen. Das Add-on „I still don't care about cookies“ kostete auf dem Testrechner 0,2 Sekunden Startzeit, die eigene Erweiterung unter 0,05.
- **Nur ein Grafiktreiber:** Zur Grafikkarte des M340C passen `radeon` und `amdgpu`. Das Startsystem sperrt den nicht gewählten in `/run/modprobe.d/lea.conf`.
- **Keine Anfragen an Google:** Das Chromium von Debian fragt trotz aller Richtlinien nach Konten (`accounts.google.com`) und Komponenten (`update.googleapis.com`). `--gaia-url` und `--component-updater` leiten nur diese eigenen Anfragen ins Leere. Webseiten, die im Infoscreen eingebettet sind, dürfen Google weiter verwenden. Die QEMU-Prüfung „Keine Verbindung zu fremden Servern“ zeigt, ob eine neue Chromium-Version weitere Adressen anspricht.
- **Drucken ist abgeschaltet**, damit kein Druckfenster das Bild verdeckt.

### Automatische Browser-Updates

Das Projekt soll keine Verbindung zu eigenen Servern aufbauen, Chromium aber trotzdem aktuell halten. Darum holt sich jedes Gerät die Pakete direkt von Debian. Debian signiert sie, und `apt` prüft die Signatur.

1. `browser-update` sieht frühestens nach drei Minuten Betrieb nach, höchstens einmal am Tag und mit niedrigster Priorität.
2. Der Download wird nach einem Stromausfall fortgesetzt.
3. Die Pakete werden in einer Arbeitskopie des laufenden Systems installiert. Danach muss der neue Browser dort starten.
4. Das Ergebnis geht in den freien Systemplatz und wird mit der Arbeitskopie verglichen.
5. GRUB startet den neuen Platz einmal zur Probe. Antwortet der Browser 20 Sekunden lang, wird er übernommen. Sonst läuft beim nächsten Einschalten wieder das alte System.
6. Nach drei erfolglosen Proben wird diese Version übersprungen.

Vor dem ersten Start einer neueren Version wird das Browserprofil kopiert, weil ein älteres Chromium ein neueres Profil nicht sicher lesen kann. Installiert wird höchstens etwa einmal pro Woche, um die SSD zu schonen.

**Grenze:** Verlangt eine neue Chromium-Version neuere Systembibliotheken, als das Image hat, bringt `apt` sie mit. Gelingt das nicht, bleibt die alte Version, und im Protokoll steht, dass ein System-Update nötig ist.

### Verhalten bei Stromausfall

- Datenpartition beschädigt: Reparatur beim Start, nur im äußersten Fall neu angelegt.
- Browserprofil beschädigt oder Anmeldung verloren: Sicherung zurückspielen, danach neue Anmeldung mit dem gespeicherten Token.
- Update unterbrochen: Der freie Platz ist während des Schreibens gesperrt, das alte System startet.

### Einstellungen für Fortgeschrittene in `lea.conf`

| Eintrag | Bedeutung |
|---|---|
| `AUSGANG_DP`, `AUSGANG_DVI` | Ausgangsnamen fest vorgeben, falls die Erkennung nicht passt |
| `GRAFIKTREIBER=amdgpu` | Ausweichtreiber, falls `radeon` Probleme macht |
| `ZEITSERVER` | eigener Zeitserver |
| `VORLESEN=nein` | Browserdateien beim Start nicht vorab lesen |
| `SSH=ja`, `SSH_SCHLUESSEL=` | Fernzugriff mit eigenem öffentlichem Schlüssel, `ssh root@<Adresse>` |

Zusätzliche Chromium-Schalter können in `/daten/lea/browser-optionen` stehen, einer pro Zeile. Eigene Kernelparameter setzt `/usr/lib/lea/bootenv setzen "lea_zusatz=…"`.

### Startzeit verbessern

Messung vom 31.12.2026: v1.0.0, IGEL M340C mit GX-412HC und 2 GB RAM, ein Monitor. Sekunden ab Kernelstart, die Zeit des BIOS kommt dazu.

| Abschnitt | bis | Dauer | Bemerkung |
|---|---|---|---|
| Startsystem, SSD, Systemplatz | 1,9 | 1,9 | |
| systemd, Einstellungen, Grafikkarte | 4,0 | 2,1 | |
| cage, drei Anläufe | 20,2 | 16,2 | in v1.1.0 geändert, siehe unten |
| Browser und Infoscreen | 24,0 | 3,9 | |

- Anlauf 1 und 2 scheiterten mit `failed to open /dev/dri/renderD128: Permission denied`. `kiosk-start` hatte nur auf `card0` gewartet, udev gab die Dateien aber erst später frei.
- Anlauf 3 stand elf Sekunden still und lief 0,2 Sekunden nach dem Laden von `amdgpu` weiter. Das spricht für diesen Treiber als Ursache, ein Beweis ist es nicht. Dauert der Start von cage wieder länger als vier Sekunden, schreibt `monitore` ins Protokoll, worauf gewartet wird.
- Die Netzwerkadresse kam erst nach 8,2 Sekunden. Früher kann der Infoscreen in diesem Netz nicht erscheinen.

Dasselbe Gerät nach der Korrektur: cage startet beim ersten Versuch in 1,2 Sekunden.

| Version | cage bereit | Browser antwortet | Netzwerkadresse | Infoscreen sichtbar |
|---|---|---|---|---|
| v1.0.0 | 20,2 | 22,9 | 8,2 | 24,0 |
| v1.1.0 | 5,8 | 9,5 | 9,6 | 10,4 |
| v1.1.1 | 5,8 | 9,4 | 8,4 | 11,2 bis 12,3 (LEA zeigte zuerst kurz die Anmeldeseite) |

Weitere Möglichkeiten:

1. BIOS: Netzwerkstart aus, Quick Boot ein, Legacy und UEFI vergleichen
2. `VORLESEN=nein` testen
3. Mit Kompression `zstd` bauen und vergleichen
4. 4 GB RAM einbauen
5. IGEL durchlaufen lassen und nur die Monitore schalten

---

## 7. Weiteres Gerät ergänzen

Alles, was nur für eine Hardware gilt, liegt in `geraete/<name>/geraet.env`: Grafiktreiber, Firmware, Kernelparameter und Muster der Ausgangsnamen.

1. Ordner `geraete/igel-m340c` kopieren und umbenennen.
2. Werte in `geraet.env` anpassen.
3. In `.github/workflows/build.yml` beim Schritt „Image bauen“ `-e GERAET=<name>` ergänzen.
4. Mit der Testliste aus Abschnitt 3 prüfen und die README ergänzen.

Ein Update für ein anderes Gerät lehnt `lea-update` ab.

---

## 8. Tests

| Befehl | Prüft | Läuft |
|---|---|---|
| `python3 tests/teile_test.py` | Einzelteile: Konfiguration, Token löschen, Monitore, Meldungen, Update-Abbruch, Projektregeln | im Workflow, ohne Image |
| `python3 tests/browser_test.py 20` | Anmeldung, Hinweise, Profil und Stromausfälle mit echtem Chrome | von Hand (root, Xvfb, ImageMagick, Benutzer `kiosk`) |
| `python3 tests/cookie_test.py` | Cookie-Hinweise: 11 Bauarten, dazu Knöpfe, die nie gedrückt werden dürfen | von Hand, wie oben |
| `python3 tests/qemu_tests.py …` | das fertige Image | im Workflow |

Regeln für Änderungen:

- Höchstens 100 Dateien, keine Verknüpfungen, keine leeren Ordner. `teile_test.py` prüft das.
- Keine Ausführungsrechte voraussetzen. Rechte setzt `bau/bauen.sh`.
- Keine echten Adressen, Namen oder Zugangsdaten, auch nicht in Beispielen. `bau/geheimnissuche.py` prüft Projekt und Image.

### Quellen

- [LEA-Wiki: Bildschirm im Feuerwehrhaus einrichten](https://wiki.feuerwehr.gv.at/lea/bildschirm-im-feuerwehrhaus-einrichten-31822002.html)
- [LEA-Wiki: Konfiguration im LEA-Portal](https://wiki.feuerwehr.gv.at/lea/konfiguration-im-lea-portal-31821995.html)
- [IGEL M340C, BIOS-Beschreibung](https://www.parkytowers.me.uk/thin/Igel/ud/ud3/M340C/firmware.shtml)
- [cage, Versionshinweise](https://github.com/cage-kiosk/cage/releases)
