# Gemeinsame Funktionen fuer beide Update-Wege. Geschrieben wird immer der freie
# Systemplatz. Das laufende System bleibt unberuehrt, bis das neue sich bewaehrt hat.
. "$LEA_LIB/gemeinsam.sh"
MERKER=$LEA_ZUSTAND/update-laeuft

platz_waehlen() { # setzt P_JETZT, P_NEU und P_ZIEL
    P_JETZT=$(systemplatz)
    if [ "$P_JETZT" = a ]; then P_NEU=b P_ZIEL=$(partition 6)
    else P_NEU=a P_ZIEL=$(partition 5); fi
}

# Solange ein Update schreibt, darf der freie Platz nicht starten
platz_sperren() { rm -f "$MERKER"; "$LEA_LIB/bootenv" setzen lea_probe= "lea_slot=$P_JETZT"; }

platz_freigeben() { # $1 = Bezeichnung; der neue Platz startet beim naechsten Mal zur Probe
    printf 'ziel=%s\nversuche=1\nname=%s\n' "$P_NEU" "$1" | sicher_schreiben "$MERKER" 0644
    "$LEA_LIB/bootenv" setzen "lea_probe=$P_NEU"
}

# Nach einem Stromausfall vor der Bestaetigung laeuft wieder das alte System. Das neue
# bekommt noch zwei Versuche, danach wird es verworfen.
probe_wiederholen() {
    [ -r "$MERKER" ] || return 0
    platz_waehlen
    z=$(sed -n 's/^ziel=//p' "$MERKER")
    n=$(sed -n 's/^versuche=//p' "$MERKER")
    name=$(sed -n 's/^name=//p' "$MERKER")
    [ "$z" != "$P_JETZT" ] || return 0
    if [ "${n:-1}" -ge 3 ]; then
        melde "Update \"$name\" hat sich in drei Starts nicht bewaehrt und wird verworfen"
        printf '%s\n' "$name" | sicher_schreiben "$LEA_ZUSTAND/update-gesperrt" 0644
        rm -f "$MERKER"
        "$LEA_LIB/bootenv" setzen lea_probe=
        return 0
    fi
    printf 'ziel=%s\nversuche=%s\nname=%s\n' "$z" "$((n + 1))" "$name" | sicher_schreiben "$MERKER" 0644
    "$LEA_LIB/bootenv" setzen "lea_probe=$z"
    melde "Update \"$name\" wird beim naechsten Start erneut versucht"
}
