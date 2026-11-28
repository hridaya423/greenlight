import subprocess
T = "../take/take.mp4"
N = "scale=1362:880:flags=lanczos,setsar=1,format=yuv420p"
FULL = (10, 8, 1648); ASK = (554, 362, 1084); LIVE = (353, 224, 1285); HOLD = (300, 300, 1176); PAGE = (150, 106, 1486)

def ss(a, b): return f"(clip((t-{a})/({b}-{a}),0,1)*clip((t-{a})/({b}-{a}),0,1)*(3-2*clip((t-{a})/({b}-{a}),0,1)))"
def cam(keys):
    """keys: [(rect)] then moves [(t0,t1,rect)] -> scale+crop filter with eased moves"""
    r0, moves = keys[0], keys[1:]
    ex = [str(v) for v in r0]; prev = r0
    for (a, b, r) in moves:
        ex = [f"{e}+({r[i]-prev[i]})*{ss(a,b)}" for i, e in enumerate(ex)]; prev = r
    x, y, w = (f"({e})" for e in ex)
    return (f"scale=w='trunc(1672*1672/{w}/2)*2':h='trunc(1080*1672/{w}/2)*2':eval=frame:flags=bicubic,"
            f"crop=1672:1080:x='{x}*1672/{w}':y='{y}*1672/{w}',{N}")
def still(r): return f"crop={r[2]}:{round(r[2]*1080/1672)}:{r[0]}:{r[1]},{N}"

segs = [
 ("b", f"trim=0:4,setpts=PTS-STARTPTS,fps=30,{cam([FULL,(0.5,1.5,ASK),(2.8,3.6,LIVE)])}"),
 ("c", f"trim=4:37,setpts=(PTS-STARTPTS)*6/33,fps=30,{still(LIVE)}"),
 ("d", f"trim=37:39.95,setpts=(PTS-STARTPTS)*2/2.95,fps=30,{still(LIVE)}"),
 ("e1", f"trim=39.98:42.93,setpts=PTS-STARTPTS,fps=30,{still(PAGE)}"),
 ("e2", f"trim=48.32:51.06,setpts=PTS-STARTPTS,fps=30,{still(PAGE)}"),
 ("f", f"trim=51.06:55.20,setpts=PTS-STARTPTS,fps=30,{cam([PAGE,(0.9,2.0,HOLD)])},tpad=stop_mode=clone:stop_duration=1.86"),
 ("g", f"trim=55.20:58.20,setpts=PTS-STARTPTS,fps=30,{cam([HOLD,(0.25,1.2,LIVE)])}"),
 ("h", f"trim=62.3:64.8,setpts=PTS-STARTPTS,fps=30,{still(LIVE)}"),
]
fc = "[2:v]setsar=1,format=yuv420p[a];" + "".join(f"[0:v]{f}[{n}];" for n, f in segs)
fc += f"[1:v]fps=30,{N}[i];[3:v]setsar=1,format=yuv420p[z];"
fc += "[a]" + "".join(f"[{n}]" for n, _ in segs) + "[i][z]concat=n=11:v=1:a=0,pad=1920:1080:279:36:color=0xFDFCFA[v]"
cmd = ["ffmpeg", "-v", "error", "-y", "-i", T, "-loop", "1", "-t", "4", "-i", "assets/reveal.png",
       "-f", "lavfi", "-t", "4.5", "-i", "color=c=0xFDFCFA:s=1362x880:r=30", "-f", "lavfi", "-t", "25.81", "-i", "color=c=0xFDFCFA:s=1362x880:r=30",
       "-filter_complex", fc, "-map", "[v]", "-r", "30", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "base.mp4"]
subprocess.run(cmd, check=True)
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "base.mp4"], capture_output=True, text=True).stdout)
