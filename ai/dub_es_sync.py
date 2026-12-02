"""Doblaje al español SINCRONIZADO con el habla original (la boca de la presentadora).
Sin tocar la imagen: la voz en español se reparte y se ajusta en el tiempo para que suene exactamente
mientras la presentadora habla y calle cuando ella hace pausa (boca cerrada).

1) Tramos de habla original: energía de la pista de voz separada por Demucs (vocals.wav), umbral −22 dB
   respecto al nivel de habla y pausas de ≥0,18 s → ai/cache/<dir>/habla_original.json.
2) Cada oración del guion se sintetiza entera (Kokoro-82M, entonación natural) a la velocidad que mejor
   iguala la duración total de habla original de su ventana.
3) La síntesis se corta en tantas piezas como tramos de habla tenga la ventana, en pausas o valles de energía
   lo más cerca posible de la proporción del original.
4) Cada pieza se estira o comprime (Rubber Band, conserva el tono) a la duración exacta de su tramo y se coloca
   en su inicio: arranques y pausas coinciden con los de la boca.
Uso: dub_es_sync.py <guion.json> <dir_cache_con_htdemucs> <src_offset_s>"""
import sys, os, json, subprocess, tempfile, numpy as np, soundfile as sf, pyloudnorm as pyln, librosa

guion, out, off = sys.argv[1], sys.argv[2], float(sys.argv[3])
cfg = json.load(open(guion)); SR = 48000; TSR = 24000
nov, sr0 = sf.read(f"{out}/htdemucs/master/no_vocals.wav"); voc, _ = sf.read(f"{out}/htdemucs/master/vocals.wav")
vm = voc.mean(1)

# --- 1) tramos de habla original
hop = int(0.01 * sr0); win = int(0.03 * sr0)
e = np.sqrt(np.convolve(vm ** 2, np.ones(win) / win, "same"))[::hop]
db = 20 * np.log10(e + 1e-9); on = db > np.percentile(db[db > -60], 90) - 22
d = np.diff(np.r_[0, on.astype(int), 0]); st, en = np.where(d == 1)[0] * 0.01, np.where(d == -1)[0] * 0.01
runs = []
for a, b in zip(st, en):
    if runs and a - runs[-1][1] < 0.18: runs[-1][1] = b
    else: runs.append([a, b])
runs = [[a + off, b + off] for a, b in runs if b - a > 0.10]
json.dump(runs, open(f"{out}/habla_original.json", "w"))

nov = librosa.resample(nov.T, orig_sr=sr0, target_sr=SR).T; N = len(nov)
l_voc = pyln.Meter(sr0).integrated_loudness(vm)

from kokoro import KPipeline
pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
def synth(text, speed):
    return np.concatenate([np.asarray(x) for _, _, x in pipe(text, voice=cfg.get("voz", "ef_dora"), speed=speed)]).astype(np.float32)

def env_db(a):
    h = int(0.01 * TSR); w = int(0.02 * TSR)
    return 20 * np.log10(np.sqrt(np.convolve(a ** 2, np.ones(w) / w, "same"))[::h] + 1e-9)

def trim(a, thr=-45):
    ed = env_db(a); act = np.where(ed > ed.max() + thr)[0]
    if not len(act): return a
    h = int(0.01 * TSR)
    return a[max(0, act[0] * h - int(0.04 * TSR)): min(len(a), (act[-1] + 1) * h + int(0.03 * TSR))]

def stretch(a, dur):
    """Rubber Band (ffmpeg) con conservación de tono; dur en segundos."""
    tempo = float(np.clip((len(a) / TSR) / dur, 0.6, 1.6))
    with tempfile.TemporaryDirectory() as t:
        sf.write(f"{t}/i.wav", a, TSR)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", f"{t}/i.wav", "-af",
                        f"rubberband=tempo={tempo:.5f}:pitchq=quality:window=standard:smoothing=on:formant=preserved",
                        f"{t}/o.wav"], check=True)
        b, _ = sf.read(f"{t}/o.wav")
    return b.astype(np.float32), tempo

