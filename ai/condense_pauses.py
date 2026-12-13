"""Acorta las pausas largas de una grabación de pantalla SIN cortar acciones: la parte central de cada silencio se
acelera (la imagen avanza ×SPEED, así no hay saltos del cursor ni de la página) y el audio de esa parte se
reduce a la misma duración (es silencio). Se conservan MARGIN s de aire normal al principio y al final de cada pausa.

Uso: condense_pauses.py <video> <audio.wav 48k> <silences.txt> <salida_dir> [--logo track.mov X Y] [--speed 5] [--min 0.6]
Salida: master.mp4 (H.264 CRF 14 + AAC), map.json (tramos original→salida) y la función de remapeo para subtítulos."""
import sys, json, re, subprocess, argparse, numpy as np, soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument("video"); ap.add_argument("audio"); ap.add_argument("silences"); ap.add_argument("out")
ap.add_argument("--logo", nargs=3); ap.add_argument("--speed", type=float, default=5); ap.add_argument("--min", type=float, default=0.6)
ap.add_argument("--margin", type=float, default=0.18)
a = ap.parse_args()
info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                                  "stream=width,height,nb_read_packets,r_frame_rate", "-of", "json", a.video], capture_output=True, check=True).stdout)["streams"][0]
W, H, N = info["width"], info["height"], int(info["nb_read_packets"]); fps = eval(info["r_frame_rate"])
txt = open(a.silences).read()
st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", txt)]; en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", txt)]

# 1) plan por fotograma: paso 1 en tramos normales, paso SPEED en el centro de las pausas largas
keep = np.ones(N, bool); fast = []
for s, e in zip(st, en):
    if e - s < a.min: continue
    f0, f1 = int(np.ceil((s + a.margin) * fps)), int(np.floor((e - a.margin) * fps))
    if f1 - f0 < 6: continue
    idx = np.arange(f0, f1); keep[idx] = False; keep[idx[:: int(a.speed)]] = True; fast.append((f0, f1))
sel = np.where(keep)[0]
print(f"fotogramas {N} → {len(sel)} ({N/fps:.1f} s → {len(sel)/fps:.1f} s), pausas aceleradas: {len(fast)}", flush=True)

# 2) audio: tramos normales íntegros; en cada pausa acelerada, silencio contiguo de la duración nueva (fundidos de 10 ms)
au, sr = sf.read(a.audio, always_2d=True); spf = sr / fps; xf = int(0.01 * sr)
pieces = []; cur = 0
for f0, f1 in fast:
    pieces.append(au[int(cur * spf):int(f0 * spf)])
    nout = len(range(f0, f1, int(a.speed)))
    seg = au[int(f0 * spf):int(f0 * spf) + int(round(nout * spf))].copy()
    seg[-xf:] *= np.linspace(1, 0, xf)[:, None]
    pieces.append(seg); cur = f1
pieces.append(au[int(cur * spf):int(N * spf)])
out_a = np.concatenate(pieces)
sf.write(f"{a.out}/master_audio.wav", out_a, sr, subtype="PCM_16")

# 3) mapa original→salida (para subtítulos y capítulos)
seg_map = []; o = 0; cur = 0
for f0, f1 in fast:
    seg_map.append({"src": [cur / fps, f0 / fps], "out": [o / fps, (o + f0 - cur) / fps], "speed": 1}); o += f0 - cur
    nout = len(range(f0, f1, int(a.speed)))
    seg_map.append({"src": [f0 / fps, f1 / fps], "out": [o / fps, (o + nout) / fps], "speed": a.speed}); o += nout; cur = f1
seg_map.append({"src": [cur / fps, N / fps], "out": [o / fps, (o + N - cur) / fps], "speed": 1})
json.dump({"fps": fps, "frames_in": N, "frames_out": int(len(sel)), "tramos": seg_map}, open(f"{a.out}/map.json", "w"), indent=0)

# 4) video: decodificación (con logo si se pide) → selección de fotogramas → codificación
vf_in = ["-i", a.video]; fc = "[0:v]setpts=PTS-STARTPTS,format=yuv420p[v]"
if a.logo:
    vf_in += ["-i", a.logo[0]]; fc = f"[0:v]setpts=PTS-STARTPTS[m];[1:v]setpts=PTS-STARTPTS[l];[m][l]overlay={a.logo[1]}:{a.logo[2]}:format=auto:eof_action=pass,format=yuv420p[v]"
dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", *vf_in, "-filter_complex", fc, "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                        "-i", f"{a.out}/master_audio.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", f"{a.out}/master.mp4"], stdin=subprocess.PIPE)
fs = W * H * 3 // 2; i = 0
while True:
    buf = dec.stdout.read(fs)
    if len(buf) < fs: break
    if i < N and keep[i]: enc.stdin.write(buf)
    i += 1
    if i % 3000 == 0: print("fotograma", i, flush=True)
enc.stdin.close(); enc.wait(); dec.wait()
print("listo", f"{a.out}/master.mp4")
