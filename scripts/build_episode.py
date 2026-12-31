#!/usr/bin/env python3
"""Build one episode from the repo alone.

    python3 scripts/build_episode.py ep03                 # record, assemble, sound, narration
    python3 scripts/build_episode.py ep03 --band push     # ... then start the face-band render
    python3 scripts/build_episode.py ep03 --band collect  # ... then collect it and composite
    python3 scripts/build_episode.py ep01 --no-band       # stop before the face band

An episode is defined by tutorial/episodes/<id>.json: the page, its scenario, its voice lines
(each placed at a mark from the recording or at a fixed second), the slot geometry and the
publishing caption. Nothing is read from anywhere but this repo and the vault-held keys, so a
fresh clone builds the same video.

Steps, in order: driver (scripted Chrome) -> assemble (30 fps) -> sfx -> narration track.
With --band: push the lipsync notebook with this episode's photo and narration, or collect the
finished band and composite it into the 918x660 slot.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / 'tutorial'


def sh(cmd, cwd=T):
    print('+', ' '.join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=str(cwd))
    if r.returncode != 0:
        raise SystemExit('failed: %s' % ' '.join(str(c) for c in cmd))


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


HOLD_MAX = 1.5      # longest last-frame hold we accept before calling the recording broken


def hold_last_frame(path, want):
    """The recording is allowed to run a little short; the timeline is not allowed to lose its tail.

    How long the scripted page takes to render depends on the machine, so the same scenario can
    record a second shorter in the cloud than it does locally. When the silent recording comes up
    short of the timeline, hold its last frame until the timeline ends, so the voice and the
    caption clock stay the master clock. A gap wider than HOLD_MAX is not a slow machine, it is a
    broken recording, and holding a still that long would read as a frozen video: that fails.
    """
    path = Path(path)
    got = duration(path)
    gap = want - got
    if gap <= 0.05:
        return got
    if gap > HOLD_MAX:
        raise SystemExit('%s: the recording is %.2fs but the timeline is %.2fs, %.2fs short; '
                         'holding the last frame that long would look wrong. Re-record.'
                         % (path.name, got, want, gap))
    tmp = path.with_name(path.stem + '-held.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(path),
                    '-vf', 'tpad=stop_mode=clone:stop_duration=%.3f' % gap,
                    '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(path)
    print('recording %.2fs is %.2fs short of the timeline; held the last frame to %.2fs'
          % (got, gap, duration(path)), flush=True)
    return duration(path)


def marks(rec):
    meta = json.loads((T / rec / 'meta.json').read_text())
    frames = sorted(meta['frames'], key=lambda f: f['t'])
    first = frames[0]['t']
    return {m['name']: m['t'] - first for m in meta['marks']}


def narration(spec, rec, out_wav):
    """Place every voice line and write one track the band and the mux both use.

    The audio leads. If the episode has a planned timeline, the starts come from it and the
    recording is checked against it; only an episode without a plan falls back to marks.
    """
    plan = T / 'episodes' / ('%s.timeline.json' % spec['id'])
    if plan.is_file():
        tl = json.loads(plan.read_text())
        lines = [(T / 'voice' / l['file'], l['start']) for l in tl['lines']]
    else:
        mk = marks(rec)
        lines = []
        for line in spec['voice']:
            at = line['start'] if 'start' in line else mk[line['mark']] + line.get('offset', 0.0)
            lines.append((T / 'voice' / line['file'], at))
    total = max(a + duration(p) for p, a in lines) + 0.4
    args = ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-t', '%.3f' % total,
            '-i', 'anullsrc=r=48000:cl=mono']
    for p, _ in lines:
        args += ['-i', str(p)]
    parts, labels = [], ['[0:a]']
    for i, (_, at) in enumerate(lines):
        ms = int(round(at * 1000))
        parts.append('[%d:a]aresample=48000,adelay=%d|%d[v%d]' % (i + 1, ms, ms, i))
        labels.append('[v%d]' % i)
    parts.append(''.join(labels) + 'amix=inputs=%d:normalize=0:dropout_transition=0,'
                 'alimiter=limit=0.95[a]' % (len(lines) + 1))
    args += ['-filter_complex', ';'.join(parts), '-map', '[a]', '-c:a', 'pcm_s16le', str(out_wav)]
    subprocess.run(args, check=True)
    for p, at in lines:
        print('  %-28s at %5.2f  %.2fs' % (p.name, at, duration(p)))
    print('narration %.2fs -> %s' % (duration(out_wav), out_wav))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('episode')
    ap.add_argument('--band', choices=['push', 'collect'], default=None)
    ap.add_argument('--no-band', action='store_true')
    ap.add_argument('--narration-only', action='store_true',
                    help='write voice/<ep>-narration.wav and .mp3 from the committed lines and the '
                         'timeline, without recording; the CI build needs those files before it starts')
    a = ap.parse_args()
    spec = json.loads((T / 'episodes' / ('%s.json' % a.episode)).read_text())
    rec = 'rec-%s' % a.episode

    if a.narration_only:
        # the workflow checks for these files before step 1, and step 1 rewrites them, so a new
        # episode needs them committed first. Only the timeline and the line WAVs are involved.
        narration(spec, None, T / 'voice' / ('%s-narration.wav' % a.episode))
        sh(['ffmpeg', '-y', '-v', 'error', '-i', 'voice/%s-narration.wav' % a.episode,
            '-ac', '1', '-ar', '16000', '-b:a', '64k', 'voice/%s-narration.mp3' % a.episode])
        return

    if a.band in (None, 'push'):
        env = dict(os.environ)
        env['EP_TAG'] = spec['id'].replace('ep', '')   # the number on screen comes from the data
        print('+ node driver.mjs %s %s (EP_TAG=%s)' % (spec['page'], spec['scenario'], env['EP_TAG']), flush=True)
        r = subprocess.run(['node', 'driver.mjs', spec['page'], spec['scenario'], './' + rec],
                           cwd=str(T), env=env)
        if r.returncode != 0:
            raise SystemExit('recording failed')
        sh(['python3', 'assemble.py', './' + rec, a.episode])
        plan = T / 'episodes' / ('%s.timeline.json' % a.episode)
        if plan.is_file():
            want = json.loads(plan.read_text())['duration']
            silent = T / 'videos' / ('%s-silent.mp4' % a.episode)
            got = hold_last_frame(silent, want)
            print('%s: recording %.2fs, timeline %.2fs' % (a.episode, got, want), flush=True)
        sh(['python3', str(ROOT / 'scripts' / 'check_captions.py'), a.episode], cwd=ROOT)
        sh(['python3', 'make_audio.py', './' + rec, a.episode])
        narration(spec, rec, T / 'voice' / ('%s-narration.wav' % a.episode))
        if (T / 'episodes' / ('%s.timeline.json' % a.episode)).is_file():
            sh(['python3', str(ROOT / 'scripts' / 'plan_episode.py'), a.episode, '--verify'], cwd=ROOT)
        sh(['ffmpeg', '-y', '-v', 'error', '-i', 'voice/%s-narration.wav' % a.episode,
            '-ac', '1', '-ar', '16000', '-b:a', '64k', 'voice/%s-narration.mp3' % a.episode])
        if a.no_band:
            print('built %s without the face band' % a.episode)
            return

    if a.band == 'push':
        sh(['python3', 'push_lipsync.py', 'push', 'voice/%s-narration.mp3' % a.episode])
        print('band render started for %s; collect it with --band collect' % a.episode)
        return

    if a.band == 'collect':
        band_dir = T / 'band' / a.episode
        sh(['python3', 'push_lipsync.py', 'collect', str(band_dir)])
        # a batched session writes strip_<ep>.mp4; a single session writes the two fixed names
        for cand in (band_dir / ('strip_%s.mp4' % a.episode),
                     band_dir / 'esrgan_strip_1080x960.mp4',
                     band_dir / 'lipsync.mp4'):
            if cand.exists():
                band = cand
                break
        else:
            raise SystemExit('no face band in %s' % band_dir)
        sh(['python3', 'compose_band.py', str(band),
            'videos/%s-silent.mp4' % a.episode,
            'voice/%s-narration.wav' % a.episode,
            '%s/sfx.wav' % rec,
            'videos/%s' % a.episode])
        print('built %s with the face band: videos/%s-final.mp4' % (a.episode, a.episode))


main()
