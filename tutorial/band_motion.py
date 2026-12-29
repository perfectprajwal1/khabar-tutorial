"""Give the lip-sync band real motion before it is composited.

SoulX-FlashHead animates the mouth and nothing else: the head, the collar and the
glasses sit in the same pixels for the whole reel, which reads as a photograph under a
screen recording (pk's note on ep05). This cuts the band into one segment per caption
window and gives each segment its own slow zoom ramp plus a small offset, so the framing
never holds still for more than a few seconds and every cut lands where the caption
changes anyway.

    python3 band_motion.py BAND OUT [TIMELINE]

`TIMELINE` is episodes/<ep>.timeline.json; without it the band is cut into equal
segments. Output is the slot size (918x660), ready for compose_band.py.
"""
import json, subprocess, sys
from pathlib import Path

FPS = 25
W, H = 918, 660
# per segment: (zoom start, zoom end, dx, dy) in output pixels. The ramps alternate
# direction so no two neighbours drift the same way.
MOVES = [
    (0.850, 0.872, 0, 0),
    (0.890, 0.866, 10, -14),
    (0.856, 0.880, -8, 12),
    (0.902, 0.878, 14, -10),
    (0.862, 0.884, -12, 8),
    (0.892, 0.868, 8, -16),
    (0.858, 0.882, -10, 14),
    (0.884, 0.906, 12, -8),
]


def probe(path):
    return float(subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
        capture_output=True, text=True).stdout.strip())


def bounds_for(timeline, dur):
    if timeline and Path(timeline).is_file():
        tl = json.loads(Path(timeline).read_text())
        b = [0.0] + [round(c['to'], 3) for c in tl.get('captions', [])]
    else:
        b = []
    if len(b) < 2:
        step, n = 4.5, 0
        b = [0.0]
        while b[-1] + step < dur:
            n += 1
            b.append(round(n * step, 3))
    b.append(dur)
    return [x for x in b if x < dur] + [dur]


def motion_plate(band, timeline, out):
    """Write a 918x660 copy of `band` whose framing drifts across its length."""
    band, out = Path(band), Path(out)
    dur = probe(band)
    b = bounds_for(timeline, dur)
    work = out.parent / ('%s-seg' % out.stem)
    work.mkdir(parents=True, exist_ok=True)
    parts = []
    for i in range(len(b) - 1):
        a, z = b[i], b[i + 1]
        if z - a < 0.2:
            continue
        z0, z1, dx, dy = MOVES[i % len(MOVES)]
        n = max(2, int(round((z - a) * FPS)))
        vf = ('zoompan=z=%.4f+(%.4f-%.4f)*on/%d:x=(iw-ow/zoom)/2+%d:y=(ih-oh/zoom)/2+%d'
              ':d=1:s=%dx%d:fps=%d' % (z0, z1, z0, n - 1, dx, dy, W, H, FPS))
        seg = work / ('s%02d.mp4' % i)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % a, '-to', '%.3f' % z,
                        '-i', str(band), '-vf', vf, '-an',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '16',
                        '-pix_fmt', 'yuv420p', str(seg)], check=True)
        parts.append(seg)
    lst = work / 'list.txt'
    lst.write_text(''.join("file '%s'\n" % p.resolve() for p in parts))
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                    '-an', '-t', '%.3f' % dur, '-c:v', 'libx264', '-preset', 'medium',
                    '-crf', '16', '-pix_fmt', 'yuv420p', str(out)], check=True)
    return out


if __name__ == '__main__':
    print(motion_plate(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else None, sys.argv[2]))
