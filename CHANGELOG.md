# Änderungen

Versionsnummern: Die erste Zahl steigt bei Änderungen, die eine neue Einrichtung verlangen, die zweite bei neuen Funktionen, die dritte bei Fehlerbehebungen.

## v1.1.1 – am IGEL M340C mit einem Monitor getestet

- Behoben: Das automatische Browser-Update brach in v1.0.0 und v1.1.0 immer ab, weil im Image ein Ordner fehlte. Diese Geräte brauchen einmal das Update per USB-Stick, danach aktualisiert sich der Browser selbst
- Behoben: Chromium fragte beim Start von sich aus bei Google nach Konten und Komponenten. Das ist abgestellt

## v1.1.0 – am IGEL M340C mit einem Monitor getestet

Aktualisieren per USB-Stick mit `lea-update.tar`. Anmeldung und Einstellungen bleiben erhalten.

- Neu: Cookie-Hinweise auf eingebetteten Webseiten werden automatisch bestätigt. Abschalten mit `COOKIES_AKZEPTIEREN=nein`, eigene Knopf-Beschriftung mit `COOKIE_KNOPF=`
- Behoben: Beim Start auf dem IGEL M340C scheiterte die Anzeige zweimal und brauchte beim dritten Mal elf Sekunden. Sie wartet jetzt, bis die Grafikkarte ganz bereit ist
- Behoben: Der nicht gewählte Grafiktreiber wird nicht mehr mitgeladen
- Behoben: Der DVI-Anschluss heißt am IGEL M340C `HDMI-A-1`. Die Rückfallstufe für Monitore kannte ihn nur unter einem anderen Namen
- Weniger Arbeit beim Start, kein örtlicher SSH-Zugang mehr, den systemd von sich aus anlegt
- Der Bericht nennt die Ursache, wenn die Anzeige beim Start hängt

## v1.0.0 – am IGEL M340C mit einem Monitor getestet

Erste Version für den IGEL M340C. Im Ersttest am 31.12.2026 erschien der Infoscreen 24,0 Sekunden nach dem Kernelstart.

- Startet ohne Menü direkt in den Infoscreen, mit einem oder zwei Full-HD-Monitoren
- Verträgt hartes Ausschalten, stellt ein beschädigtes Browserprofil selbst wieder her
- Einrichtung über die Datei `lea.conf` oder per Tastatur
- Verständliche Meldungen auf dem Bildschirm, wenn Netzwerk, Adresse oder Token nicht stimmen
- Chromium aktualisiert sich automatisch von den Debian-Servern
- System-Updates per USB-Stick ohne Ausbau der SSD
- `lea-info` und ein Bericht für Fehlermeldungen, beides ohne Token und Basis-URL
