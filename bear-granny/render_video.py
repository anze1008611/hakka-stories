"""每个镜头单独编码（相同编码参数），之后用 concat 无损拼接。"""
import os, sys, subprocess, time
from multiprocessing import Pool
import timeline as TL

OUT = os.path.join(os.path.dirname(__file__), "out", "shots")
os.makedirs(OUT, exist_ok=True)
ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
       "-profile:v", "high", "-g", "24", "-bf", "0", "-r", str(TL.FPS)]


def render_shot(sid):
    import film
    s = [x for x in TL.SHOTS if x["id"] == sid][0]
    path = os.path.join(OUT, "shot%d.mp4" % sid)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (TL.W, TL.H),
           "-r", str(TL.FPS), "-i", "-", *ENC, path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t = time.time()
    for f in range(s["f0"], s["f1"]):
        p.stdin.write(film.render(f).tobytes())
    p.stdin.close()
    p.wait()
    return sid, s["f1"] - s["f0"], round(time.time() - t, 1)


if __name__ == "__main__":
    ids = [int(a) for a in sys.argv[1:]] or [s["id"] for s in TL.SHOTS]
    # 先把较长/较慢的镜头排前面
    ids.sort(key=lambda i: -(TL.SHOTS[i - 1]["f1"] - TL.SHOTS[i - 1]["f0"]))
    with Pool(2) as pool:
        for r in pool.imap_unordered(render_shot, ids):
            print("shot %d: %d frames in %ss" % r, flush=True)
    with open(os.path.join(OUT, "list.txt"), "w") as fh:
        for s in TL.SHOTS:
            fh.write("file 'shot%d.mp4'\n" % s["id"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(OUT, "list.txt"),
                    "-c", "copy", os.path.join(os.path.dirname(__file__), "out", "video.mp4")], check=True)
    print("video done", flush=True)
