import json, os, subprocess, shutil, math, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else './rec'
NAME = sys.argv[2] if len(sys.argv) > 2 else 'episode'
meta = json.load(open(f'{OUT}/meta.json'))
frames = meta['frames']
frames.sort(key=lambda f: f['t'])
t_first = frames[0]['t']
rel = [{'name': f['name'], 't': f['t'] - t_first} for f in frames]
total = rel[-1]['t']
FPS = 30
n = int(math.floor(total * FPS)) + 1

seq = f'{OUT}/seq'
shutil.rmtree(seq, ignore_errors=True)
os.makedirs(seq)

j = 0
for k in range(n):
    t = k / FPS
    while j + 1 < len(rel) and rel[j + 1]['t'] <= t:
        j += 1
    src = f"{OUT}/frames/{rel[j]['name']}"
    dst = f'{seq}/{k+1:05d}.jpg'
    os.symlink(os.path.abspath(src), dst)

print('output frames', n, 'source frames', len(rel), 'duration', n / FPS)

out = f'./videos/{NAME}-silent.mp4'
os.makedirs('./videos', exist_ok=True)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{seq}/%05d.jpg',
                '-vf', 'scale=1080:1920:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart', out], check=True)
print('wrote', out, os.path.getsize(out) // 1024, 'KB')

# marks in video time
t0 = meta['t0']
print('marks:', {m['name']: round(m['t'] - t0 + (t0 - t_first), 2) for m in meta['marks']})
print('offset first_frame-T0:', round(t_first - t0, 3))
