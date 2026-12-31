# Gemeinsame Pfade und Funktionen (POSIX-Shell)
PATH=/usr/sbin:/usr/bin:/sbin:/bin
LEA_LIB=${LEA_LIB:-/usr/lib/lea}
LEA_RUN=${LEA_RUN:-/run/lea}
LEA_DATEN=${LEA_DATEN:-/daten}
LEA_ZUSTAND=$LEA_DATEN/lea
LEA_PROFIL=$LEA_DATEN/profil
LEA_FAT=$LEA_RUN/fat
LEA_BOOT=$LEA_RUN/boot
KIOSK=${KIOSK:-kiosk}
DEBUG_PORT=${DEBUG_PORT:-9222}
. "$LEA_LIB/konfig.sh"
. "${LEA_GERAET:-/etc/lea/geraet.env}"

melde() { printf '%s\n' "$*"; }

laufzeit() { read -r _up _ </proc/uptime; printf '%s' "$_up"; }

phase() { # Zeitstempel in Sekunden seit Kernelstart
    printf '%s %s\n' "${2:-$(laufzeit)}" "$1" >>"$LEA_RUN/bootzeiten" 2>/dev/null || :
}

# Schreibt Standardeingabe so, dass nach einem Stromausfall alter oder neuer Inhalt da ist
sicher_schreiben() { # $1 Ziel, $2 Rechte, $3 Besitzer
    _t="$1.neu.$$"
    (umask 077; cat >"$_t") || return 1
    chmod "${2:-0600}" "$_t"
    [ -z "${3:-}" ] || chown "$3" "$_t"
    sync "$_t" 2>/dev/null || sync
    mv -f "$_t" "$1"
    sync "$(dirname "$1")" 2>/dev/null || sync
}

systemplatz() { # a oder b, laut Kernelparameter
    read -r _z <"${LEA_CMDLINE:-/proc/cmdline}"
    case " $_z " in *" lea.slot=b "*) printf b ;; *) printf a ;; esac
}

partition() { # $1 = Nummer -> /dev/...
    read -r _d <"$LEA_RUN/datentraeger"
    case $_d in *[0-9]) printf '/dev/%sp%s' "$_d" "$1" ;; *) printf '/dev/%s%s' "$_d" "$1" ;; esac
}

fat_ein() { mkdir -p "$LEA_FAT"; mount -t vfat -o rw,umask=0077 "$(partition 1)" "$LEA_FAT"; }
fat_aus() { sync; umount "$LEA_FAT" 2>/dev/null || :; }
boot_ein() { mkdir -p "$LEA_BOOT"; mount -t vfat -o rw,umask=0077 "$(partition 2)" "$LEA_BOOT"; }
boot_aus() { sync; umount "$LEA_BOOT" 2>/dev/null || :; }

einstellungen() { [ -r "$LEA_RUN/einstellungen.sh" ] && . "$LEA_RUN/einstellungen.sh"; }

# Ersetzt einen Text in einer Datei an Ort und Stelle durch gleich viele Leerzeichen.
# So bleibt er auch nicht in freien Bloecken der FAT32-Partition zurueck.
text_ausloeschen() { # $1 Datei, $2 Text
    [ -n "$2" ] && [ -f "$1" ] || return 0
    _groesse=$(stat -c %s "$1")
    _neu=$LEA_RUN/bereinigt.$$
    (
        umask 077
        LC_ALL=C LEA_T="$2" awk '
            BEGIN { t = ENVIRON["LEA_T"]; n = length(t); leer = sprintf("%" n "s", "") }
            { z = $0
              while ((p = index(z, t)) > 0) z = substr(z, 1, p - 1) leer substr(z, p + n)
              print z }' "$1" >"$_neu"
        # UTF-16 oder andere Sonderfaelle: in einfachen Text umwandeln
        if LC_ALL=C tr -d '\000' <"$_neu" | grep -qF -e "$2"; then
            LC_ALL=C tr -d '\000\376\377' <"$1" | LC_ALL=C LEA_T="$2" awk '
                BEGIN { t = ENVIRON["LEA_T"]; n = length(t); leer = sprintf("%" n "s", "") }
                { z = $0
                  while ((p = index(z, t)) > 0) z = substr(z, 1, p - 1) leer substr(z, p + n)
                  print z }' >"$_neu"
        fi
        # Auf die alte Laenge bringen: kuerzen oder mit Leerzeichen auffuellen
        _ist=$(stat -c %s "$_neu")
        if [ "$_ist" -lt "$_groesse" ]; then
            head -c $((_groesse - _ist)) /dev/zero | tr '\000' ' ' >>"$_neu"
        elif [ "$_ist" -gt "$_groesse" ]; then
            truncate -s "$_groesse" "$_neu"
        fi
    )
    dd if="$_neu" of="$1" bs=4096 conv=notrunc,fsync 2>/dev/null
    rm -f "$_neu"
}
