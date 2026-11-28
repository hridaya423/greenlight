import subprocess, sys, os
out = sys.argv[1]; vo = sys.argv[2] if len(sys.argv) > 2 else None
ev = [("assets/04f.mp3",22.19,-2),
 ("sfx/swish.wav",4.39,-14),("sfx/click.wav",7.2,-12),
 ("sfx/whoosh.wav",16.29,-13),("sfx/click.wav",16.4,-12),("sfx/hit.wav",23.17,-18),
 ("sfx/click.wav",28.29,-10),("sfx/go.wav",28.32,-8),("sfx/ding.wav",31.4,-16),("sfx/click.wav",33.39,-12),
 ("sfx/m3.wav",34.3,-14),("sfx/m1.wav",38.5,-15),("sfx/m2.wav",39.0,-15),("sfx/m3.wav",39.5,-15),
 ("sfx/pop.wav",40.0,-17),("sfx/pop.wav",41.6,-17),("sfx/pop.wav",43.9,-17),("sfx/tap.wav",45.75,-18),("sfx/tap.wav",46.1,-18),("sfx/tap.wav",46.45,-18),("sfx/tap.wav",46.8,-18),("sfx/tap.wav",47.15,-18),("sfx/ding.wav",56.85,-15),("sfx/tap.wav",59.96,-14),("sfx/tap.wav",60.11,-14),("sfx/sting.wav",60.02,-9)]
if os.path.exists("vo.json"):
    import json; ev += [tuple(e) for e in json.load(open("vo.json"))]
import array, wave
SR = 48000; N = int(SR * 63.5) * 2
bus = [0.0] * N
for (f, t, g) in ev:
    raw = subprocess.run(["ffmpeg","-v","error","-i",f,"-f","s16le","-ac","2","-ar",str(SR),"-"], capture_output=True, check=True).stdout
    clip = array.array("h"); clip.frombytes(raw[:len(raw)//2*2])
    k = 10 ** (g / 20); o = int(round(t * SR)) * 2
    for i in range(min(len(clip), N - o)):
        bus[o + i] += clip[i] * k
peak = max(abs(x) for x in bus) or 1
scale = min(1.0, 0.89 * 32767 / peak)
out_pcm = array.array("h", (int(max(-32767, min(32767, x * scale))) for x in bus))
with wave.open("mix.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out_pcm.tobytes())
print("mix peak before scale", round(peak), "scale", round(scale, 3))
subprocess.run(["ffmpeg","-v","error","-y","-i","base.mp4","-framerate","30","-i","frames/%05d.png","-i","mix.wav",
  "-filter_complex","[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]","-map","[v]","-map","2:a","-t","63.5","-r","30",
  "-c:v","libx264","-crf","17","-preset","fast","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart",out], check=True)
print("wrote", out)
