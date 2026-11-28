import subprocess, sys, re, json, os
src = sys.argv[1]; gap = float(sys.argv[2]) if len(sys.argv) > 2 else 0.9; floor = sys.argv[3] if len(sys.argv) > 3 else "-32dB"
SLOTS = [0.3, 5.2, 8.8, 16.6, 26.4, 31.5, 37.8, 44.6, 47.6, 51.4]
os.makedirs("uvo", exist_ok=True)
subprocess.run(["ffmpeg","-v","error","-y","-i",src,"-ac","1","-ar","48000","-af","highpass=f=80,afftdn=nr=10,loudnorm=I=-16:TP=-2","uvo/all.wav"], check=True)
log = subprocess.run(["ffmpeg","-i","uvo/all.wav","-af",f"silencedetect=noise={floor}:d={gap}","-f","null","-"], capture_output=True, text=True).stderr
dur = float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","uvo/all.wav"], capture_output=True, text=True).stdout)
starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]; ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
cuts = sorted(zip(starts, ends + [dur] * (len(starts) - len(ends))))
segs = []; pos = 0.0
for a, b in cuts:
    if a - pos > 0.25: segs.append((pos, a))
    pos = b
if dur - pos > 0.25: segs.append((pos, dur))
print(len(segs), "spoken segments:", [(round(a, 2), round(b - a, 2)) for a, b in segs])
out = []
for i, (a, b) in enumerate(segs[:len(SLOTS)]):
    f = f"uvo/l{i+1}.wav"
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(max(a - 0.06, 0)),"-to",str(b + 0.12),"-i","uvo/all.wav","-af","afade=t=in:d=0.03,areverse,afade=t=in:d=0.08,areverse",f], check=True)
    out.append([f, SLOTS[i], 0])
json.dump(out, open("vo.json", "w")); print("vo.json written with", len(out), "lines")
