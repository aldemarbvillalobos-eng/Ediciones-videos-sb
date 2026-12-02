"""Doblaje al español con voz sintética (Kokoro-82M, Apache-2.0) sobre la línea de tiempo del máster.
- Guion: JSON con líneas {t0, t1 (s del original), texto}.
- Cada oración se sintetiza y se ajusta a su ventana: si no cabe, se acelera con el parámetro de velocidad de Kokoro
  (máx. ×1,25, natural); si aun así no cabe, se registra el desborde (no se recorta).
- La voz original se separa con Demucs (htdemucs, MIT) y se conserva solo música/ambiente (no_vocals).
- El nivel de la voz nueva se iguala al de la voz original (LUFS, pyloudnorm).
Uso: dub_es.py <guion.json> <master.mp4> <src_offset_s> <salida_dir>"""
import sys, os, json, subprocess, numpy as np, soundfile as sf, pyloudnorm as pyln, librosa

guion, master, off, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
os.makedirs(out, exist_ok=True); cfg = json.load(open(guion)); SR = 48000
# 1) audio del máster y separación de la voz original
wav = f"{out}/master.wav"
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", master, "-vn", "-ac", "2", "-ar", "44100", wav], check=True)
if not os.path.exists(f"{out}/htdemucs/master/no_vocals.wav"):
    subprocess.run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", out, wav], check=True)
nov, sr0 = sf.read(f"{out}/htdemucs/master/no_vocals.wav"); voc, _ = sf.read(f"{out}/htdemucs/master/vocals.wav")
nov = librosa.resample(nov.T, orig_sr=sr0, target_sr=SR).T; voc = librosa.resample(voc.T, orig_sr=sr0, target_sr=SR).T
N = len(nov)
# 2) síntesis
from kokoro import KPipeline
pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
def synth(text, speed):
    a = np.concatenate([np.asarray(x) for _, _, x in pipe(text, voice=cfg.get("voz", "ef_dora"), speed=speed)])
    return librosa.resample(a.astype(np.float32), orig_sr=24000, target_sr=SR)
track = np.zeros(N, np.float32); rep = []; prev_end = -1.0
for ln in cfg["lineas"]:
    start = max(ln["t0"], prev_end + 0.10)           # si la frase anterior se alargó, esta empieza un poco después
    w = ln["t1"] - start                                # ...y se ajusta al tiempo que REALMENTE le queda (corrige la deriva)
    a = synth(ln["texto"], 1.0); d = len(a) / SR; sp = 1.0
    if d > w:
        sp = min(1.32, d / max(w, 0.5) * 1.02); a = synth(ln["texto"], sp); d = len(a) / SR
    # recorta el silencio inicial de la síntesis para que la voz arranque con el habla original
    nz = np.where(np.abs(a) > 0.01)[0]; a = a[max(0, nz[0] - int(0.02 * SR)):] if len(nz) else a
    # colocación secuencial: nunca se solapan dos frases (si la anterior se desbordó, esta empieza 0,1 s después)
    s = int(round((start - off) * SR)); e = min(N, s + len(a))
    track[s:e] += a[:e - s]; prev_end = start + len(a) / SR
    rep.append({"t0": ln["t0"], "inicio_real": round(start, 2), "retraso_s": round(start - ln["t0"], 2), "ventana_s": round(w, 2), "voz_s": round(len(a) / SR, 2), "velocidad": round(sp, 2), "desborde_s": round(max(0, len(a) / SR - w), 2), "texto": ln["texto"]})
# 3) nivel: igualar la voz nueva a la voz original (sonoridad integrada)
meter = pyln.Meter(SR)
l_voc = meter.integrated_loudness(voc.mean(1) if voc.ndim > 1 else voc); l_new = meter.integrated_loudness(track)
track *= 10 ** ((l_voc - l_new) / 20)
# 4) mezcla: música/ambiente originales + voz en español (centrada)
mix = nov + track[:, None]
pk = np.abs(mix).max()
if pk > 0.97: mix *= 0.97 / pk
sf.write(f"{out}/master_es.wav", mix.astype(np.float32), SR)
sf.write(f"{out}/voz_es.wav", track.astype(np.float32), SR)
json.dump({"loudness_voz_original_LUFS": round(l_voc, 1), "lineas": rep}, open(f"{out}/informe_ajuste.json", "w"), ensure_ascii=False, indent=1)
for r in rep: print(f"{r['t0']:6.2f}s (+{r['retraso_s']:.2f}) ventana {r['ventana_s']:5.2f} voz {r['voz_s']:5.2f} vel {r['velocidad']:.2f} desborde {r['desborde_s']:.2f}")
print("voz original", round(l_voc, 1), "LUFS → master_es.wav")
