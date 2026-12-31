# Feuerwehrinfoscreenkiosk

Macht aus einem gebrauchten IGEL M340C einen Bildschirm fürs Feuerwehrhaus: einschalten, und der LEA-Infoscreen erscheint auf einem oder zwei Monitoren. Kein Windows, keine Bedienung, hartes Ausschalten erlaubt.

> **Inoffizielles Gemeinschaftsprojekt ohne Gewährleistung.** Es stammt nicht vom Betreiber von LEA und nicht von einem Feuerwehrverband.
> **Der Bildschirm ist eine Zusatzanzeige und ersetzt keine Alarmierung.** Pager, Sirene und Telefon bleiben maßgeblich.

> **Stand:** v1.1.1 läuft am IGEL M340C mit einem Monitor. Der Infoscreen erscheint dort rund 10 bis 12 Sekunden nach dem Kernelstart, die Zeit des BIOS kommt dazu. Der Betrieb mit zwei Monitoren ist am echten Gerät noch nicht getestet. Welche Geräte geprüft sind, steht in [Abschnitt 12](#12-getestete-geräte).

## Inhalt

1. [Was Sie brauchen](#1-was-sie-brauchen)
2. [Herunterladen und auf die SSD schreiben](#2-herunterladen-und-auf-die-ssd-schreiben)
3. [Basis-URL und Token eintragen](#3-basis-url-und-token-eintragen)
4. [BIOS einstellen](#4-bios-einstellen)
5. [Anschließen und Monitore einstellen](#5-anschließen-und-monitore-einstellen)
6. [Erster Start](#6-erster-start)
7. [Strom: Bewegungsmelder oder Dauerbetrieb](#7-strom-bewegungsmelder-oder-dauerbetrieb)
8. [Monitore tauschen, Token wechseln](#8-monitore-tauschen-token-wechseln)
9. [Updates](#9-updates)
10. [Fehlersuche](#10-fehlersuche)
11. [Sicherheit und Datenschutz](#11-sicherheit-und-datenschutz)
12. [Getestete Geräte](#12-getestete-geräte)
13. [Fehler melden und Lizenz](#13-fehler-melden-und-lizenz)

---

## 1. Was Sie brauchen

| Teil | Worauf achten |
|---|---|
| IGEL M340C mit Netzteil | Gebraucht günstig zu bekommen. Die eingebaute SSD mit 4 GB genügt |
| 1 oder 2 Monitore | Full HD (1920x1080) mit HDMI, 60 Hz |
| DisplayPort-auf-HDMI-Kabel | Für den ersten Monitor. **Passives** Kabel, oft mit „DP++“ bezeichnet |
| DVI-auf-HDMI-Adapter und HDMI-Kabel | Für den zweiten Monitor. Digitaler Adapter (DVI-D), kein VGA-Adapter |
| Netzwerkkabel | WLAN wird nicht unterstützt |
| USB-SATA-Adapter | Zum Beschreiben der SSD am PC |
| USB-Stick, ab 2 GB, FAT32 oder exFAT | Für spätere Updates |
| USB-Tastatur | Für BIOS und Wartung |
| Empfohlen: 4 GB RAM (DDR3L SODIMM, 1,35 V) | Das Gerät hat oft nur 2 GB. Damit läuft es, 4 GB geben Reserve |
| Optional: Steckdose mit Bewegungsmelder | Siehe Abschnitt 7 |

Außerdem brauchen Sie einen angelegten Infoscreen im LEA-Portal mit **Basis-URL** und **Token**. Wie man ihn beantragt, steht im [LEA-Wiki](https://wiki.feuerwehr.gv.at/lea/lea-infoscreen-31821989.html).

---

## 2. Herunterladen und auf die SSD schreiben

> Alle Daten auf der SSD gehen verloren.

1. Auf der [Download-Seite](../../releases) die neueste Version ohne den Hinweis „Pre-release“ öffnen. Unter **Assets** die Datei `lea-kiosk.zip` herunterladen. **Nicht entpacken.**
   - Nicht „Source code (zip)“ nehmen. Das ist nur der Quelltext, und balenaEtcher meldet damit „Can't find a matching file in this zip archive“.
2. SSD aus dem IGEL ausbauen und mit dem USB-SATA-Adapter an den PC anstecken.
3. Das kostenlose Programm [balenaEtcher](https://etcher.balena.io) starten.
4. **Flash from file** wählen und `lea-kiosk.zip` öffnen.
5. **Select target** wählen und die SSD mit etwa 4 GB ankreuzen. Genau hinsehen, damit keine andere Festplatte überschrieben wird.
6. **Flash!** klicken und auch die Überprüfung am Ende abwarten.
7. SSD kurz abstecken und wieder anstecken.

Windows zeigt nun ein Laufwerk namens **LEA-CONFIG**. Fragt Windows, ob ein weiteres Laufwerk formatiert werden soll, wählen Sie immer **Abbrechen**.

---

## 3. Basis-URL und Token eintragen

1. Auf dem Laufwerk **LEA-CONFIG** die Datei `lea.conf` mit einem Doppelklick und dem Windows-Editor öffnen.
2. Diese zwei Zeilen ausfüllen, ohne Leerzeichen:
   - `BASIS_URL=` steht im LEA-Portal in der Kopfkarte des Infoscreens
   - `TOKEN=` steht im LEA-Portal unter **Infoscreen bearbeiten › Gerät › Zugang**
3. Speichern, Laufwerk auswerfen, SSD in den IGEL einbauen.

Alle anderen Zeilen können bleiben, wie sie sind. Die Datei erklärt jede Einstellung.

**Ohne PC:** Lassen Sie beide Zeilen leer und stecken Sie eine USB-Tastatur an den IGEL. Er fragt beim ersten Start danach und prüft Ihre Eingaben.

---

## 4. BIOS einstellen

Das ist einmal nötig, damit der IGEL mit der Steckdose startet und keine Zeit verliert.

Tastatur anstecken, einschalten und mehrmals **Entf** (Del) drücken. Erscheint ein Menü mit Symbolen, wählen Sie **SCU**. Die Bezeichnungen sind sinngemäß, sie unterscheiden sich je nach BIOS-Version.

| Einstellung | Wert | Warum |
|---|---|---|
| Verhalten nach Stromausfall (AC Power Loss, Power On after AC) | **Immer einschalten** | Sonst startet der IGEL nicht mit der Steckdose |
| Startreihenfolge | SSD zuerst | Kein Warten auf andere Laufwerke |
| Start über Netzwerk (PXE, Network Stack) | Aus | Spart oft mehrere Sekunden |
| Quick Boot oder Fast Boot | Ein | Kürzere Prüfung beim Einschalten |
| Secure Boot | Aus | Das System ist nicht signiert |
| Boot Type | Legacy oder UEFI, beides geht | Wenn Sie wollen: beides messen und das schnellere lassen |
| Grafikspeicher (UMA, Shared Memory) | 128 MB bei 2 GB RAM, 256 MB ab 4 GB | Genug für zwei Monitore |

Speichern Sie mit **F10**.

---

## 5. Anschließen und Monitore einstellen

| Monitor | Anschluss am IGEL | Verbindung |
|---|---|---|
| links | DisplayPort | DisplayPort-auf-HDMI-Kabel |
| rechts | DVI | DVI-auf-HDMI-Adapter und HDMI-Kabel |

Ein einzelner Monitor darf an beiden Anschlüssen hängen, Sie müssen dafür nichts einstellen.

Im Menü jedes Monitors, soweit vorhanden:

- Eingang fest auf **HDMI** stellen und die automatische Eingangssuche ausschalten
- Automatisches Ausschalten und Tiefschlaf abschalten
- Bildformat auf „Voll“ oder „1:1“, Overscan aus

**Im LEA-Portal:** Zwei Monitore bilden zusammen einen breiten Bildschirm mit 3840x1080 Punkten. Gestalten Sie den Infoscreen so, dass in der Mitte nichts Wichtiges steht. Dort sitzt der Rahmen der Monitore.

**Eingebettete Webseiten mit Cookie-Hinweis:** Das Gerät klickt solche Hinweise selbst weg und stimmt dabei **allen** Cookies zu. Wollen Sie das nicht, setzen Sie in `lea.conf` den Eintrag `COOKIES_AKZEPTIEREN` auf `nein`.

---

## 6. Erster Start

1. Netzwerkkabel anstecken und den IGEL **an einer normalen Steckdose** einschalten, noch nicht am Bewegungsmelder.
2. Der Infoscreen meldet sich mit dem Token an und erscheint.
3. **Zwei Minuten eingeschaltet lassen.** Erst dann ist die Anmeldung sicher gespeichert.
4. Danach dürfen Sie den Strom jederzeit abschalten.

Schalten Sie schon in den ersten Sekunden nach der Anmeldung ab, kann LEA „Infoscreen bereits geöffnet“ melden. Der Bildschirm erklärt dann, was zu tun ist.

Der Token verschwindet beim ersten Start aus der Datei `lea.conf`. Das ist Absicht.

---

## 7. Strom: Bewegungsmelder oder Dauerbetrieb

| | Variante A: IGEL am Bewegungsmelder | Variante B: IGEL läuft durch |
|---|---|---|
| Geschaltet wird | IGEL (und auf Wunsch die Monitore) | nur die Monitore |
| Bis zum Bild | Gerät muss starten | nur Aufwachen der Monitore |
| Strom im Leerlauf | keiner | geringer Dauerverbrauch des IGEL |

**Empfehlung: Variante B**, wenn der Infoscreen beim Einrücken sofort sichtbar sein soll. Das Startwarten entfällt dann ganz.

Bei Variante A stellen Sie den Bewegungsmelder auf eine lange Nachlaufzeit, zum Beispiel 30 Minuten. Dann verschwindet das Bild nicht mitten im Einsatz, und automatische Updates haben Zeit.

---

## 8. Monitore tauschen, Token wechseln

**Wartungsmenü öffnen:** USB-Tastatur anstecken und **Strg+Alt+F2** drücken. Zurück zum Infoscreen geht es mit **Strg+Alt+F1**.

| Aufgabe | Am IGEL | Am PC in `lea.conf` |
|---|---|---|
| Links und rechts vertauschen | Taste **3**, wirkt sofort | `MONITOR_LINKS` auf `DVI` ändern (oder zurück auf `DP`) |
| Neuer Token, neue Basis-URL | Taste **5** | beide Zeilen neu ausfüllen |

Läuft der Infoscreen noch auf einem anderen Gerät, im LEA-Portal zuerst **Gerät abmelden** wählen.

---

## 9. Updates

### Browser: automatisch

Der Browser (Chromium) bekommt oft Sicherheitsupdates. Das Gerät kümmert sich selbst darum:

- Es sieht höchstens einmal am Tag bei den Debian-Servern nach und lädt neue Versionen im Hintergrund.
- Es verwendet sie beim nächsten Einschalten. Läuft das Gerät durch, startet es dafür einmal zwischen 4 und 5 Uhr früh neu.
- Bewährt sich die neue Version nicht, läuft wieder die alte.

Fällt der Strom während des Ladens aus, macht das Gerät beim nächsten Mal weiter. Abschalten können Sie das mit `AUTO_UPDATE=nein`.

### System: per USB-Stick, etwa zweimal im Jahr

1. Von der [Download-Seite](../../releases) die Datei `lea-update.tar` herunterladen und auf einen USB-Stick kopieren.
2. Den IGEL an eine Steckdose ohne Bewegungsmelder anschließen und einschalten.
3. USB-Stick anstecken. Das Gerät prüft die Datei, spielt sie ein und zeigt den Fortschritt an.
4. Bei „USB-Stick jetzt abziehen“ den Stick abziehen. Das Gerät startet von selbst neu.

Eine Tastatur ist nicht nötig. Token, Anmeldung und Einstellungen bleiben erhalten. Bei einer beschädigten Datei oder einem Stromausfall läuft das bisherige System weiter.

---

## 10. Fehlersuche

### Das Gerät nennt die Ursache

Klappt die Verbindung nicht, steht nach kurzer Zeit in Klartext auf dem Bildschirm, was zu tun ist:

| Meldung | Bedeutung |
|---|---|
| Keine Netzwerkverbindung | Kabel, Router oder Internetanschluss prüfen |
| Falsche Adresse | Basis-URL aus dem LEA-Portal neu eintragen |
| LEA hat den Token abgelehnt | Token aus dem LEA-Portal neu eintragen |
| Infoscreen ist schon auf einem anderen Gerät geöffnet | Im LEA-Portal **Gerät abmelden**. Der Bildschirm meldet sich danach von selbst an |
| Die Uhrzeit des Geräts stimmt nicht | Einige Minuten warten. Bei jedem Start? Dann ist die BIOS-Batterie leer |

### Ein Monitor bleibt schwarz

Der Reihe nach vorgehen:

1. **Eingang prüfen.** Steht der Monitor fest auf HDMI?
2. **Eine Minute warten.** Der IGEL sucht einen fehlenden Monitor laufend und ergänzt das Bild von selbst.
3. **Stecker tauschen.** Vertauschen Sie die beiden HDMI-Stecker an den Monitoren.
   - Wandert der Fehler zum anderen Monitor? Dann liegt es am Kabel, am Adapter oder am Anschluss des IGEL.
   - Bleibt derselbe Monitor schwarz? Dann liegt es am Monitor.
4. **Im Wartungsmenü nachsehen** (Strg+Alt+F2, Taste **1**). Neben „Ausgang DP-1“ (DisplayPort) und „Ausgang HDMI-A-1“ (so heißt der DVI-Anschluss) steht:
   - `disconnected`: Der IGEL erkennt keinen Monitor. Kabel oder Adapter ersetzen.
   - `connected` mit Monitorname: Der IGEL sendet ein Bild. Monitor und Eingang prüfen.
   - `connected`, „keine EDID lesbar“: Meist ist der Adapter schuld.
5. **Der Monitor fehlt nur manchmal nach dem Einschalten?** Dann hilft oft die Rückfallstufe:
   1. Das Gerät einmal starten und warten, bis **beide** Monitore ein Bild zeigen.
   2. Im Wartungsmenü Taste **4** drücken.
   3. Neu starten (Taste **n**). Das Gerät startet dabei einmal zusätzlich.
6. **Bleibt danach der Monitor am DisplayPort schwarz**, die Rückfallstufe mit Taste **4** wieder ausschalten und ein passives DisplayPort-auf-HDMI-Kabel verwenden.

Mit nur einem Monitor lassen Sie die Rückfallstufe ausgeschaltet.

### Weitere Probleme

| Problem | Abhilfe |
|---|---|
| IGEL startet nicht mit der Steckdose | BIOS-Einstellung „nach Stromausfall einschalten“, Abschnitt 4 |
| Links und rechts vertauscht | Abschnitt 8 |
| Schrift zu klein oder zu groß | Skalierung im LEA-Portal ändern |
| „Im Portal abgemeldet“ | Tastatur anstecken, mit **Tab** zum Knopf „Infoscreen hier wieder anmelden“, dann **Eingabe** |
| Cookie-Hinweis bleibt stehen | In `lea.conf` bei `COOKIE_KNOPF=` die genaue Beschriftung des Knopfs eintragen, zum Beispiel `COOKIE_KNOPF=Alles klar, weiter` |
| Bild ruckelt oder Browser startet öfter neu | 4 GB RAM einbauen |
| „Kein lesbares System gefunden“ | SSD neu beschreiben (Abschnitt 2). Hilft das nicht, ist die SSD vermutlich defekt |

---

## 11. Sicherheit und Datenschutz

- **Token und Basis-URL sind wie ein Schlüssel.** Nie weitergeben, fotografieren oder ins Internet stellen.
- Der Token liegt auf der SSD im IGEL. Wer das Gerät mitnimmt, kann ihn auslesen. Dann im LEA-Portal **Gerät abmelden** und einen neuen Token verlangen.
- Wer eine Tastatur ansteckt, kommt ins Wartungsmenü. Mit `WARTUNG=nein` sperren Sie es, mit `USB_UPDATE=nein` die Updates per Stick.
- Es gibt kein Standardpasswort. Jedes Gerät erzeugt seine Schlüssel und seinen Netzwerknamen (`infoscreen-…`) beim ersten Start selbst.
- Von außen ist das Gerät nicht erreichbar. Fernzugriff gibt es nur, wenn Sie ihn in `lea.conf` mit einem eigenen Schlüssel freischalten.
- Das Gerät verbindet sich mit LEA, mit Webseiten, die Sie im Infoscreen einbetten, mit Debian (Updates) und mit Zeitservern. Es sendet keine Nutzungsdaten und nimmt keinen Kontakt zu diesem Projekt auf.

---

## 12. Getestete Geräte

✅ getestet und in Ordnung, ⚠️ läuft mit Einschränkung, ⬜ **noch nicht getestet**

| Gerät | Prozessor | RAM | BIOS | Stand |
|---|---|---|---|---|
| IGEL M340C | AMD GX-412HC | 2 GB | 3.4.13 (Legacy) | ⚠️ v1.1.1 läuft mit einem Monitor. Zwei Monitore ⬜ noch nicht getestet |
| IGEL M340C | AMD GX-412HC | 4 GB | – | ⬜ noch nicht getestet |
| IGEL M340C | AMD GX-424CC | – | – | ⬜ noch nicht getestet |

| Monitor | Anschluss | Stand |
|---|---|---|
| ASUS MB16AHVE | DisplayPort | ✅ 1920x1080 bei 60 Hz |
| ViewSonic VA3209-MH | HDMI über DisplayPort-Kabel | ⬜ noch nicht getestet |
| ViewSonic VA3209-MH | HDMI über DVI-Adapter | ⬜ noch nicht getestet |

| Kabel oder Adapter | Stand |
|---|---|
| DisplayPort auf HDMI, passiv | ⬜ noch nicht getestet |
| DisplayPort auf HDMI, aktiv | ⬜ noch nicht getestet |
| DVI-D auf HDMI | ⬜ noch nicht getestet |

Andere Geräte werden nicht unterstützt. Haben Sie eine Kombination ausprobiert? Eine kurze [Meldung](../../issues) hilft allen.

---

## 13. Fehler melden und Lizenz

1. Tastatur anstecken, **Strg+Alt+F2**, Taste **b**. Das Gerät schreibt einen Bericht auf den USB-Stick und auf LEA-CONFIG. Token, Basis-URL und Netzwerkadressen sind darin entfernt.
2. Eine [neue Meldung](../../issues/new/choose) öffnen und das Formular ausfüllen.

**Nie Token, Basis-URL oder Fotos mit Einsatzdaten veröffentlichen.** Die Meldungen kann jeder lesen.

Die eigenen Dateien dieses Projekts stehen unter der [MIT-Lizenz](LICENSE). Das Image enthält Debian-Pakete mit eigenen Lizenzen; Liste, Lizenztexte und Links zum Quellcode liegen jedem Release bei. Alle Marken- und Produktnamen gehören ihren Inhabern.

Selbst bauen oder mitentwickeln: [ENTWICKLUNG.md](ENTWICKLUNG.md). Was sich geändert hat: [CHANGELOG.md](CHANGELOG.md).
