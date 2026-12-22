#!/usr/bin/env python3
"""Pipeline tool for VTT spell animations. Standard library only.

  python vtt_tool.py init   folder                     new working folder: fxkit.py + symbols/
  python vtt_tool.py build  build_x.py                 run the build script in Blender
  python vtt_tool.py render x.blend --frames 1,20,45   render a few test frames
  python vtt_tool.py render x.blend                    render every frame
  python vtt_tool.py sheet  frames sheet.png           contact sheet over a ground colour
  python vtt_tool.py encode frames out.webm            transparent VP9 WebM
  python vtt_tool.py check  frames out.webm            verify the WebM
                             --kind oneshot|loop|intro|outro   [--match loop_frames_dir]
  python vtt_tool.py palette x.blend                   render the fullest frame and write
                             [--frame N]               palette.html, the colour-picking page
  python vtt_tool.py done   [folder]                   copy the folder's .webm files to the
                                                       finished folder, once the user accepts them

Frames are f_0001.png, f_0002.png ... as fxkit.init_scene() sets up.
Needs Blender (PATH, BLENDER env var, or a standard install) and ffmpeg/ffprobe.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys


def find_blender():
    cands = [os.environ.get("BLENDER"), shutil.which("blender")]
    cands += sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender*\blender.exe"), reverse=True)
    cands += ["/Applications/Blender.app/Contents/MacOS/Blender"]
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit("Blender not found. Install it, put it on PATH, or set the BLENDER environment variable.")


def need(tool):
    if not shutil.which(tool):
        sys.exit(f"{tool} not found on PATH. Install ffmpeg (it includes ffprobe).")
    return tool


def run(cmd, **kw):
    return subprocess.run(cmd, text=True, capture_output=True, encoding="utf-8", errors="replace", **kw)


def frame_files(frames_dir):
    files = sorted(glob.glob(os.path.join(frames_dir, "f_[0-9][0-9][0-9][0-9].png")))
    if not files:
        sys.exit(f"No f_####.png frames in {frames_dir}")
    return files


def pattern(frames_dir):
    return os.path.join(frames_dir, "f_%04d.png")


# ------------------------------------------------------------ commands ----
def user_symbols_dir():
    """The user's own symbols: SVG files here replace or add to the bundled set."""
    return os.environ.get("VTT_SYMBOLS") or os.path.join(os.path.expanduser("~"), "vtt-symbols")


def cmd_init(a):
    """Set up a working folder: the kit, and symbols/ holding the bundled
    school symbols with the user's own SVG files copied over the top."""
    skill = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    os.makedirs(os.path.join(a.folder, "symbols"), exist_ok=True)
    shutil.copy(os.path.join(skill, "scripts", "fxkit.py"), a.folder)
    names = {}
    for label, src in (("bundled", os.path.join(skill, "assets", "symbols")), ("yours", user_symbols_dir())):
        for f in sorted(glob.glob(os.path.join(src, "*.svg"))):
            shutil.copy(f, os.path.join(a.folder, "symbols"))
            names[os.path.basename(f)[:-4].lower()] = label
    print(f"{a.folder}: fxkit.py and {len(names)} symbol(s)")
    for label in ("bundled", "yours"):
        got = [n for n, l in names.items() if l == label]
        if got:
            print(f"  {label}: " + ", ".join(got))
    print(f"  the user's own symbols folder is {user_symbols_dir()}"
          + ("" if os.path.isdir(user_symbols_dir()) else " (not created yet)"))


def cmd_build(a):
    p = run([find_blender(), "-b", "--factory-startup", "--python", a.script])
    out = p.stdout + p.stderr
    bad = [l for l in out.splitlines()
           if re.search(r"Traceback|Error", l) and "DeprecationWarning" not in l]
    if p.returncode or bad or "saved" not in out:
        print(out[-4000:])
        sys.exit("build failed")
    print([l for l in out.splitlines() if l.startswith("saved")][-1])


def cmd_render(a):
    cmd = [find_blender(), "-b", a.blend]
    if a.frames:
        for f in a.frames.split(","):
            cmd += ["-f", f.strip()]
    else:
        cmd += ["-a"]
    p = run(cmd)
    n = len(re.findall(r"Saved: ", p.stdout))
    if p.returncode or n == 0:
        print((p.stdout + p.stderr)[-3000:])
        sys.exit("render failed")
    print(f"rendered {n} frame(s)")


