"""Detector + tracker server (run in WSL, env traffic_env) for T4. Separate process/port from det_server.py (which stays detection-only).
Protocol: 'PING' -> 'PONG'. 'TRK1' + '!III' w, h, nbytes + raw BGR bytes -> '!I' nbytes + JSON list of
[x1,y1,x2,y2,conf,cls_idx,track_id] (track_id -1 = no id). The Ultralytics ByteTrack state lives for the duration of one client connection and is
reset when a client connects (one CARLA run = one connection). cls order: ambulance, police, firetruck, car."""
import argparse
import json
import socket
import struct

import numpy as np


def recv_all(conn, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(min(1 << 20, n - len(buf)))
        if not chunk:
            raise ConnectionError("closed")
        buf += chunk
    return bytes(buf)


def make_tracker(weights, imgsz, device, conf, tracker):
    from ultralytics import YOLO
    m = YOLO(weights)

    def run(img):
        r = m.track(img, persist=True, tracker=tracker, imgsz=imgsz, conf=conf, verbose=False, device=device)[0]
        b = r.boxes
        if b is None or len(b) == 0:
            return []
        xyxy, c, k = b.xyxy.cpu().numpy(), b.conf.cpu().numpy(), b.cls.cpu().numpy()
        ids = b.id.cpu().numpy() if b.id is not None else np.full(len(c), -1.0)
        order = np.lexsort((xyxy[:, 1], xyxy[:, 0], -c))
        return [list(xyxy[i]) + [c[i], k[i], ids[i]] for i in order]

    def reset():
        m.predictor = None        # the next .track() call builds a fresh predictor and a fresh tracker

    run(np.zeros((720, 1280, 3), np.uint8))   # warm-up
    reset()
    return run, reset


def serve(run, reset, host, port):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(1)
    print("det_server_trk listening", host, port, flush=True)
    while True:
        conn, _ = srv.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        reset()
        try:
            while True:
                head = recv_all(conn, 4)
                if head == b"PING":
                    conn.sendall(b"PONG")
                    continue
                if head != b"TRK1":
                    raise ValueError("bad magic %r" % head)
                w, h, nb = struct.unpack("!III", recv_all(conn, 12))
                img = np.frombuffer(recv_all(conn, nb), dtype=np.uint8).reshape(h, w, 3)
                body = json.dumps([[round(float(x), 2) for x in d] for d in run(img)]).encode()
                conn.sendall(struct.pack("!I", len(body)) + body)
        except (ConnectionError, ValueError) as e:
            print("client done:", e, flush=True)
        finally:
            conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--conf", type=float, default=0.1, help="detector floor; ByteTrack needs low-score boxes for its second association")
    ap.add_argument("--tracker", default="bytetrack.yaml")
    ap.add_argument("--host", default="0.0.0.0")
    a = ap.parse_args()
    run, reset = make_tracker(a.weights, a.imgsz, a.device, a.conf, a.tracker)
    serve(run, reset, a.host, a.port)
