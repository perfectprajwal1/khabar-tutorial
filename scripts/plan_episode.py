#!/usr/bin/env python3
"""Plan an episode from its audio: the voice leads and the picture follows.

    python3 scripts/plan_episode.py ep04          # writes tutorial/scenarios/ep04.json + .timeline.json

An episode's beats live in tutorial/episodes/<id>.json as a list, each beat carrying the
actions that happen at its start, the voice line that plays over it (or none), and the minimum
hold. The planner reads the committed WAV durations and lays the beats out so that every line
finishes before the next beat starts, then writes the scenario the driver runs. No mark in a
scenario is ever hand-written again, and no line is ever shortened to fit a sleep somebody
guessed.

The op-time estimate is only used to decide how much of the hold is left after the actions;
after recording, verify_marks() checks the real marks against the plan and fails loudly.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / 'tutorial'
LEAD = 0.35        # silence between a beat's start and its line
TAIL = 0.40        # silence required after a line before the next beat
DEFAULT_HOLD = 0.9


def wav_duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True).stdout
    d = float(out.strip() or 0)
    if d <= 0:
        raise SystemExit('no duration for %s' % path)
    return d


def op_seconds(op):
    kind = op['op']
    if kind == 'move':
        return op.get('dur', 650) / 1000.0 + 0.1
    if kind == 'type':
        return len(op['text']) * op.get('delay', 110) / 1000.0
    if kind == 'drag':
        return op.get('dur', 900) / 1000.0 + 0.1
    if kind == 'sleep':
        return op['ms'] / 1000.0
    return 0.05


def plan(ep):
    spec = json.loads((T / 'episodes' / ('%s.json' % ep)).read_text())
    beats = spec.get('beats')
    if not beats:
        raise SystemExit('%s has no beats; nothing to plan' % ep)
    t = 0.0
    scenario = [{'op': 'boot'}]
    timeline = {'episode': ep, 'lines': [], 'beats': []}
    for beat in beats:
        name = beat['name']
        actions = beat.get('do', [])
        line = beat.get('line')
        line_s = wav_duration(T / 'voice' / line) if line else 0.0
        need = (LEAD + line_s + TAIL) if line else beat.get('hold', DEFAULT_HOLD)
        hold = max(beat.get('hold', DEFAULT_HOLD), need)
        ops = sum(op_seconds(a) for a in actions)
        if ops > hold:
            raise SystemExit('%s: beat %s needs %.2fs of actions but its audio slot is %.2fs'
                             % (ep, name, ops, hold))
        for a in actions:
            scenario.append(a)
        scenario.append({'op': 'sleep', 'ms': int(round((hold - ops) * 1000))})
        if line:
            timeline['lines'].append({'file': line, 'start': round(t + LEAD, 3),
                                      'end': round(t + LEAD + line_s, 3)})
        timeline['beats'].append({'name': name, 'start': round(t, 3),
                                  'end': round(t + hold, 3)})
        t += hold
    timeline['duration'] = round(t, 3)
    (T / 'scenarios' / ('%s.json' % ep)).write_text(json.dumps(scenario, ensure_ascii=False, indent=2))
    (T / 'episodes' / ('%s.timeline.json' % ep)).write_text(json.dumps(timeline, ensure_ascii=False, indent=1))
    print('%s: %d beats, %.2fs, %d lines -> scenarios/%s.json'
          % (ep, len(beats), t, len(timeline['lines']), ep))
    for b, l in zip(timeline['beats'], timeline['lines'] + [None] * len(timeline['beats'])):
        if l:
            print('  %-14s %5.2f-%-5.2f  line %s %5.2f-%-5.2f'
                  % (b['name'], b['start'], b['end'], l['file'], l['start'], l['end']))
    return timeline


def verify_marks(ep):
    """After recording: does the picture still match the plan the audio was built on?"""
    tl = json.loads((T / 'episodes' / ('%s.timeline.json' % ep)).read_text())
    meta = json.loads((T / ('rec-%s' % ep) / 'meta.json').read_text())
    frames = sorted(meta['frames'], key=lambda f: f['t'])
    first = frames[0]['t']
    real = {m['name']: m['t'] - first for m in meta['marks']}
    bad = []
    for beat in tl['beats']:
        if beat['name'] in real and abs(real[beat['name']] - beat['start']) > 0.5:
            bad.append('%s planned %.2f, recorded %.2f' % (beat['name'], beat['start'], real[beat['name']]))
    if bad:
        raise SystemExit('picture drifted from the audio plan:\n  ' + '\n  '.join(bad))
    print('%s: marks match the plan within 0.5s' % ep)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('usage: plan_episode.py <ep> [--verify]')
    if '--verify' in sys.argv:
        verify_marks(sys.argv[1])
    else:
        plan(sys.argv[1])
