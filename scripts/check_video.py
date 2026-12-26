#!/usr/bin/env python3
"""Frame-level QC for a finished episode. Every frame is decoded; nothing is sampled.

    python3 scripts/check_video.py tutorial/videos/ep03-flat-final.mp4 \
        --expect-band none --timeline tutorial/episodes/ep03.timeline.json \
        --narration tutorial/voice/ep03-narration.wav

What it looks at:
  1. dropout frames   - a frame far darker than the episode's own median (the design is dark on
                        purpose, so the test is relative, not absolute), and frozen runs where
                        consecutive frames are identical for longer than --freeze seconds.
  2. edges            - anything bright in the outer ring of the frame, which means text or a
                        card is touching or crossing the edge.
  3. safe areas       - how much of the top and bottom strips that TikTok's UI covers carries
                        bright content. Reported as coverage, not a failure: the approved design
                        deliberately puts the brand line and the footer there.
  4. the face slot    - with --expect-band present every frame of the slot must carry detail;
                        with --expect-band none the slot must be flat and empty on every frame.
  5. audio            - each voice line starts within --tolerance of its planned mark, no line
                        overlaps the next, no gap inside the episode is longer than --max-gap,
                        and the peak level is inside a sane band.

Frame numbers are 1-based and reported for every flag, with the run they belong to.
"""
import argparse, json, subprocess, sys
from pathlib import Path

SLOT = (81, 1160, 918, 660)     # x, y, w, h on the 1080x1920 frame
SW, SH = 270, 480               # decode size for the frame pass


