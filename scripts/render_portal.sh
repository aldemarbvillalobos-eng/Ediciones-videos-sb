#!/usr/bin/env bash
# Montaje de videos del portal con el estilo v1 aprobado (una pasada de FFmpeg):
#   intro Sensation (3,5 s) → fundido 0,6 s → grabación completa con el logo SB (pista ai/cache/<slug>/logo_track.mov)
#   y audio mejorado (ai/cache/<slug>/audio_mejorado.wav) → fundido 0,6 s → cierre Sensation.
# El primer fotograma se congela 0,6 s bajo el fundido y la voz arranca al terminar la intro (nunca se corta la primera palabra).
# Conserva el tamaño y los fps del original (la intro y el cierre, hechos a 30 fps, se duplican si hace falta).
# Uso: scripts/render_portal.sh <slug> <original.mp4>   (necesita public/procesados/<slug>/intro_sb.mp4)
set -euo pipefail
SLUG="$1"; IN="$2"
P=public/procesados/$SLUG; W=ai/cache/$SLUG
OUTRO=public/procesados/introduccion-al-portal-sb/cierre_sb.mp4
FPS=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$IN")
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
read OFF2 TOTAL AFO < <(python3 -c "d=$DUR; print(f'{2.9+d:.4f} {2.9+d+4.6:.4f} {d-0.9:.3f}')")
ffmpeg -hide_banner -loglevel error -y -i $P/intro_sb.mp4 -i "$IN" -i $W/logo_track.mov -i $OUTRO -i $W/audio_mejorado.wav \
 -filter_complex "[0:v]fps=$FPS,format=yuv420p,settb=AVTB[intro];[3:v]fps=$FPS,format=yuv420p,settb=AVTB[outro];[1:v]setpts=PTS-STARTPTS[m];[2:v]setpts=PTS-STARTPTS[lg];[m][lg]overlay=1590:22:format=auto:eof_action=pass,tpad=start_duration=0.6:start_mode=clone,format=yuv420p,settb=AVTB[mw];[intro][mw]xfade=transition=fade:duration=0.6:offset=2.9[iv];[iv][outro]xfade=transition=fade:duration=0.6:offset=$OFF2[v];[4:a]afade=t=out:st=$AFO:d=0.9,adelay=3500|3500,apad[a]" \
 -map "[v]" -map "[a]" -t $TOTAL -c:v libx264 -crf 17 -preset medium -tune stillimage -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
 -c:a aac -b:a 256k -movflags +faststart salida/$SLUG.mp4
echo "FIN salida/$SLUG.mp4"
