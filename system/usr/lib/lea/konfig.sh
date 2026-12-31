# Liest lea.conf. Wird vom Hauptsystem (dash) und vom Startsystem (busybox ash) benutzt.
# Die Datei wird nie ausgefuehrt, sondern zeilenweise ausgewertet.

_kuerzen() { # entfernt Leerraum am Anfang und Ende, Ergebnis in _k
    _k=${1#"${1%%[![:space:]]*}"}
    _k=${_k%"${_k##*[![:space:]]}"}
}

ist_ja() {
    case $1 in ja|Ja|JA|j|J|yes|Yes|YES|1|true|on) return 0 ;; esac
    return 1
}

konfig_laden() { # $1 = Datei; setzt K_<NAME>, K_ANZAHL = Zahl der erkannten Eintraege
    K_BASIS_URL= K_TOKEN= K_MONITOR_LINKS= K_MONITORE_ERZWINGEN= K_IP_ADRESSE= K_IP_GATEWAY=
    K_IP_DNS= K_WARTUNG= K_SSH= K_SSH_SCHLUESSEL= K_AUSGANG_DP= K_AUSGANG_DVI=
    K_GRAFIKTREIBER= K_ZEITSERVER= K_VORLESEN= K_AUTO_UPDATE= K_USB_UPDATE=
    K_COOKIES_AKZEPTIEREN= K_COOKIE_KNOPF= K_ANZAHL=0
    [ -r "$1" ] || return 1
    # Wagenruecklauf (Windows), Nullbytes (UTF-16) und Byte-Order-Marken entfernen
    while IFS= read -r _z || [ -n "$_z" ]; do
        _kuerzen "$_z"; _z=$_k
        case $_z in ''|'#'*|';'*) continue ;; *=*) ;; *) continue ;; esac
        _kuerzen "${_z%%=*}"; _n=$_k
        _w=${_z#*=}
        case $_w in [[:space:]]*'#'*|*[[:space:]]'#'*) _w=${_w%%[[:space:]]#*} ;; esac
        _kuerzen "$_w"; _w=$_k
        case $_w in \"*\") _w=${_w#\"}; _w=${_w%\"} ;; \'*\') _w=${_w#\'}; _w=${_w%\'} ;; esac
        case $_n in
            BASIS_URL) K_BASIS_URL=$_w ;;
            TOKEN) K_TOKEN=$_w ;;
            MONITOR_LINKS) K_MONITOR_LINKS=$_w ;;
            MONITORE_ERZWINGEN) K_MONITORE_ERZWINGEN=$_w ;;
            IP_ADRESSE) K_IP_ADRESSE=$_w ;;
            IP_GATEWAY) K_IP_GATEWAY=$_w ;;
            IP_DNS) K_IP_DNS=$_w ;;
            WARTUNG) K_WARTUNG=$_w ;;
            SSH) K_SSH=$_w ;;
            SSH_SCHLUESSEL) K_SSH_SCHLUESSEL=$_w ;;
            AUSGANG_DP) K_AUSGANG_DP=$_w ;;
            AUSGANG_DVI) K_AUSGANG_DVI=$_w ;;
            GRAFIKTREIBER) K_GRAFIKTREIBER=$_w ;;
            ZEITSERVER) K_ZEITSERVER=$_w ;;
            VORLESEN) K_VORLESEN=$_w ;;
            AUTO_UPDATE) K_AUTO_UPDATE=$_w ;;
            USB_UPDATE) K_USB_UPDATE=$_w ;;
            COOKIES_AKZEPTIEREN) K_COOKIES_AKZEPTIEREN=$_w ;;
            COOKIE_KNOPF) K_COOKIE_KNOPF=$_w ;;
            *) continue ;;
        esac
        K_ANZAHL=$((K_ANZAHL + 1))
    done <<EOF
$(LC_ALL=C tr -d '\000\r\376\377\357\273\277' <"$1")
EOF
    return 0
}

