"""Pista del logo SB para grabaciones del portal (estilo v1 aprobado).
La placa (public/procesados/introduccion-al-portal-sb/logo_overlay.png) se coloca sobre «Pregunta a Gemini» de la barra
del navegador y solo es visible cuando esa barra está en su sitio (no en los acercamientos), con fundidos suaves.
Funciona a cualquier fps (los tiempos se expresan en segundos).

Uso: portal_logo_track.py <video> <salida.mov> [--ref <video_ref> <t_ref>]
Por defecto, la referencia es el fotograma de 300 s de Introduccion_al_Portal_SB.mp4 (barra en su sitio)."""
import argparse, subprocess, json, numpy as np
from PIL import Image

ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("out")
ap.add_argument("--ref", nargs=2, default=["originales/Introduccion_al_Portal_SB.mp4", "300"])
a = ap.parse_args()
X, Y, W, H = 1590, 22, 170, 42
fps = eval(json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "json", a.video],
                                     capture_output=True, check=True).stdout)["streams"][0]["r_frame_rate"])

def frames(f, extra=()):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", *extra, "-i", f, "-vf", f"crop={W}:{H}:{X}:{Y},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)

ref = frames(a.ref[0], ("-ss", a.ref[1], "-t", "0.05"))[0]
err = np.abs(frames(a.video) - ref).mean((1, 2))
v = (err < 16).astype(float); n = len(v)
def runs(b):
    d = np.diff(np.r_[0, b.astype(int), 0]); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))
for s, e in runs(v == 0):            # huecos < 0,5 s: se rellenan
    if e - s < 0.5 * fps and s > 0 and e < n: v[s:e] = 1
for s, e in runs(v == 1):            # apariciones < 1,5 s: se descartan
    if e - s < 1.5 * fps: v[s:e] = 0
v[: int(fps)] = 0                    # oculto el primer segundo (fundido de la intro)
k = int(round(0.3 * fps)) | 1        # fundido de 0,3 s
op = np.clip(np.convolve(v, np.ones(k) / k, "same"), 0, 1)
print(f"fps {fps:g} · fotogramas {n} · tramos visibles {len(runs(v == 1))} · cobertura {100 * v.mean():.0f} %")
crop = np.array(Image.open("public/procesados/introduccion-al-portal-sb/logo_overlay.png").crop((X, Y, X + W, Y + H))).astype(np.float32)
p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-", "-c:v", "qtrle", a.out], stdin=subprocess.PIPE)
for o in op:
    f = crop.copy(); f[..., 3] *= o; p.stdin.write(f.astype(np.uint8).tobytes())
p.stdin.close(); p.wait()
np.save(a.out.rsplit(".", 1)[0] + "_err.npy", err)