def cmd_sheet(a):
    """Evenly spaced frames, composited over a mid-tone ground colour.
    A black background hides dark smoke and scorch and flatters glows."""
    need("ffmpeg")
    files = frame_files(a.frames_dir)
    if a.pick:
        want = {int(x) for x in a.pick.split(",")}
        picked = [f for f in files if int(os.path.basename(f)[2:6]) in want]
    else:
        count = min(a.count, len(files))
        step = (len(files) - 1) / max(1, count - 1)
        picked = [files[round(i * step)] for i in range(count)]
    w, h = probe_size(picked[0])
    cols = min(a.cols, len(picked))
    rows = -(-len(picked) // cols)
    cell = a.cell
    ch = round(cell * h / w)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in picked:
        cmd += ["-i", f]
    parts, labels = [], []
    for i in range(len(picked)):
        parts.append(f"color=0x{a.bg}:s={w}x{h}[b{i}];[b{i}][{i}]overlay,scale={cell}:{ch}[c{i}]")
        labels.append(f"[c{i}]")
    layout = "|".join(f"{(i % cols) * cell}_{(i // cols) * ch}" for i in range(len(picked)))
    if len(picked) > 1:
        parts.append(f"{''.join(labels)}xstack=inputs={len(picked)}:layout={layout}:fill=black[out]")
    else:
        parts.append("[c0]null[out]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-frames:v", "1", a.out]
    p = run(cmd)
    if p.returncode:
        sys.exit(p.stderr[-2000:])
    nums = ", ".join(str(int(os.path.basename(f)[2:6])) for f in picked)
    print(f"{a.out}: {cols}x{rows} sheet of frames {nums} (left to right, top to bottom)")


def cmd_encode(a):
    need("ffmpeg")
    frame_files(a.frames_dir)
    # -auto-alt-ref 0 is required for VP9 alpha; yuva420p carries the alpha plane.
    p = run(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-start_number", "1",
             "-i", pattern(a.frames_dir), "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
             "-b:v", "0", "-crf", str(a.crf), "-auto-alt-ref", "0", a.out])
    if p.returncode:
        sys.exit(p.stderr[-2000:])
    print(f"{a.out}: {os.path.getsize(a.out) / 1e6:.2f} MB at crf {a.crf}")


def probe_size(path):
    need("ffprobe")
    p = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height", "-of", "csv=p=0", path])
    w, h = p.stdout.strip().split(",")[:2]
    return int(w), int(h)


def alpha_max(png):
    """Highest alpha value (0..255) in a PNG."""
    p = run(["ffmpeg", "-v", "info", "-i", png, "-vf",
             "format=rgba,alphaextract,signalstats,metadata=print:key=lavfi.signalstats.YMAX",
             "-f", "null", "-"])
    m = re.search(r"YMAX=(\d+)", p.stderr + p.stdout)
    return int(m.group(1)) if m else -1


def ssim(inputs, graph):
    p = run(["ffmpeg", "-v", "info", *inputs, "-lavfi", graph, "-f", "null", "-"])
    m = re.findall(r"All:([0-9.]+)", p.stderr)
    return float(m[-1]) if m else -1.0


