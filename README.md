# LEA-Infoscreen auf dem IGEL M340C

Dieses Projekt baut ein flashfertiges Image. Der IGEL startet damit direkt in den LEA-Infoscreen und zeigt ihn als ein Fenster über zwei Full-HD-Monitore. Grundlage sind Debian 13, cage und Chromium.

**Stand der Prüfung:** Die Anmelde-, Profil- und Startlogik wurde einzeln getestet. Das fertige Image prüft der GitHub-Workflow in QEMU, bevor er es veröffentlicht. Am echten IGEL ist noch nichts geprüft. Dafür gibt es die [Testliste](#12-testliste-für-das-echte-gerät).

## Inhalt

1. [Image bauen lassen (GitHub)](#1-image-bauen-lassen-github)
2. [SSD flashen](#2-ssd-flashen)
3. [Ersteinrichtung](#3-ersteinrichtung)
4. [BIOS einstellen](#4-bios-einstellen)
5. [Verkabelung und Monitore](#5-verkabelung-und-monitore)
6. [Betrieb mit Bewegungsmelder](#6-betrieb-mit-bewegungsmelder)
7. [Monitore tauschen, Token wechseln](#7-monitore-tauschen-token-wechseln)
8. [Wartung](#8-wartung)
9. [Chromium und System aktualisieren](#9-chromium-und-system-aktualisieren)
10. [Fehlersuche](#10-fehlersuche)
11. [Startzeit messen und verbessern](#11-startzeit-messen-und-verbessern)
12. [Testliste für das echte Gerät](#12-testliste-für-das-echte-gerät)
13. [Technik und Begründungen](#13-technik-und-begründungen)

---

## 1. Image bauen lassen (GitHub)

Sie brauchen nur einen Browser und ein kostenloses GitHub-Konto. GitHub baut das Image auf einem eigenen Rechner.

### Repository anlegen

1. Auf <https://github.com> anmelden oder registrieren.
2. Oben rechts auf **+** und dann **New repository** klicken.
3. Name eintragen, zum Beispiel `lea-kiosk`.
4. **Public** wählen. Das Projekt enthält weder Token noch Basis-URL, und öffentliche Repositorys dürfen kostenlos bauen. Ein privates Repository geht auch, verbraucht aber das monatliche Freikontingent.
5. **Create repository** klicken.

### Dateien hochladen

1. `lea-kiosk-quellen.zip` auf dem PC **entpacken**.
2. Im neuen Repository auf **uploading an existing file** klicken (später: **Add file › Upload files**).
3. Den Ordner `lea-kiosk` öffnen, **alles darin** markieren und in das Browserfenster ziehen. Der Ordner `.github` muss dabei sein.
4. Unten auf **Commit changes** klicken.
5. Prüfen, ob im Repository der Ordner `.github/workflows` mit der Datei `build.yml` steht.

Fehlt `.github`? Dann **Add file › Create new file** wählen, als Namen `.github/workflows/build.yml` eintippen, den Inhalt der Datei aus dem entpackten Ordner einfügen und speichern.

### Workflow starten

1. Oben auf **Actions** klicken. Falls GitHub nachfragt, Workflows aktivieren.
2. Links **LEA-Image bauen** wählen, rechts **Run workflow**, dann den grünen Knopf **Run workflow**.
3. Warten. Ich schätze etwa eine Stunde, gemessen ist das noch nicht.
4. Bei einem **grünen Haken** liegt das Ergebnis auf der Startseite des Repositorys rechts unter **Releases**.

Im Release liegen drei Dateien:

| Datei | Zweck |
|---|---|
| `lea-kiosk.zip` | Zum Flashen. Nicht entpacken |
| `SHA256SUMS.txt` | Prüfsummen |
| `lea-update.tar` | Nur für spätere Updates ohne neues Flashen |

### Wenn der Lauf rot ist

Dann gibt es absichtlich kein Release. Den Lauf anklicken: Unter **Summary** steht, welche Prüfung nicht bestanden wurde. Unter **Artifacts** liegt `diagnose-…` mit Protokollen und Bildschirmfotos. Diese Datei enthält keinen echten Token, denn die Tests verwenden einen erfundenen.

Meldet erst der letzte Schritt einen Rechtefehler (403), dann unter **Settings › Actions › General › Workflow permissions** die Einstellung **Read and write permissions** wählen und den Workflow neu starten.

---

## 2. SSD flashen

> Alle Daten auf der SSD gehen verloren.

1. SSD aus dem IGEL ausbauen und mit einem USB-SATA-Adapter an den PC anstecken.
2. [balenaEtcher](https://etcher.balena.io) starten.
3. **Flash from file** und `lea-kiosk.zip` wählen.
4. **Select target**: die 4-GB-SSD wählen. Genau hinsehen, damit keine andere Platte überschrieben wird.
5. **Flash!** klicken und die Überprüfung abwarten.
6. SSD kurz abstecken und wieder anstecken.

Windows zeigt danach das Laufwerk **LEA-CONFIG**. Fragt Windows, ob ein weiteres Laufwerk formatiert werden soll, immer **Abbrechen** wählen.

Zum Ausprobieren können Sie auch einen USB-Stick (ab 4 GB) flashen und den IGEL davon starten. Sind SSD und Stick gleichzeitig mit diesem Image bespielt, stecken Sie die SSD dafür ab.

---

## 3. Ersteinrichtung

### Weg A: am PC (empfohlen)

1. Auf dem Laufwerk **LEA-CONFIG** die Datei `lea.conf` mit dem Editor öffnen.
2. Zwei Zeilen ausfüllen:

   ```ini
   BASIS_URL=https://…
   TOKEN=…
   ```

   Beides steht im LEA-Portal beim Infoscreen: die **Basis-URL** in der Kopfkarte der Bearbeitungsansicht, der **Token** unter **Gerät › Zugang**. Sie können bei `BASIS_URL` auch den ganzen Anmeldelink mit `/login#token=…` einfügen.
3. Speichern, Laufwerk auswerfen, SSD einbauen.

### Weg B: am IGEL

Sind die Zeilen leer, fragt der IGEL beim ersten Start beide Angaben ab. Dafür eine USB-Tastatur anstecken. Die deutsche Belegung ist eingestellt.

### Wichtig beim ersten Start

**Lassen Sie den IGEL nach der ersten Anmeldung mindestens zwei Minuten eingeschaltet, am besten an einer normalen Steckdose.** Erst dann ist die Anmeldung sicher gespeichert und eine Sicherungskopie angelegt.

Fällt der Strom in den ersten Sekunden nach der Anmeldung aus, kennt LEA den Bildschirm schon, der IGEL aber nicht mehr. LEA zeigt dann „Infoscreen bereits geöffnet“. Abhilfe: im LEA-Portal **Gerät abmelden** und den IGEL neu starten.

Der Token wird beim ersten Start auf die geschützte Datenpartition verschoben und in `lea.conf` gelöscht.

---

## 4. BIOS einstellen

Beim Einschalten mehrmals **Entf** (Del) drücken. Bei neueren BIOS-Versionen erscheint ein Menü mit Symbolen, dort **SCU** wählen. Die Bezeichnungen unten sind sinngemäß, denn sie unterscheiden sich je nach BIOS-Version. Nicht jede Option muss vorhanden sein.

| Einstellung | Wert | Grund |
|---|---|---|
| Verhalten nach Stromausfall (AC Power Loss, Power On after AC) | **Immer einschalten** | Ohne diese Option startet der IGEL nicht mit der Steckdose. „Letzter Zustand“ genügt meist auch |
| Startreihenfolge | SSD an erster Stelle | Kein Warten auf USB oder Netzwerk |
| Start über Netzwerk (PXE, Network Stack) | Aus | Spart oft mehrere Sekunden |
| Quick Boot / Fast Boot | Ein | Kürzere Hardwareprüfung |
| Quiet Boot / Startlogo-Wartezeit | Wartezeit 0 | |
| Boot Type | Legacy **oder** UEFI | Das Image kann beides. Beide messen und den schnelleren lassen |
| Secure Boot | Aus | Das Image ist nicht signiert |
| Gemeinsamer Grafikspeicher (UMA) | **128 MB** bei 2 GB RAM, **256 MB** ab 4 GB | Begründung in [Abschnitt 13](#13-technik-und-begründungen) |
| SATA-Modus | AHCI | |
| Serielle/parallele Anschlüsse, Audio, WLAN | Aus, falls nicht gebraucht | Weniger zu initialisieren |

Kann Ihr BIOS nicht bei Stromzufuhr einschalten, bleibt die Betriebsart „IGEL läuft durch“ aus [Abschnitt 6](#6-betrieb-mit-bewegungsmelder).

---

## 5. Verkabelung und Monitore

| Monitor | Anschluss am IGEL | Kabel | Eingang am Monitor |
|---|---|---|---|
| links | DisplayPort | DP-auf-HDMI-Kabel | HDMI |
| rechts | DVI-I | DVI-auf-HDMI-Adapter und HDMI-Kabel | HDMI |

Einstellungen im Menü beider Monitore, soweit vorhanden:

- Eingang fest auf **HDMI** stellen und die automatische Eingangssuche ausschalten. Sonst sucht der Monitor beim Aufwachen zuerst auf VGA.
- Automatisches Ausschalten und tiefen Ruhezustand abschalten.
- Overscan aus, Bildformat 1:1 oder „Voll“.

Der DVI-Ausgang ist nur für 60 Hz ausgelegt. Das Image stellt beide Monitore fest auf 1920x1080 bei 60 Hz.

Im LEA-Portal: Der Infoscreen sieht **einen** Bildschirm mit 3840x1080 Bildpunkten. Legen Sie das Design so an, dass kein wichtiges Element über die Mitte läuft, dort sitzt der Rahmen der Monitore.

---

## 6. Betrieb mit Bewegungsmelder

**Variante 1: Der IGEL hängt an der geschalteten Steckdose.** Jede Bewegung startet das Gerät neu. Hartes Ausschalten ist erlaubt, das System ist dafür gebaut. Stellen Sie die Nachlaufzeit des Bewegungsmelders großzügig ein, zum Beispiel 30 Minuten, damit das Bild nicht mitten im Einsatz verschwindet.

**Variante 2: Der IGEL läuft durch, nur die Monitore werden geschaltet.** Das ist mit Abstand die schnellste Lösung, weil der Start ganz entfällt. Es dauert nur so lange, bis die Monitore wach sind. Das Image unterstützt diese Variante ohne Änderung. Wenn der Stromverbrauch des IGEL im Dauerbetrieb akzeptabel ist, empfehle ich sie.

---

## 7. Monitore tauschen, Token wechseln

### Links und rechts vertauscht

- **Am IGEL:** Tastatur anstecken, **Strg+Alt+F2**, Punkt **3**. Wirkt sofort und bleibt gespeichert.
- **Am PC:** in `lea.conf` die Zeile `MONITOR_LINKS=DP` auf `MONITOR_LINKS=DVI` ändern (oder umgekehrt).

### Token oder Basis-URL wechseln

1. Im LEA-Portal beim Infoscreen **Gerät abmelden**, falls noch ein Gerät gebunden ist.
2. Neuen Token eintragen: am IGEL mit **Strg+Alt+F2**, Punkt **5**, oder am PC in `lea.conf`.
3. Neu starten. Das alte Browserprofil wird verworfen, die Anmeldung erfolgt automatisch.

---

## 8. Wartung

Vor jeder Wartung die geschaltete Steckdose überbrücken, sonst schaltet der Bewegungsmelder mitten in der Arbeit ab.

**Wartungsmenü:** USB-Tastatur anstecken, **Strg+Alt+F2**. Zurück zum Infoscreen mit **Strg+Alt+F1**. Wer eine Tastatur anstecken kann, hat dort volle Rechte. Mit `WARTUNG=nein` in `lea.conf` schalten Sie das Menü ab.

**Befehle auf der Eingabezeile (Punkt s):**

| Befehl | Wirkung |
|---|---|
| `lea-info` | CPU, RAM, BIOS-Version, Startmodus, Grafiktreiber, Ausgänge, Monitore, Bildmodus, Startzeiten |
| `lea-info --edid` | speichert zusätzlich die EDID beider Monitore |
| `lea-update` | System und Chromium aktualisieren |
| `journalctl -b` | Protokoll des aktuellen Starts (enthält nie den Token) |

**Fernzugriff per SSH** ist ausgeschaltet. So schalten Sie ihn ein:

```ini
SSH=ja
SSH_SCHLUESSEL=ssh-ed25519 AAAA… name
```

Eine Anmeldung mit Passwort gibt es nicht. Verbindung: `ssh root@<IP-Adresse>`.

**Feste IP-Adresse:** `IP_ADRESSE`, `IP_GATEWAY` und `IP_DNS` in `lea.conf` ausfüllen. Leer bedeutet automatisch per DHCP.

---

## 9. Chromium und System aktualisieren

Das System ist schreibgeschützt und aktualisiert sich nicht von selbst. Empfehlung: alle ein bis drei Monate.

1. Auf GitHub den Workflow erneut starten. Er holt die neuesten Debian-Sicherheitsupdates samt Chromium und testet das Ergebnis.
2. Am IGEL im Wartungsmenü Punkt **8** wählen (lädt aus dem Internet). Alternativ `lea-update.tar` auf einen USB-Stick kopieren und Punkt **9** wählen.
3. Neu starten.

Token, Profil und Einstellungen bleiben erhalten. Das Update landet auf einem zweiten Systemplatz. Startet es nicht, läuft nach dem nächsten Aus- und Einschalten wieder das alte System. Aus dem Internet klappt das nur mit einem öffentlichen Repository.

---

## 10. Fehlersuche

### Ein Monitor bleibt schwarz

Der Reihe nach vorgehen:

1. **Eingang prüfen.** Steht der Monitor fest auf HDMI?
2. **`lea-info` aufrufen** und die Zeile des Ausgangs ansehen:

   | Anzeige | Bedeutung | Nächster Schritt |
   |---|---|---|
   | `disconnected` | Der IGEL erkennt keinen Monitor | Schritt 3 |
   | `connected`, „keine EDID lesbar“ | Erkannt, aber keine Daten vom Monitor | Kabel oder Adapter tauschen, danach Schritt 4 |
   | `connected` mit Modellname | Der IGEL sendet ein Bild | Kabel, Eingang und Monitor prüfen |

3. **Kreuztausch.** Beide HDMI-Stecker an den Monitoren vertauschen. Wandert der Fehler mit dem Kabel, liegt es an Kabel, Adapter oder IGEL-Anschluss. Bleibt er beim selben Monitor, liegt es am Monitor.
4. **Erscheint der Monitor nur manchmal** oder erst nach einer Weile: Der IGEL fragt fehlende Monitore laufend neu ab, das Bild kommt dann von selbst dazu. Dauert das zu lange, die **Rückfallstufe** einschalten:
   1. Einmal starten, solange beide Monitore ein Bild zeigen. Dabei wird die EDID beider Monitore automatisch gespeichert.
   2. In `lea.conf` `MONITORE_ERZWINGEN=ja` setzen (oder Wartungsmenü, Punkt 4).
   3. Neu starten. Der IGEL startet dabei einmal zusätzlich neu.
5. **Bleibt mit der Rückfallstufe der DisplayPort-Monitor schwarz:** Vermutlich ist das DP-auf-HDMI-Kabel „aktiv“ gebaut. Der Treiber kann erzwungene Ausgänge vermutlich nur mit passiven Kabeln richtig ansteuern. Ein passives Kabel (Dual-Mode, DP++) verwenden oder die Rückfallstufe wieder ausschalten.
6. **Letzter Versuch:** `GRAFIKTREIBER=amdgpu` in `lea.conf`. Damit läuft der andere AMD-Treiber. Danach mit `lea-info` prüfen, wie die Ausgänge heißen.

Heißen die Ausgänge anders als erwartet, tragen Sie die Namen aus `lea-info` in `AUSGANG_DP` und `AUSGANG_DVI` ein.

### Weitere Meldungen

| Bild | Ursache und Abhilfe |
|---|---|
| Uhr und „Infoscreen wird geladen“ bleibt stehen | Netzwerk oder LEA-Server nicht erreichbar. Netzwerkkabel prüfen, dann `lea-info`, Abschnitt Netzwerk. Es geht von selbst weiter |
| „Infoscreen bereits geöffnet“ | Im LEA-Portal **Gerät abmelden**, dann IGEL neu starten |
| „Der Token ist ungültig.“ | Token im Portal neu kopieren und eintragen (Abschnitt 7) |
| „Im Portal abgemeldet“ | Tastatur anstecken, mit **Tab** auf „Infoscreen hier wieder anmelden“ gehen, **Eingabe** |
| „Kein Design hinterlegt“ | Im LEA-Portal dem Infoscreen ein Design zuweisen |
| IGEL startet nicht mit der Steckdose | BIOS-Option aus Abschnitt 4 |
| „kein lesbares System gefunden“ | SSD neu flashen. Bleibt der Fehler, ist die SSD vermutlich defekt |
| Darstellung zu klein oder zu groß | Skalierung im LEA-Portal ändern (75 bis 150 %) |
| Bild ruckelt, Browser startet öfter neu | RAM zu knapp. Mit `lea-info` prüfen, 4-GB-Modul einbauen (DDR3L SODIMM) |

---

## 11. Startzeit messen und verbessern

Ziel sind höchstens 25 Sekunden vom Kernelstart bis zum sichtbaren Infoscreen, angestrebt 15. **Am IGEL ist das noch nicht gemessen.** Werte aus QEMU sagen darüber nichts aus.

`lea-info` zeigt am Ende die Zeitstempel des aktuellen Starts. Die letzten 200 Starts stehen in `/daten/protokoll/bootzeiten.csv` (Wartungsmenü, Punkt 7).

| Zeitstempel | Bedeutung |
|---|---|
| `startsystem` | Kernel läuft, erstes Programm startet |
| `datentraeger` | SSD erkannt |
| `wurzel_bereit` | System eingebunden |
| `vorbereitung_fertig` | Einstellungen gelesen |
| `grafik_bereit`, `cage_start`, `cage_bereit` | Grafikkarte und Oberfläche |
| `browser_start`, `browser_antwortet` | Chromium |
| `beide_monitore_bereit` | beide Monitore richtig angeordnet |
| `infoscreen_sichtbar` | erste sichtbare Ausgabe der Infoscreen-Seite |

Die Zeit des BIOS kommt noch dazu. Messen Sie sie mit der Stoppuhr: Gesamtzeit minus `infoscreen_sichtbar`.

Stellschrauben, wenn es zu langsam ist:

1. BIOS: Netzwerkstart aus, Quick Boot ein, Legacy und UEFI vergleichen.
2. `VORLESEN=nein` in `lea.conf` testen. Das Vorablesen der Browserdateien hilft meist, kann bei sehr langsamer SSD aber bremsen.
3. Workflow mit Kompression `zstd` starten und vergleichen. zstd liest weniger von der SSD, braucht aber mehr Rechenzeit. Der Bericht im Release zeigt beide Werte.
4. RAM auf 4 GB erhöhen.
5. Variante 2 aus Abschnitt 6: IGEL durchlaufen lassen.

---

## 12. Testliste für das echte Gerät

Vor dem Test einmal `lea-info` aufrufen und das Ergebnis notieren.

| Nr. | Prüfung | Erwartet | Ergebnis |
|---|---|---|---|
| 1 | CPU laut `lea-info` | GX-412HC oder GX-424CC | |
| 2 | BIOS-Version und Startmodus | notieren | |
| 3 | Treiber und Ausgangsnamen | `radeon`, voraussichtlich `DP-1` und `DVI-I-1` | |
| 4 | Bild auf beiden Monitoren | je 1920x1080 bei 60,00 Hz | |
| 5 | Reihenfolge der Monitore | linke Bildhälfte links | |
| 6 | Einschalten bei Stromzufuhr | IGEL startet ohne Tastendruck | |
| 7 | 20 Kaltstarts, vorher je mindestens 30 Sekunden stromlos | 20-mal beide Monitore, keine neue Anmeldung | |
| 8 | Aufwachen aus dem Standby: Monitore einschlafen lassen, dann IGEL einschalten | beide Monitore wachen auf | |
| 9 | Ein Monitorkabel im Betrieb ziehen und wieder anstecken | Bild kommt zurück, Browser startet nicht neu | |
| 10 | Nur die Monitore stromlos machen, 1 Minute warten | Bild und Reihenfolge stimmen danach wieder | |
| 11 | Netzwerkkabel vor dem Start abziehen, nach 1 Minute anstecken | Warteseite, dann automatisch der Infoscreen | |
| 12 | Startzeit, 5-mal messen | `infoscreen_sichtbar` höchstens 25 s | |
| 13 | Gesamtzeit mit Stoppuhr | notieren | |
| 14 | `MONITORE_ERZWINGEN=ja` | beide Monitore zeigen ein Bild. Prüfen, auch wenn Sie es nicht brauchen | |
| 15 | Dauerlauf 24 Stunden | Infoscreen aktuell, Browser nicht neu gestartet (`journalctl -b`) | |
| 16 | `lea.conf` am PC öffnen | Zeile `TOKEN=` ist leer | |

---

## 13. Technik und Begründungen

### Aufbau

| Teil | Inhalt |
|---|---|
| Partition 1, FAT32 `LEA-CONFIG` | `lea.conf`, unter Windows sichtbar |
| Partition 2, FAT32 | GRUB für BIOS und UEFI, Kernel, Startsystem |
| Partition 3, ext4 | Token, Browserprofil samt Sicherung, Cache, Protokoll |
| Partitionen 5 und 6 | Systemplätze a und b, squashfs, schreibgeschützt |

Das Image hat 3.565.158.400 Byte.

### Entscheidungen

- **cage und Chromium:** cage 0.2.0 aus Debian 13 kann ein Fenster über alle Monitore spannen und beendet sich nicht mehr zwingend, wenn der letzte Monitor wegfällt. Frühere Versionen taten das. Eine messbar schnellere Alternative ist mir nicht bekannt, gemessen habe ich keine.
- **Eigenes Startsystem statt initramfs-tools:** Es lädt SSD, Grafik und Netzwerkkarte gleichzeitig und enthält nur die Firmware für Mullins und Realtek.
- **MBR statt GPT:** Manche ältere BIOS-Versionen starten im Legacy-Modus nicht von GPT. UEFI startet auch von MBR.
- **lz4 als Standard:** Es entpackt mit deutlich weniger Rechenzeit als zstd. Auf der langsamen CPU zählt das meist mehr als die kleinere Datenmenge. Ob das auf Ihrer SSD stimmt, zeigt nur der Vergleich am Gerät.
- **Grafikspeicher 128 MB:** Ein Bild mit 3840x1080 belegt rund 16 MB. Zwei Ausgänge mit je drei Bildpuffern brauchen rund 50 MB, die im reservierten Speicher liegen müssen. Texturen dürfen in den normalen RAM ausweichen. 128 MB lassen Reserve und nehmen dem System wenig weg. Bei Bildfehlern 256 MB wählen.
- **RAM:** Das LEA-Wiki nennt für den Raspberry Pi mindestens 4 GB. 2 GB liegen darunter. Komprimierter Auslagerungsspeicher (zram) fängt Spitzen ab, ersetzt aber kein größeres Modul.
- **Drucken ist abgeschaltet**, damit kein Druckfenster das Bild verdeckt.

### Verhalten bei Stromausfall

- Das System liegt auf schreibgeschützten Partitionen. Änderungen landen im RAM.
- Ist die Datenpartition beschädigt, wird sie beim Start repariert und nur im äußersten Fall neu angelegt.
- Ist das Browserprofil beschädigt oder die Anmeldung verloren, wird die Sicherung zurückgespielt. Erst wenn das nicht hilft, meldet sich das Gerät mit dem gespeicherten Token neu an.

### Alle Einträge in `lea.conf`

| Eintrag | Werte | Standard |
|---|---|---|
| `BASIS_URL` | Adresse aus dem LEA-Portal | leer |
| `TOKEN` | wird beim ersten Start verschoben | leer |
| `MONITOR_LINKS` | `DP` oder `DVI` | `DP` |
| `MONITORE_ERZWINGEN` | `ja` oder `nein` | `nein` |
| `IP_ADRESSE`, `IP_GATEWAY`, `IP_DNS` | zum Beispiel `192.168.1.50/24` | leer (DHCP) |
| `WARTUNG` | `ja` oder `nein` | `ja` |
| `SSH`, `SSH_SCHLUESSEL` | `ja` und öffentlicher Schlüssel | `nein` |
| `AUSGANG_DP`, `AUSGANG_DVI` | Ausgangsnamen aus `lea-info` | automatisch |
| `GRAFIKTREIBER` | `radeon` oder `amdgpu` | `radeon` |
| `ZEITSERVER` | Name oder Adresse | öffentliche Zeitserver |
| `VORLESEN` | `ja` oder `nein` | `ja` |

Zusätzliche Chromium-Schalter können in `/daten/lea/browser-optionen` stehen, einer pro Zeile.

### Selbst testen

| Befehl | Prüft |
|---|---|
| `python3 tests/teile_test.py` | Einzelteile, ohne Image und Browser |
| `python3 tests/browser_test.py 20` | Anmeldung, Profil und 20 Stromausfälle mit echtem Chrome (root, Xvfb, Benutzer `kiosk`) |
| `python3 tests/qemu_tests.py …` | das fertige Image, läuft im Workflow |

### Quellen

- [LEA-Wiki: Bildschirm im Feuerwehrhaus einrichten](https://wiki.feuerwehr.gv.at/lea/bildschirm-im-feuerwehrhaus-einrichten-31822002.html)
- [LEA-Wiki: Konfiguration im LEA-Portal](https://wiki.feuerwehr.gv.at/lea/konfiguration-im-lea-portal-31821995.html)
- [IGEL M340C, BIOS-Beschreibung](https://www.parkytowers.me.uk/thin/Igel/ud/ud3/M340C/firmware.shtml)
- [cage, Versionshinweise](https://github.com/cage-kiosk/cage/releases)
