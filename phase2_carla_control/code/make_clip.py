"""Stitch two recorded runs (fixed | fuzzy) side by side into MP4 + GIF. WSL, conda env traffic_env.
usage: python make_clip.py <dirL> <dirR> <out_prefix> [fps=10]"""
import glob, os, subprocess, sys
import cv2
import numpy as np
from PIL import Image

dl, dr, out = sys.argv[1], sys.argv[2], sys.argv[3]
fps = int(sys.argv[4]) if len(sys.argv) > 4 else 10
L = sorted(glob.glob(os.path.join(dl, "frame_*.jpg")))
R = sorted(glob.glob(os.path.join(dr, "frame_*.jpg")))
n = min(len(L), len(R))
print("frames left/right:", len(L), len(R), "-> using", n)
assert n > 20, "too few frames"
CAP = "CARLA 0.9.16 simulation | one junction, one seed, one run per policy | illustration only, not a result (see Section 4.5 for averages)"

def compose(i):
    a, b = cv2.imread(L[i]), cv2.imread(R[i])
    img = np.hstack([a, b])
    bar = np.zeros((44, img.shape[1], 3), np.uint8)
    cv2.putText(bar, CAP, (16, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([img, bar])

try:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    ff = "ffmpeg"
first = compose(0)
h, w = first.shape[:2]
try:
    p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (w, h), "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", out + ".mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(compose(i).tobytes())
    p.stdin.close(); p.wait()
    print("MP4", os.path.getsize(out + ".mp4") // 1024, "KB")
except Exception as e:
    print("MP4 FAILED (pip install imageio-ffmpeg):", e)

step = max(1, fps // 5)
for width in (960, 800, 640, 480):
    ims = []
    for i in range(0, n, step):
        f = compose(i)
        f = cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])), interpolation=cv2.INTER_AREA)
        ims.append(Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)).quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
    ims[0].save(out + ".gif", save_all=True, append_images=ims[1:], duration=int(1000 * step / fps), loop=0, optimize=True)
    mb = os.path.getsize(out + ".gif") / 1e6
    print("GIF width", width, "%.1f MB" % mb)
    if mb < 9.0:
        break
