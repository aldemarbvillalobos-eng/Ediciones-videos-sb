#!/usr/bin/env bash
# Audio de los videos del portal (estilo v1): DeepFilterNet3 ya aplicado → EQ de voz, de-esser, compresión → −16 LUFS (estéreo) con limitador.
# Uso: scripts/audio_portal.sh <slug>   (lee ai/cache/<slug>/df/orig48_DeepFilterNet3.wav → ai/cache/<slug>/audio_mejorado.wav)
set -euo pipefail
W=ai/cache/$1; IN=$W/df/orig48_DeepFilterNet3.wav
CH="highpass=f=75,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.4:g=2,highshelf=f=6000:g=2,deesser=i=0.3,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=180:makeup=2"
ffmpeg -hide_banner -loglevel error -y -i $IN -af "$CH" -c:a pcm_f32le $W/chain.wav
I=$(ffmpeg -hide_banner -i $W/chain.wav -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | grep -oE '[-0-9.]+' | head -1)
G=$(python3 -c "print(round(-19-($I),2))")   # mono → estéreo duplicado suma +3 LU: objetivo −19 en mono = −16 en estéreo
ffmpeg -hide_banner -loglevel error -y -i $W/chain.wav -af "volume=${G}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled,pan=stereo|c0=c0|c1=c0" -c:a pcm_s16le $W/audio_mejorado.wav
rm -f $W/chain.wav
ffmpeg -hide_banner -i $W/audio_mejorado.wav -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak):"
