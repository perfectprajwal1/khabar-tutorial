#!/usr/bin/env python3
"""Check the caption band against the voice, on the frames.

    python3 scripts/check_captions.py ep03

The band and the voice read one clock: tutorial/episodes/<ep>.timeline.json. This checks that
the clock is honest and that the picture obeys it.

  1. every caption window covers its own voice line,
  2. no gap between the first line and the end of the last one,
  3. on the frames: at each line's start + 0.2s the band is not empty, and it reads
     differently from the caption before it.

The band is checked in the pixels, not in the DOM, so a caption that fires and is cleared
again (the old showEndCard bug) fails here. Fails the build; it never warns.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / 'tutorial'

# #caption sits at 56,1144 in the page (968 wide, min 210 tall) and the page is drawn at
# 0.85 inside #top, which is offset 81 px on the x axis. That is this rectangle on the frame.
BAND = (126, 970, 830, 180)      # x, y, w, h
SAMPLE_DELAY = 0.2               # a caption is read this long after its line starts
BRIGHT = 110                     # a band with text has pixels above this; an empty one has none
MIN_INK = 0.004                  # fraction of the band that must be ink
MIN_CHANGE = 3.0                 # mean absolute difference of the block signature


def band_at(video, t):
    """(ink fraction, 16x4 block signature) for the caption band at time t."""
    x, y, w, h = BAND
    out = subprocess.run(
        ['ffmpeg', '-v', 'error', '-ss', '%.3f' % t, '-i', str(video), '-frames:v', '1',
         '-vf', 'crop=%d:%d:%d:%d' % (w, h, x, y), '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
        capture_output=True)
    buf = out.stdout
    if len(buf) < w * h:
        raise SystemExit('no frame at %.2fs in %s' % (t, video))
    ink = sum(1 for v in buf if v > BRIGHT) / float(w * h)
    sig = []
    for by in range(4):
        for bx in range(16):
            x0, x1 = bx * w // 16, (bx + 1) * w // 16
            y0, y1 = by * h // 4, (by + 1) * h // 4
            tot = 0
            for yy in range(y0, y1):
                row = buf[yy * w + x0: yy * w + x1]
                tot += sum(row)
            sig.append(tot / float((x1 - x0) * (y1 - y0)))
    return ink, sig


def main():
    ep = sys.argv[1] if len(sys.argv) > 1 else 'ep03'
    tl = json.loads((T / 'episodes' / ('%s.timeline.json' % ep)).read_text())
    lines, caps = tl['lines'], tl['captions']
    video = T / 'videos' / ('%s-silent.mp4' % ep)
    if not video.is_file():
        raise SystemExit('no frames to check: %s is missing' % video)

    bad = []
    if len(caps) != len(lines):
        bad.append('%d captions for %d voice lines' % (len(caps), len(lines)))
    for i, (l, c) in enumerate(zip(lines, caps)):
        if c['from'] > l['start'] + 1e-6 or c['to'] < l['end'] - 1e-6:
            bad.append('caption %d (%.2f-%.2f) does not cover its line %s (%.2f-%.2f)'
                       % (i, c['from'], c['to'], l['file'], l['start'], l['end']))
    if caps and caps[0]['from'] > lines[0]['start'] + 1e-6:
        bad.append('the band is empty before the first line')
    for a, b in zip(caps, caps[1:]):
        if b['from'] - a['to'] > 1e-6:
            bad.append('gap in the band: %.2f-%.2f has no caption' % (a['to'], b['from']))
    if caps and caps[-1]['to'] < lines[-1]['end'] - 1e-6:
        bad.append('the last caption ends %.2f, before the last line ends %.2f'
                   % (caps[-1]['to'], lines[-1]['end']))

    prev = None
    print('%-5s %6s %6s %8s %8s  %s' % ('cap', 'from', 'to', 'ink', 'change', 'reads'))
    for i, c in enumerate(caps):
        t = c['from'] + SAMPLE_DELAY
        ink, sig = band_at(video, t)
        change = 0.0 if prev is None else sum(abs(a - b) for a, b in zip(sig, prev)) / len(sig)
        text = c['html'].replace('<b>', '').replace('</b>', '').replace('<code>', '') \
                         .replace('</code>', '').replace('&gt;', '>')
        print('%-5d %6.2f %6.2f %8.4f %8.2f  %s' % (i, c['from'], c['to'], ink, change, text[:46]))
        if ink < MIN_INK:
            bad.append('caption %d is not on the frame at %.2fs (ink %.4f)' % (i, t, ink))
        if i and change < MIN_CHANGE:
            bad.append('caption %d at %.2fs reads the same as the one before it' % (i, t))
        prev = sig

    if bad:
        raise SystemExit('%s: the caption band does not follow the voice:\n  ' % ep + '\n  '.join(bad))
    print('%s: %d captions, each on its own line, none missing' % (ep, len(caps)))


main()
