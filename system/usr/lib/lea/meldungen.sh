# Verstaendliche Meldungen fuer Bildschirm und Konsole. Einzige Quelle aller Texte.
# meldung CODE setzt M_TITEL und M_SCHRITTE (ein Schritt je Zeile).
# Die Texte nennen nie Token oder Basis-URL, weil der Bildschirm oeffentlich haengt.
meldung() {
    M_NEUVERSUCH=0
    case $1 in
        kabel)
            M_TITEL="Keine Netzwerkverbindung: Kabel fehlt"
            M_SCHRITTE="Netzwerkkabel am IGEL und am Router oder Switch prüfen.
Leuchten die kleinen Lampen an der Netzwerkbuchse nicht, ein anderes Kabel versuchen.
Der Infoscreen startet von selbst, sobald die Verbindung da ist." ;;
        ip)
            M_TITEL="Keine Netzwerkverbindung: Router antwortet nicht"
            M_SCHRITTE="Das Kabel ist erkannt, aber der IGEL hat keine IP-Adresse bekommen.
Router einschalten oder neu starten.
Vergibt Ihr Netzwerk keine Adressen automatisch, in lea.conf eine feste IP-Adresse eintragen." ;;
        internet)
            M_TITEL="Keine Internetverbindung"
            M_SCHRITTE="Das Netzwerk im Haus funktioniert, aber es gibt keine Verbindung ins Internet.
Router und Internetanschluss prüfen.
Der Infoscreen startet von selbst, sobald die Verbindung da ist." ;;
        name)
            M_TITEL="Falsche Adresse: Server nicht gefunden"
            M_SCHRITTE="Die Internetverbindung funktioniert, aber den eingetragenen Server gibt es nicht.
Im LEA-Portal die Basis-URL des Infoscreens neu kopieren.
Eintragen: Tastatur anstecken, Strg+Alt+F2, Punkt 5. Oder am PC in lea.conf." ;;
        adresse)
            M_TITEL="Falsche Adresse: Infoscreen nicht gefunden"
            M_SCHRITTE="Der Server antwortet, kennt aber die eingetragene Adresse nicht.
Im LEA-Portal die Basis-URL des Infoscreens neu kopieren.
Eintragen: Tastatur anstecken, Strg+Alt+F2, Punkt 5. Oder am PC in lea.conf."
            M_NEUVERSUCH=120 ;;
        server)
            M_TITEL="Der LEA-Server ist zurzeit nicht erreichbar"
            M_SCHRITTE="Internet und Adresse funktionieren, aber der Server antwortet nicht richtig.
Meist hilft Warten. Der Infoscreen startet danach von selbst."
            M_NEUVERSUCH=30 ;;
        uhr)
            M_TITEL="Die Uhrzeit des Geräts stimmt nicht"
            M_SCHRITTE="Ohne richtige Uhrzeit ist keine sichere Verbindung möglich.
Die Uhr stellt sich über das Internet. Bitte einige Minuten warten.
Tritt das bei jedem Start auf, ist die BIOS-Batterie im IGEL leer." ;;
        belegt)
            M_TITEL="Infoscreen ist schon auf einem anderen Gerät geöffnet"
            M_SCHRITTE="Ein Infoscreen läuft immer nur auf einem Gerät.
Im LEA-Portal diesen Infoscreen öffnen und „Gerät abmelden“ wählen.
Danach nichts weiter tun: Dieser Bildschirm versucht es jede Minute neu."
            M_NEUVERSUCH=60 ;;
        ungueltig)
            M_TITEL="LEA hat den Token abgelehnt"
            M_SCHRITTE="Im LEA-Portal den Infoscreen öffnen, unter Gerät und Zugang den Token neu kopieren.
Eintragen: Tastatur anstecken, Strg+Alt+F2, Punkt 5. Oder am PC in lea.conf.
Auf Leerzeichen und fehlende Zeichen am Anfang und Ende achten."
            M_NEUVERSUCH=600 ;;
        *)
            M_TITEL= M_SCHRITTE= ;;
    esac
}

# Findet heraus, woran die Verbindung scheitert, und gibt einen CODE von oben oder "ok" aus.
netzdiagnose() { # $1 = Basis-URL
    _kabel=nein
    for _i in "${NETZ:-/sys/class/net}"/e*; do
        [ -r "$_i/carrier" ] || continue
        read -r _c <"$_i/carrier" 2>/dev/null || _c=0
        [ "$_c" != 1 ] || _kabel=ja
    done
    [ "$_kabel" = ja ] || { echo kabel; return; }
    [ -n "$(ip -o address show scope global 2>/dev/null)" ] || { echo ip; return; }
    _h=${1#*://}; _h=${_h%%/*}; _h=${_h%%:*}
    case $_h in
        *[!0-9.]*)
            if ! getent ahosts "$_h" >/dev/null 2>&1; then
                if getent ahosts deb.debian.org >/dev/null 2>&1 || getent ahosts ts1.univie.ac.at >/dev/null 2>&1
                then echo name; else echo internet; fi
                return
            fi ;;
    esac
    # Die Adresse geht ueber die Standardeingabe, damit sie nicht in der Prozessliste steht
    _http=$(printf 'url = "%s/login"\n' "$1" | curl -s -L -o /dev/null -w '%{http_code}' --max-time 10 -K - 2>/dev/null)
    _r=$?
    case $_r in
        0) ;;
        35|60) if [ -e /run/systemd/timesync/synchronized ]; then echo server; else echo uhr; fi; return ;;
        *) echo server; return ;;
    esac
    case $_http in
        404|410) echo adresse ;;
        5??|000) echo server ;;
        *) echo ok ;;
    esac
}
