#!/bin/bash
# Vergleicht lz4 und zstd an den Dateien, die beim Start wirklich gelesen werden.
# Gemessen wird die Rechenzeit zum Entpacken auf einem Kern dieses Rechners. Das
# Verhaeltnis der beiden Werte ist uebertragbar, der Absolutwert nicht: die CPU des
# M340C ist deutlich langsamer.
set -euo pipefail
W=$1
BERICHT=$2
T=$(mktemp -d /tmp/lea-vergleich.XXXXXX)
trap 'umount "$T/ram" 2>/dev/null || :' EXIT
mkdir "$T/ram"
mount -t tmpfs -o size=3g ram "$T/ram"
mkdir "$T/ram/auswahl"
while read -r f; do cp --parents "$W$f" "$T/ram/auswahl/" 2>/dev/null || :; done <"$W/usr/share/lea/vorlesen.liste"
roh=$(du -sb "$T/ram/auswahl" | cut -f1)
{
    echo "Beim Start vorab gelesen: $((roh / 1048576)) MB unkomprimiert."
    echo
    echo "| Verfahren | Groesse | Rechenzeit auf 1 Kern (dieser Rechner) |"
    echo "|---|---|---|"
} >"$BERICHT"
for v in lz4 zstd; do
    if [ "$v" = lz4 ]; then o=(-Xhc); else o=(-Xcompression-level 15); fi
    mksquashfs "$T/ram/auswahl" "$T/ram/$v.sq" -comp "$v" "${o[@]}" -b 131072 -noappend -no-progress -quiet >/dev/null
    g=$(stat -c %s "$T/ram/$v.sq")
    summe=0
    for n in 1 2 3; do
        TIMEFORMAT='%U'
        t=$( { time unsquashfs -processors 1 -no-progress -quiet -d "$T/ram/aus-$v-$n" "$T/ram/$v.sq" >/dev/null 2>&1; } 2>&1 | tail -n 1)
        find "$T/ram/aus-$v-$n" -delete
        summe=$(awk -v a="$summe" -v b="$t" 'BEGIN { print a + b }')
    done
    echo "| $v | $((g / 1048576)) MB | $(awk -v s="$summe" 'BEGIN { printf "%.2f s", s / 3 }') |" >>"$BERICHT"
done
cat "$BERICHT"
