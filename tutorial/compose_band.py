#!/usr/bin/env python3
"""Composite the lip-synced face band into the tutorial layout and mux the episode audio.

    python3 compose_band.py BAND TOP_SILENT NARRATION SFX OUTBASE

    python3 compose_band.py band/esrgan_strip_1080x960.mp4 videos/ep03-silent.mp4 \
        voice/ep03-narration.wav rec-ep03/sfx.wav videos/ep03

The slot is 918x660 at x 81, y 1160 on the 1080x1920 frame (the layout pk marked). The band
is scaled uniformly to 918 wide (918x816), centre-cropped to 660 tall, given the slot's
18 px rounded corners, and laid in. Nothing is stretched.
"""
import subprocess, sys
from pathlib import Path

SLOT_W, SLOT_H, SLOT_X, SLOT_Y, RADIUS = 918, 660, 81, 1160, 18


def mask(path):
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (SLOT_W, SLOT_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, SLOT_W - 1, SLOT_H - 1], radius=RADIUS, fill=(255, 255, 255, 255))
    im.save(path)


def probe(path):
    """(duration, width, height) or (0, 0, 0) when there is no usable video stream."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                        '-show_entries', 'stream=width,height:format=duration',
                        '-of', 'json', str(path)], capture_output=True, text=True)
    try:
        import json as _j
        d = _j.loads(r.stdout or '{}')
        st = (d.get('streams') or [{}])[0]
        return float((d.get('format') or {}).get('duration') or 0), int(st.get('width') or 0), int(st.get('height') or 0)
    except Exception:
        return 0.0, 0, 0


def main():
    band, top, narr, sfx, out = sys.argv[1:6]
    # fail closed: no band, an unreadable band, or a band that does not cover the narration is
    # not a video we publish. Silence here would ship an episode with an empty face slot.
    if not Path(band).is_file():
        raise SystemExit('refusing to composite: no face band at %s' % band)
    bd, bw, bh = probe(band)
    nd, _, _ = probe(narr)
    if bw == 0 or bh == 0 or bd <= 0:
        raise SystemExit('refusing to composite: %s has no usable video stream' % band)
    if abs(bd - nd) > 0.25:
        raise SystemExit('refusing to composite: band is %.2fs but the narration is %.2fs'
                         % (bd, nd))
    # the model moves the mouth only, so the band is given real motion before it goes in:
    # one slow zoom ramp per caption window, cut where the caption changes
    ep = Path(band).parent.name
    tl = Path(__file__).resolve().parent / 'episodes' / ('%s.timeline.json' % ep)
    plate = Path('/tmp/band_plate_%s.mp4' % ep)
    from band_motion import motion_plate
    motion_plate(band, tl if tl.is_file() else None, plate)
    band = str(plate)
    m = Path('/tmp/band_mask.png')
    mask(m)
    # inputs: 0 top video, 1 narration, 2 sfx, 3 band, 4 mask
    # the voice is the clock: a top track shorter than the narration holds its last frame
    td, _, _ = probe(top)
    pad = max(0.0, nd - td)
    vf = (
        '[0:v]tpad=stop_mode=clone:stop_duration=%.3f[top];'
        '[3:v]scale=%d:-2:flags=lanczos,crop=%d:%d:0:(ih-%d)/2[band];'
        '[band][4:v]alphamerge[bandm];'
        '[top][bandm]overlay=%d:%d:format=auto[v];'
        '[2:a]volume=0.40[fx];'
        '[1:a]volume=1.0[vo];'
        '[vo][fx]amix=inputs=2:normalize=0:dropout_transition=0,alimiter=limit=0.95,volume=-1.2dB[a]'
        % (pad, SLOT_W, SLOT_W, SLOT_H, SLOT_H, SLOT_X, SLOT_Y)
    )
    cmd = ['ffmpeg', '-y', '-v', 'error', '-i', top, '-i', narr, '-i', sfx, '-i', band, '-i', str(m),
           '-filter_complex', vf, '-map', '[v]', '-map', '[a]',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p',
           '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out + '-final.mp4']
    subprocess.run(cmd, check=True)
    dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', out + '-final.mp4'], capture_output=True, text=True).stdout.strip()
    print('wrote %s-final.mp4  %ss  %d KB' % (out, dur, Path(out + '-final.mp4').stat().st_size // 1024))


main()