def decode(video):
    """Yield (index, frame_bytes) at SW x SH greyscale, every frame."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', video, '-vf', 'scale=%d:%d' % (SW, SH),
                          '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    size = SW * SH
    i = 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        i += 1
        yield i, buf
    p.stdout.close()
    p.wait()


def stats(buf):
    n = len(buf)
    total = sum(buf)
    mean = total / n
    sq = sum(b * b for b in buf)
    std = max(0.0, sq / n - mean * mean) ** 0.5
    return mean, std


def ring_max(buf, ring=2):
    best = 0
    for y in range(SH):
        row = buf[y * SW:(y + 1) * SW]
        if y < ring or y >= SH - ring:
            best = max(best, max(row))
        else:
            best = max(best, max(row[:ring]), max(row[-ring:]))
    return best


def strip_max(buf, y0, y1):
    return max(buf[y0 * SW:y1 * SW])


def slot_stats(buf):
    x, y, w, h = SLOT
    x0, y0 = int(x * SW / 1080), int(y * SH / 1920)
    x1, y1 = int((x + w) * SW / 1080), int((y + h) * SH / 1920)
    vals = []
    for yy in range(y0, y1):
        vals.extend(buf[yy * SW + x0: yy * SW + x1])
    if not vals:
        return 0.0, 0.0
    mean = sum(vals) / len(vals)
    std = max(0.0, sum(v * v for v in vals) / len(vals) - mean * mean) ** 0.5
    return mean, std


def hash_of(buf):
    # 27x48 downsample: coarse enough to ignore encoder noise, fine enough to catch a change
    out = bytearray()
    for y in range(0, SH, 10):
        for x in range(0, SW, 10):
            out.append(buf[y * SW + x])
    return bytes(out)


def audio_report(video, narration, timeline, tolerance, max_gap):
    rep = {'lines': [], 'flags': [], 'peak_db': None, 'silences': []}
    if narration and Path(narration).is_file():
        p = subprocess.run(['ffmpeg', '-v', 'info', '-i', narration, '-af',
                            'silencedetect=noise=-40dB:d=0.25', '-f', 'null', '-'],
                           capture_output=True, text=True)
        starts = []
        for line in p.stderr.splitlines():
            if 'silence_end' in line:
                try:
                    starts.append(float(line.split('silence_end:')[1].split('|')[0]))
                except ValueError:
                    pass
            if 'silence_start' in line and 'silence_end' not in line:
                try:
                    rep['silences'].append(('start', float(line.split('silence_start:')[1].split()[0])))
                except ValueError:
                    pass
        if timeline:
            tl = json.loads(Path(timeline).read_text())
            plan = [l['start'] for l in tl['lines']]
            for i, want in enumerate(plan):
                got = min(starts, key=lambda s: abs(s - want)) if starts else None
                delta = None if got is None else round(got - want, 2)
                ok = delta is not None and abs(delta) <= tolerance
                rep['lines'].append({'line': i + 1, 'planned': want, 'heard': got,
                                     'delta_s': delta, 'ok': ok})
                if not ok:
                    rep['flags'].append('line %d starts at %s, planned %.2f (tolerance %.2fs)'
                                        % (i + 1, got, want, tolerance))
            for a, b in zip(tl['lines'], tl['lines'][1:]):
                if b['start'] < a['end']:
                    rep['flags'].append('line %s overlaps line %s' % (a['file'], b['file']))
            gaps = []
            for a, b in zip(tl['lines'], tl['lines'][1:]):
                gaps.append(round(b['start'] - a['end'], 2))
            long_gaps = [g for g in gaps if g > max_gap]
            rep['gaps'] = gaps
            if long_gaps:
                rep['flags'].append('gaps over %.1fs inside the episode: %s' % (max_gap, long_gaps))
    p = subprocess.run(['ffmpeg', '-v', 'info', '-i', video, '-af', 'astats=metadata=1:reset=0',
                        '-f', 'null', '-'], capture_output=True, text=True)
    for line in p.stderr.splitlines():
        if 'Peak level dB' in line:
            try:
                rep['peak_db'] = float(line.split(':')[-1])
            except ValueError:
                pass
    if rep['peak_db'] is not None and not (-6.0 <= rep['peak_db'] <= -0.1):
        rep['flags'].append('peak level %.1f dB is outside -6..-0.1 dB' % rep['peak_db'])
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--expect-band', choices=['present', 'none'], default='none')
    ap.add_argument('--timeline')
    ap.add_argument('--narration')
    ap.add_argument('--freeze', type=float, default=4.5)
    ap.add_argument('--tolerance', type=float, default=0.35)
    ap.add_argument('--max-gap', type=float, default=3.5)
    ap.add_argument('--json-out')
    a = ap.parse_args()

    means, hashes = [], []
    edge_hits, bottom_hits, top_hits = [], [], []
    slot_flat, slot_empty = [], []
    for i, buf in decode(a.video):
        m, s = stats(buf)
        means.append(m)
        hashes.append(hash_of(buf))
        if ring_max(buf) > 90:
            edge_hits.append(i)
        if strip_max(buf, int(SH * (1920 - 200) / 1920), SH) > 90:
            bottom_hits.append(i)
        if strip_max(buf, 0, int(SH * 220 / 1920)) > 90:
            top_hits.append(i)
        sm, ss = slot_stats(buf)
        slot_flat.append(sm)
        slot_empty.append(ss)

    n = len(means)
    if n == 0:
        raise SystemExit('no frames decoded from %s' % a.video)
    med = sorted(means)[n // 2]

    flags = []
    dark = [i + 1 for i, m in enumerate(means) if m < med * 0.45]
    if dark:
        flags.append('dropout frames (mean < 45%% of the episode median %.1f): %s'
                     % (med, dark[:40]))

    # frozen runs: identical consecutive frames
    runs, start = [], 1
    for i in range(1, n):
        if hashes[i] != hashes[i - 1]:
            if (i + 1 - start) / 30.0 > a.freeze:
                runs.append((start, i, round((i + 1 - start) / 30.0, 2)))
            start = i + 1
    if (n + 1 - start) / 30.0 > a.freeze:
        runs.append((start, n, round((n + 1 - start) / 30.0, 2)))
    if runs:
        flags.append('frozen runs longer than %.1fs: %s' % (a.freeze, runs))

    if edge_hits:
        flags.append('content in the outer ring on %d frames, first: %s'
                     % (len(edge_hits), edge_hits[:30]))

    if a.expect_band == 'present':
        bad = [i + 1 for i, s in enumerate(slot_empty) if s < 4.0]
        if bad:
            flags.append('face slot looks empty (std < 4) on %d frames, first: %s'
                         % (len(bad), bad[:30]))
    else:
        bad = [i + 1 for i, (m, s) in enumerate(zip(slot_flat, slot_empty)) if s > 6.0 or m > 45]
        if bad:
            flags.append('slot region is not empty on %d frames, first: %s'
                         % (len(bad), bad[:30]))

    aud = audio_report(a.video, a.narration, a.timeline, a.tolerance, a.max_gap)
    flags.extend(aud['flags'])

    report = {
        'video': a.video, 'frames': n, 'fps': 30,
        'seconds': round(n / 30.0, 2),
        'median_luma': round(med, 1),
        'edge_coverage_frames': len(edge_hits),
        'top_strip_frames_with_content': len(top_hits),
        'bottom_strip_frames_with_content': len(bottom_hits),
        'slot_expectation': a.expect_band,
        'slot_detail_min': round(min(slot_empty), 2),
        'audio': aud,
        'flags': flags,
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print('\n%d frames, %.1fs, %d flags' % (n, n / 30.0, len(flags)))
    for f in flags:
        print('  FLAG ' + f)
    if not flags:
        print('  nothing flagged')


main()