# Prueft und vereinheitlicht die Werte. Meldungen enthalten nie den Token.
konfig_pruefen() {
    KONFIG_FEHLER=
    # Wer den ganzen Anmeldelink eintraegt, meint Basis-URL und Token zusammen
    case $K_BASIS_URL in
        */login'#token='*)
            [ -n "$K_TOKEN" ] || K_TOKEN=${K_BASIS_URL#*/login#token=}
            K_BASIS_URL=${K_BASIS_URL%%/login#token=*} ;;
    esac
    K_BASIS_URL=${K_BASIS_URL%/}
    K_BASIS_URL=${K_BASIS_URL%/login}
    K_BASIS_URL=${K_BASIS_URL%/}
    case $K_BASIS_URL in
        '') ;;
        *[!A-Za-z0-9._~:/?=\&%@+,-]*)
            K_BASIS_URL=; KONFIG_FEHLER="$KONFIG_FEHLER BASIS_URL enthält unerlaubte Zeichen;" ;;
        https://?*|http://?*) ;;
        *) K_BASIS_URL=; KONFIG_FEHLER="$KONFIG_FEHLER BASIS_URL muss mit https:// beginnen;" ;;
    esac
    case $K_TOKEN in
        *[!A-Za-z0-9._~+/=:%@-]*)
            K_TOKEN=; KONFIG_FEHLER="$KONFIG_FEHLER TOKEN enthält unerlaubte Zeichen;" ;;
    esac
    case $K_MONITOR_LINKS in
        [dD][vV][iI]) K_MONITOR_LINKS=DVI ;;
        ''|[dD][pP]) K_MONITOR_LINKS=DP ;;
        *) K_MONITOR_LINKS=DP; KONFIG_FEHLER="$KONFIG_FEHLER MONITOR_LINKS muss DP oder DVI sein;" ;;
    esac
    if ist_ja "$K_MONITORE_ERZWINGEN"; then K_MONITORE_ERZWINGEN=ja; else K_MONITORE_ERZWINGEN=nein; fi
    if ist_ja "$K_SSH"; then K_SSH=ja; else K_SSH=nein; fi
    if ist_ja "${K_WARTUNG:-ja}"; then K_WARTUNG=ja; else K_WARTUNG=nein; fi
    if ist_ja "${K_VORLESEN:-ja}"; then K_VORLESEN=ja; else K_VORLESEN=nein; fi
    if ist_ja "${K_AUTO_UPDATE:-ja}"; then K_AUTO_UPDATE=ja; else K_AUTO_UPDATE=nein; fi
    if ist_ja "${K_USB_UPDATE:-ja}"; then K_USB_UPDATE=ja; else K_USB_UPDATE=nein; fi
    if ist_ja "${K_COOKIES_AKZEPTIEREN:-ja}"; then K_COOKIES_AKZEPTIEREN=ja; else K_COOKIES_AKZEPTIEREN=nein; fi
    case $K_COOKIE_KNOPF in
        *[\'\"\\\<\>]*) K_COOKIE_KNOPF=; KONFIG_FEHLER="$KONFIG_FEHLER COOKIE_KNOPF enthält unerlaubte Zeichen;" ;;
    esac
    case $K_GRAFIKTREIBER in *[!a-z0-9_]*) K_GRAFIKTREIBER= ;; esac
    if [ "$K_GRAFIKTREIBER" != "${GRAFIK_ALTERNATIVE:-}" ] || [ -z "$K_GRAFIKTREIBER" ]; then
        K_GRAFIKTREIBER=${GRAFIK_STANDARD:-standard}
    fi
    case $K_AUSGANG_DP in *[!A-Za-z0-9-]*) K_AUSGANG_DP= ;; esac
    case $K_AUSGANG_DVI in *[!A-Za-z0-9-]*) K_AUSGANG_DVI= ;; esac
    case $K_IP_ADRESSE in
        '') ;;
        *[!0-9a-fA-F.:/]*) K_IP_ADRESSE=; KONFIG_FEHLER="$KONFIG_FEHLER IP_ADRESSE ungültig;" ;;
        */*) ;;
        *) K_IP_ADRESSE=$K_IP_ADRESSE/24 ;;
    esac
    case $K_IP_GATEWAY in *[!0-9a-fA-F.:]*) K_IP_GATEWAY=; KONFIG_FEHLER="$KONFIG_FEHLER IP_GATEWAY ungültig;" ;; esac
    case $K_IP_DNS in *[!0-9a-fA-F.:,\ ]*) K_IP_DNS=; KONFIG_FEHLER="$KONFIG_FEHLER IP_DNS ungültig;" ;; esac
    case $K_ZEITSERVER in *[!A-Za-z0-9.:\ -]*) K_ZEITSERVER= ;; esac
    case $K_SSH_SCHLUESSEL in
        '') ;;
        *[\'\"\\]*) K_SSH_SCHLUESSEL=; KONFIG_FEHLER="$KONFIG_FEHLER SSH_SCHLUESSEL enthält unerlaubte Zeichen;" ;;
        ssh-*|ecdsa-*|sk-*) ;;
        *) K_SSH_SCHLUESSEL=; KONFIG_FEHLER="$KONFIG_FEHLER SSH_SCHLUESSEL ist kein öffentlicher Schlüssel;" ;;
    esac
}
