#!/usr/bin/env bash
# Sustituye solo el audio de salida/<slug>.mp4 (video copiado sin recodificar) con ai/cache/<slug>/audio_mejorado.wav,
# con el mismo retardo y fundido que scripts/render_portal.sh. Uso: scripts/remux_audio_portal.sh <slug> <original.mp4>
set -euo pipefail
SLUG="$1"; IN="$2"; OUT=salida/$SLUG.mp4
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
read TOTAL AFO < <(python3 -c "d=$DUR; print(f'{2.9+d+4.6:.4f} {d-0.9:.3f}')")
ffmpeg -hide_banner -loglevel error -y -i $OUT -i ai/cache/$SLUG/audio_mejorado.wav -map 0:v -map 1:a -c:v copy \
 -af "afade=t=out:st=$AFO:d=0.9,adelay=3500|3500,apad" -t $TOTAL -c:a aac -b:a 256k -movflags +faststart salida/$SLUG.tmp.mp4
mv salida/$SLUG.tmp.mp4 $OUT; echo "audio sustituido en $OUT"
