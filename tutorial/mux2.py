import json, subprocess, os, sys

REC = sys.argv[1] if len(sys.argv) > 1 else './rec'
NAME = sys.argv[2] if len(sys.argv) > 2 else 'episode'
OUT = './videos'

meta = json.load(open(f'{REC}/meta.json'))
frames = sorted(meta['frames'], key=lambda f: f['t'])
t_first = frames[0]['t']
marks = {m['name']: m['t'] - t_first for m in meta['marks']}
print('marks:', {k: round(v, 2) for k, v in marks.items()})

V = [
    ('/downloads/speech-20261226-105704-9a04f859.wav', 0.15),
    ('/downloads/speech-20261226-105706-476fb91c.wav', marks['clickF2'] + 0.10),
    ('/downloads/speech-20261226-105710-12190609.wav', marks['enter1'] + 0.50),
    ('/downloads/speech-20261226-105712-fa686999.wav', marks['reselectF2'] + 0.30),
    ('/downloads/speech-20261226-105715-37eea774.wav', marks['clickE2'] + 0.20),
    ('/downloads/speech-20261226-105718-f3917f24.wav', marks['enterWrong'] + 2.30),
]
for p, t in V:
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                             capture_output=True, text=True).stdout.strip())
    print(f'{os.path.basename(p)} at {t:5.2f} -> ends {t+d:5.2f} ({d:.2f}s)')

args = ['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{NAME}-sfx.mp4', '-i', f'{REC}/sfx.wav']
for p, _ in V:
    args += ['-i', p]
n = len(V)
parts = ['[1:a]volume=0.40[sfx]']
labels = ['[sfx]']
for i, (p, t) in enumerate(V):
    ms = int(round(t * 1000))
    parts.append(f'[{i+2}:a]aresample=48000,adelay={ms}|{ms},volume=1.0[v{i}]')
    labels.append(f'[v{i}]')
parts.append(''.join(labels) + f'amix=inputs={n+1}:normalize=0:dropout_transition=0,alimiter=limit=0.95,volume=-1.2dB[a]')
out = f'{OUT}/{NAME}-final.mp4'
args += ['-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[a]', '-c:v', 'copy',
         '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out]
subprocess.run(args, check=True)
print('wrote', out, os.path.getsize(out) // 1024, 'KB')