def cut_points(a, fracs):
    """Puntos de corte en la síntesis: pausas reales o valles de energía cerca de cada fracción objetivo."""
    ed = env_db(a); n = len(ed); thr = ed.max() - 30
    low = ed < thr
    cands = []  # (posición en frames, es pausa real)
    i = 0
    while i < n:
        if low[i]:
            j = i
            while j < n and low[j]: j += 1
            if j - i >= 4 and i > 0 and j < n: cands.append(((i + j) / 2, True))
            i = j
        else: i += 1
    sm = np.convolve(ed, np.ones(5) / 5, "same")
    for k in range(3, n - 3):
        if sm[k] == sm[k - 3:k + 4].min(): cands.append((k, False))
    cuts = []; last = 0
    for f in fracs:
        tgt = f * n
        best = min((c for c in cands if c[0] > last + 10 and c[0] < n - 10),
                   key=lambda c: abs(c[0] - tgt) / n + (0 if c[1] else 0.04), default=None)
        if best is None: best = (max(last + 10, min(n - 10, tgt)), False)
        cuts.append(int(best[0])); last = best[0]
    return [int(c * 0.01 * TSR) for c in cuts]

track = np.zeros(N, np.float32); rep = []
L = cfg["lineas"]
for li, ln in enumerate(L):
    w0 = ln["t0"] - 0.35 if li == 0 else ln["t0"]
    w1 = L[li + 1]["t0"] if li + 1 < len(L) else ln["t1"] + 0.6
    # tramo cortado por el cambio de subtítulo: solo cuenta si el trozo dentro de la ventana es sustancial
    rr = [[max(a, w0), min(b, w1)] for a, b in runs
          if min(b, w1) - max(a, w0) > (0.12 if (a >= w0 and b <= w1) else 0.45)]
    if not rr: rr = [[ln["t0"], ln["t1"]]]
    T = sum(b - a for a, b in rr)
    a = trim(synth(ln["texto"], 1.0)); sp = float(np.clip((len(a) / TSR) / T, 0.9, 1.3))
    if abs(sp - 1) > 0.03: a = trim(synth(ln["texto"], sp))
    fr = np.cumsum([b - x for x, b in rr])[:-1] / T
    cps = cut_points(a, fr) if len(rr) > 1 else []
    pieces = np.split(a, cps)
    info = []
    for (r0, r1), p in zip(rr, pieces):
        p = trim(p, -50)
        q, tempo = stretch(p, r1 - r0)
        q = librosa.resample(q, orig_sr=TSR, target_sr=SR)
        f = int(0.006 * SR); q[:f] *= np.linspace(0, 1, f); q[-f:] *= np.linspace(1, 0, f)
        s = int(round((r0 - off) * SR)); e2 = min(N, s + len(q)); track[s:e2] += q[:e2 - s]
        info.append({"tramo": [round(r0, 2), round(r1, 2)], "tempo": round(tempo, 2)})
    rep.append({"t0": ln["t0"], "velocidad_sintesis": round(sp, 2), "piezas": info, "texto": ln["texto"]})
    print(f"{ln['t0']:6.2f}  vel {sp:.2f}  " + "  ".join(f"{i['tramo'][0]:.2f}-{i['tramo'][1]:.2f}×{i['tempo']}" for i in info), flush=True)

track *= 10 ** ((l_voc - pyln.Meter(SR).integrated_loudness(track)) / 20)
mix = nov + track[:, None]; pk = np.abs(mix).max()
if pk > 0.97: mix *= 0.97 / pk
sf.write(f"{out}/master_es_sync.wav", mix.astype(np.float32), SR)
sf.write(f"{out}/voz_es_sync.wav", track.astype(np.float32), SR)
json.dump({"tramos_habla_original": runs, "lineas": rep}, open(f"{out}/informe_sync.json", "w"), ensure_ascii=False, indent=1)
print("listo → master_es_sync.wav")
