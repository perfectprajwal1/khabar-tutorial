import json, math, random, struct, wave, subprocess, os, sys

REC = (sys.argv[1] if len(sys.argv) > 1 else './rec') + '/meta.json'
NAME = sys.argv[2] if len(sys.argv) > 2 else 'episode'
OUT = './videos'
SR = 48000

meta = json.load(open(REC))
marks = {m['name']: m['t'] - meta['t0'] for m in meta['marks']}
# video time of an action = mark time + (t_first - t0) offset; assemble printed offset ~ -0.34
frames = sorted(meta['frames'], key=lambda f: f['t'])
t_first = frames[0]['t']
vt = lambda name: marks[name] + meta['t0'] - t_first

dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                            f'{OUT}/{NAME}-silent.mp4'], capture_output=True, text=True).stdout.strip())
n = int(dur * SR) + SR // 10
buf = [0.0] * n

def add(samples, at):
    i0 = int(float(at) * SR)
    for i, s in enumerate(samples):
        j = i0 + i
        if 0 <= j < len(buf):
            buf[j] += s

def click(dur_s=0.05, amp=0.20, bright=1.0):
    out = []
    total = int(dur_s * SR)
    prev = 0.0
    for i in range(total):
        t = i / SR
        env = math.exp(-t / (dur_s * 0.18))
        noise = random.uniform(-1, 1)
        # one-pole low pass, then emphasise the transient
        prev = prev * (1 - 0.35 * bright) + noise * (0.35 * bright)
        out.append(amp * env * prev)
    return out

def tick(amp=0.10):
    total = int(0.022 * SR)
    out = []
    for i in range(total):
        t = i / SR
        env = math.exp(-t / 0.004)
        out.append(amp * env * math.sin(2 * math.pi * 2100 * t))
    return out

def thud(amp=0.16):
    total = int(0.09 * SR)
    out = []
    for i in range(total):
        t = i / SR
        env = math.exp(-t / 0.02)
        out.append(amp * env * math.sin(2 * math.pi * 180 * t))
    return out

# mouse clicks
for name in [n for n in ['clickC2','clickF2','reselectF2','clickE2','retypeF2','clickD2'] if n in marks]:
    add(click(0.045, 0.22, 1.0), vt(name))
if 'dragFill' in marks:
    add(click(0.045, 0.18, 1.0), vt('dragFill') + 0.95)   # drop at end of drag
for n in ['enter1','enter2','enterMina','enterWrong']:
    if n in marks: add(thud(0.10), vt(n))

# typing
for mark, count in [('typeFormula', 23), ('typeF', 27), ('typeShort', 10)]:
    if mark in marks:
        for i in range(count):
            add(tick(0.075 + random.uniform(-0.015, 0.015)), vt(mark) + i * 0.145)

# any mark the lists above do not name: derive the sound from what the action is called,
# so an episode that clicks or types under different names is not silent
named = set(['clickC2','clickF2','reselectF2','clickE2','retypeF2','clickD2','dragFill',
             'enter1','enter2','enterMina','enterWrong','typeFormula','typeF','typeShort'])
for name in marks:
    if name in named:
        continue
    if name.startswith(('click', 'reselect')):
        add(click(0.045, 0.22, 1.0), vt(name))
    elif name.startswith('enter'):
        add(thud(0.10), vt(name))
    elif name.startswith('type'):
        for i in range(12):
            add(tick(0.075 + random.uniform(-0.015, 0.015)), vt(name) + i * 0.145)

# normalise to a safe level
peak = max(abs(x) for x in buf) or 1.0
gain = 0.5 / peak
pcm = b''.join(struct.pack('<h', int(max(-1, min(1, x * gain)) * 32767)) for x in buf)

wav = (sys.argv[1] if len(sys.argv) > 1 else './rec') + '/sfx.wav'
with wave.open(wav, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm)

out = f'{OUT}/{NAME}-sfx.mp4'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{NAME}-silent.mp4', '-i', wav,
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out], check=True)
print('wrote', out, os.path.getsize(out) // 1024, 'KB; duration', dur)
print('marks vt:', {k: round(vt(k), 2) for k in marks})
