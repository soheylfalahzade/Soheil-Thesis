"""Compose recorded raw frames (two runs) into a side-by-side MP4 + GIF + a camera preview sheet. WSL, conda env traffic_env.
usage: python make_clip2.py <dirL> <dirR> <out_prefix> [--cam top] [--inset obl_l|none] [--gif-from 12] [--gif-len 16] [--fps 10]"""
import argparse, glob, json, os, subprocess
import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("dl"); ap.add_argument("dr"); ap.add_argument("out")
ap.add_argument("--cam", default="top"); ap.add_argument("--inset", default="none")
ap.add_argument("--gif-from", type=float, default=12.0); ap.add_argument("--gif-len", type=float, default=16.0)
ap.add_argument("--fps", type=int, default=10); ap.add_argument("--preview-only", action="store_true")
a = ap.parse_args()
CAP = "CARLA 0.9.16 simulation | one junction, one seed, one run per policy | illustration only, not a result (averages: Section 4.5)"
CAMS = ("obl_l", "obl_r", "top")

def meta(d):
    return [json.loads(l) for l in open(os.path.join(d, "meta.jsonl"), encoding="utf-8")]

ML, MR = meta(a.dl), meta(a.dr)
n = min(len(ML), len(MR))
print("frames", len(ML), len(MR), "->", n)
assert n > 20

def txt(img, s, org, scale):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)

def panel(d, m, cam, inset):
    img = cv2.imread(os.path.join(d, "%s_%05d.jpg" % (cam, m["n"])))
    pix = m["amb"].get(cam)
    if pix:
        c = (int(pix[0]), int(pix[1]))
        cv2.circle(img, c, 26, (0, 0, 255), 3, cv2.LINE_AA)
        cv2.putText(img, "ambulance", (c[0] - 52, c[1] - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)
    if inset != "none":
        s = cv2.resize(cv2.imread(os.path.join(d, "%s_%05d.jpg" % (inset, m["n"]))), (288, 162), interpolation=cv2.INTER_AREA)
        cv2.rectangle(s, (0, 0), (287, 161), (255, 255, 255), 2)
        img[img.shape[0] - 178:img.shape[0] - 16, img.shape[1] - 304:img.shape[1] - 16] = s
    ov = img.copy()
    cv2.rectangle(ov, (0, 0), (img.shape[1], 46), (0, 0, 0), -1)
    cv2.rectangle(ov, (0, img.shape[0] - 40), (img.shape[1], img.shape[0]), (0, 0, 0), -1)
    img = cv2.addWeighted(ov, 0.6, img, 0.4, 0)
    txt(img, "policy: %s   |   t = %5.1f s" % (m["policy"], m["t"]), (16, 31), 0.85)
    txt(img, m["label"], (16, img.shape[0] - 13), 0.65)
    return img

def frame(i, cam, inset):
    img = np.hstack([panel(a.dl, ML[i], cam, inset), panel(a.dr, MR[i], cam, inset)])
    bar = np.zeros((44, img.shape[1], 3), np.uint8)
    cv2.putText(bar, CAP, (16, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([img, bar])

# preview sheet: every camera, both policies, at a frame where the ambulance is visible in the top camera (if any)
vis = [i for i in range(n) if MR[i]["amb"].get("top")]
pi = vis[len(vis) // 2] if vis else n // 2
rows = [cv2.resize(frame(pi, c, "none"), (1920, 584 * 1920 // 1920), interpolation=cv2.INTER_AREA) for c in CAMS]
cv2.imwrite(a.out + "_preview.jpg", np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
print("preview:", a.out + "_preview.jpg", "(rows: obl_l, obl_r, top; frame", pi, ")")
if a.preview_only:
    raise SystemExit

try:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    ff = "ffmpeg"
h, w = frame(0, a.cam, a.inset).shape[:2]
p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (w, h), "-r", str(a.fps),
                      "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", a.out + ".mp4"], stdin=subprocess.PIPE)
for i in range(n):
    p.stdin.write(frame(i, a.cam, a.inset).tobytes())
p.stdin.close(); p.wait()
print("MP4 %.1f MB" % (os.path.getsize(a.out + ".mp4") / 1e6))

for width, fps in ((960, 5), (800, 5), (720, 4), (640, 4), (560, 3)):
    vf = "fps=%d,scale=%d:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=96[p];[s1][p]paletteuse=dither=bayer:bayer_scale=5" % (fps, width)
    subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(a.gif_from), "-t", str(a.gif_len), "-i", a.out + ".mp4", "-vf", vf, "-loop", "0", a.out + ".gif"], check=True)
    mb = os.path.getsize(a.out + ".gif") / 1e6
    print("GIF width %d fps %d: %.1f MB" % (width, fps, mb))
    if mb < 9.0:
        break
