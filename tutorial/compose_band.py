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


def main():
    band, top, narr, sfx, out = sys.argv[1:6]
    m = Path('/tmp/band_mask.png')
    mask(m)
    # inputs: 0 top video, 1 narration, 2 sfx, 3 band, 4 mask
    vf = (
        '[3:v]scale=%d:-2:flags=lanczos,crop=%d:%d:0:(ih-%d)/2[band];'
        '[band][4:v]alphamerge[bandm];'
        '[0:v][bandm]overlay=%d:%d:format=auto[v];'
        '[2:a]volume=0.40[fx];'
        '[1:a]volume=1.0[vo];'
        '[vo][fx]amix=inputs=2:normalize=0:dropout_transition=0,alimiter=limit=0.95,volume=-1.2dB[a]'
        % (SLOT_W, SLOT_W, SLOT_H, SLOT_H, SLOT_X, SLOT_Y)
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