def cmd_check(a):
    need("ffmpeg")
    files = frame_files(a.frames_dir)
    ok = True

    def report(passed, text):
        nonlocal ok
        ok = ok and passed
        print(("PASS  " if passed else "FAIL  ") + text)

    p = run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,width,height,nb_read_frames,r_frame_rate:stream_tags=alpha_mode",
             "-of", "default=nw=1", a.webm])
    info = dict(l.split("=", 1) for l in p.stdout.splitlines() if "=" in l)
    w, h = probe_size(files[0])
    report(info.get("codec_name") == "vp9", f"codec is {info.get('codec_name')}")
    report(info.get("TAG:alpha_mode") == "1", "WebM is flagged as having an alpha channel")
    report(info.get("nb_read_frames") == str(len(files)),
           f"{info.get('nb_read_frames')} frames in WebM, {len(files)} PNG frames")
    report((info.get("width"), info.get("height")) == (str(w), str(h)),
           f"size {info.get('width')}x{info.get('height')}")
    mb = os.path.getsize(a.webm) / 1e6
    report(mb <= a.max_mb, f"file size {mb:.2f} MB (limit {a.max_mb} MB; raise --crf on encode to shrink)")

    # The decoded alpha plane must match the rendered alpha, frame for frame.
    fps = info.get("r_frame_rate", "30/1").split("/")[0]
    s = ssim(["-c:v", "libvpx-vp9", "-i", a.webm, "-framerate", fps, "-start_number", "1",
              "-i", pattern(a.frames_dir)],
             "[0:v]format=yuva420p,alphaextract[a];[1:v]format=rgba,alphaextract[b];[a][b]ssim")
    report(s >= 0.93, f"decoded alpha matches the PNG alpha (SSIM {s:.3f})")

    kind = "loop" if a.loop else a.kind
    if kind == "loop":
        # A seamless loop: last -> first should differ no more than any other step.
        step = ssim(["-i", files[0], "-i", files[1]], "[0][1]ssim")
        wrap = ssim(["-i", files[-1], "-i", files[0]], "[0][1]ssim")
        report(wrap >= step - 0.02,
               f"loop seam: last->first SSIM {wrap:.3f} vs first->second {step:.3f}")
    else:
        # oneshot: empty at both ends. intro: empty start, full end. outro: the reverse.
        first, last = alpha_max(files[0]), alpha_max(files[-1])
        if kind in ("oneshot", "intro"):
            report(first <= a.edge_alpha, f"first frame is transparent (max alpha {first}/255)")
        else:
            report(first >= 128, f"outro starts with the effect visible (max alpha {first}/255)")
        if kind in ("oneshot", "outro"):
            report(last <= a.edge_alpha, f"last frame is transparent (max alpha {last}/255)")
        else:
            report(last >= 128, f"intro ends with the effect visible (max alpha {last}/255)")
    if a.match:
        # intro's last frame / outro's first frame should equal the loop's first frame
        mine = files[-1] if kind == "intro" else files[0]
        other = frame_files(a.match)[0]
        m = ssim(["-i", mine, "-i", other], "[0][1]ssim")
        report(m >= 0.97, f"joins the loop without a jump (SSIM {m:.3f} against {a.match} first frame)")

    # Nothing should be cut off by the frame: look for opaque pixels on the border.
    worst = 0
    for f in files[:: max(1, len(files) // 24)]:
        p = run(["ffmpeg", "-v", "info", "-i", f, "-vf",
                 "format=rgba,alphaextract,split=4[a][b][c][d];"
                 "[a]crop=iw:2:0:0[t];[b]crop=iw:2:0:ih-2[u];[c]crop=2:ih:0:0,transpose[l];"
                 "[d]crop=2:ih:iw-2:0,transpose[r];[t][u]hstack[x];[l][r]hstack[y];[x][y]hstack,"
                 "signalstats,metadata=print:key=lavfi.signalstats.YMAX", "-f", "null", "-"])
        m = re.search(r"YMAX=(\d+)", p.stderr + p.stdout)
        worst = max(worst, int(m.group(1)) if m else 0)
    report(worst <= a.border_alpha,
           f"frame border stays clear (max border alpha {worst}/255, limit {a.border_alpha})")
    sys.exit(0 if ok else 1)


def colour_score(png):
    """How much coloured, visible effect a frame holds. A white flash or a
    black scorch covers a lot of pixels but tells you little about colour, so
    saturation counts for more than brightness."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-vf", "scale=96:-2",
                        "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True)
    d = p.stdout
    total = 0
    for r, g, b, al in zip(d[0::4], d[1::4], d[2::4], d[3::4]):
        if al:
            hi = max(r, g, b)
            total += al * (hi + 3 * (hi - min(r, g, b)))
    return total / max(1, len(d) // 4) / (255 * 255 * 4)


def find_peak(blend, folder):
    """Quick low-resolution pass over about 40 frames; returns the fullest."""
    scan = os.path.join(folder, "peak_scan")
    shutil.rmtree(scan, ignore_errors=True)
    expr = "\n".join([
        "import bpy",
        "s = bpy.context.scene",
        "s.frame_step = max(1, -(-(s.frame_end - s.frame_start + 1) // 40))",
        "s.render.resolution_percentage = 25",
        "s.render.filepath = '//peak_scan/f_'",
        "try:",
        "    s.eevee.taa_render_samples = 4",
        "except AttributeError:",
        "    pass"])
    p = run([find_blender(), "-b", blend, "--python-expr", expr, "-a"])
    files = sorted(glob.glob(os.path.join(scan, "f_[0-9][0-9][0-9][0-9].png")))
    if p.returncode or not files:
        print((p.stdout + p.stderr)[-3000:])
        sys.exit("peak scan failed")
    best = max(files, key=colour_score)
    shutil.rmtree(scan, ignore_errors=True)
    return int(os.path.basename(best)[2:6]), len(files)


def cmd_palette(a):
    """Render the fullest frame and write palette.html around it: the page
    where the user picks the colours for each palette role."""
    import base64
    import json
    need("ffmpeg")
    blend = os.path.abspath(a.blend)
    folder = os.path.dirname(blend)
    pal_path = os.path.join(folder, "palette.json")
    if not os.path.exists(pal_path):
        sys.exit("No palette.json next to the .blend. The build script must take its colours "
                 "from fx.palette(...); build again after changing it.")
    with open(pal_path, encoding="utf-8") as fh:
        roles = json.load(fh)
    if a.frame:
        frame, note = a.frame, "chosen with --frame"
    else:
        frame, n = find_peak(blend, folder)
        note = f"fullest of {n} scanned"
    p = run([find_blender(), "-b", blend, "-f", str(frame)])
    saved = re.findall(r"Saved: '(.+?)'", p.stdout)
    if p.returncode or not saved:
        print((p.stdout + p.stderr)[-3000:])
        sys.exit("render failed")
    png = saved[-1]
    template = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "palette_page.html")
    with open(template, encoding="utf-8") as fh:
        page = fh.read()
    with open(png, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")
    data = {"name": os.path.splitext(os.path.basename(blend))[0], "frame": frame, "roles": roles}
    page = page.replace("__DATA__", json.dumps(data)).replace("__IMAGE__", "data:image/png;base64," + b64)
    out = a.out or os.path.join(folder, "palette.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"peak frame {frame} ({note}): {png}")
    print("palette: " + ", ".join(f"{k} {v}" for k, v in roles.items()))
    print(f"palette page: {out}")


def cmd_done(a):
    """Copy the working folder's WebM files to the finished folder: by default
    `finished` beside the working folder, so every animation ends up in one place."""
    folder = os.path.abspath(a.folder)
    webms = sorted(glob.glob(os.path.join(folder, "*.webm")))
    if not webms:
        sys.exit(f"No .webm files in {folder}")
    dest = a.to or os.environ.get("VTT_FINISHED") or os.path.join(os.path.dirname(folder), "finished")
    os.makedirs(dest, exist_ok=True)
    for f in webms:
        target = os.path.join(dest, os.path.basename(f))
        note = "replaced the earlier copy" if os.path.exists(target) else "new"
        shutil.copy2(f, target)
        print(f"{target} ({os.path.getsize(target) / 1e6:.2f} MB, {note})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("folder"); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("build"); s.add_argument("script"); s.set_defaults(fn=cmd_build)
    s = sub.add_parser("render"); s.add_argument("blend"); s.add_argument("--frames")
    s.set_defaults(fn=cmd_render)
    s = sub.add_parser("sheet"); s.add_argument("frames_dir"); s.add_argument("out")
    s.add_argument("--bg", default="4a5038", help="background hex colour (mid-tone ground)")
    s.add_argument("--count", type=int, default=12); s.add_argument("--cols", type=int, default=4)
    s.add_argument("--cell", type=int, default=448, help="cell width in px")
    s.add_argument("--pick", help="exact frame numbers, e.g. 1,20,45 (default: evenly spaced)")
    s.set_defaults(fn=cmd_sheet)
    s = sub.add_parser("encode"); s.add_argument("frames_dir"); s.add_argument("out")
    s.add_argument("--fps", type=int, default=30); s.add_argument("--crf", type=int, default=24)
    s.set_defaults(fn=cmd_encode)
    s = sub.add_parser("check"); s.add_argument("frames_dir"); s.add_argument("webm")
    s.add_argument("--kind", choices=["oneshot", "loop", "intro", "outro"], default="oneshot",
                   help="oneshot: empty at both ends; loop: seamless; intro/outro: empty at one end")
    s.add_argument("--loop", action="store_true", help="same as --kind loop")
    s.add_argument("--match", metavar="LOOP_FRAMES_DIR",
                   help="for intro/outro: the loop's frames folder, to check they join it")
    s.add_argument("--max-mb", type=float, default=5.0)
    s.add_argument("--edge-alpha", type=int, default=8)
    s.add_argument("--border-alpha", type=int, default=40)
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("palette"); s.add_argument("blend")
    s.add_argument("--frame", type=int, help="use this frame instead of searching for the fullest one")
    s.add_argument("--out", help="page to write (default: palette.html next to the .blend)")
    s.set_defaults(fn=cmd_palette)
    s = sub.add_parser("done"); s.add_argument("folder", nargs="?", default=".")
    s.add_argument("--to", help="finished folder (default: VTT_FINISHED, else 'finished' beside the working folder)")
    s.set_defaults(fn=cmd_done)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
