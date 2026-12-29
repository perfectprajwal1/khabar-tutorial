#!/usr/bin/env python3
"""Plan an episode from its audio: the voice leads and the picture follows.

    python3 scripts/plan_episode.py ep04          # writes tutorial/scenarios/ep04.json + .timeline.json

An episode's beats live in tutorial/episodes/<id>.json as a list, each beat carrying the
actions that happen at its start and the voice line that plays over it (or none). The planner
reads the committed WAV durations and lays the beats out so that every line finishes before
the next beat starts, then writes the scenario the driver runs. No mark in a scenario is ever
hand-written again, and no line is ever shortened to fit a sleep somebody guessed.

The voice sets the pace, not a guessed hold: a beat is as long as its line plus GAP, so the
next line lands GAP after the last word and the reel never sits in dead air between sentences
(ep04 shipped with 2.2-4.0 s gaps because the spec's `hold` overrode the audio). A beat's own
actions still get the room they need, and the last beat stops END_TAIL after the final line so
the reel does not end on silence. `hold` in the episode spec now only sizes a beat that has no
line.

The caption band reads the same timeline, so its windows are re-timed with the lines on every
plan: each caption runs from its own line's start to the next line's start, and the last one to
the end of the reel.

The op-time estimate is only used to decide how much of the hold is left after the actions;
after recording, verify_marks() checks the real marks against the plan and fails loudly.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / 'tutorial'
LEAD = 0.35        # silence between a beat's start and its line
GAP = 0.35         # silence between one line ending and the next line starting
ACTION_PAD = 0.35  # room after a beat's own actions when they outlast its line
END_TAIL = 0.50    # picture after the final line, so the reel does not end on silence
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
    # captions already authored for this episode: the words stay, the windows follow the audio.
    # A new episode has no timeline yet, so the same words can come from `captions` in its spec
    # (one entry per line, an html string or {html, dots}); both routes are re-timed the same way.
    # the episode spec is what a person authored, so its words win; the timeline's own captions
    # are only the fallback for an episode that carries none in its spec
    old_caps = []
    for i, cap in enumerate(spec.get('captions') or []):
        old_caps.append(cap if isinstance(cap, dict) else {'html': cap, 'dots': i})
    plan_file = T / 'episodes' / ('%s.timeline.json' % ep)
    if not old_caps and plan_file.is_file():
        try:
            old_caps = json.loads(plan_file.read_text()).get('captions') or []
        except ValueError:
            old_caps = []

    t = 0.0
    # the caption band is armed from this episode's own timeline, before the clock starts;
    # a scenario without this step records a reel with an empty band on every frame
    scenario = [{'op': 'boot'},
                {'op': 'captions', 'file': 'episodes/%s.timeline.json' % ep}]
    timeline = {'episode': ep, 'lines': [], 'beats': []}
    for i, beat in enumerate(beats):
        last = i == len(beats) - 1
        name = beat['name']
        actions = beat.get('do', [])
        line = beat.get('line')
        line_s = wav_duration(T / 'voice' / line) if line else 0.0
        if line:
            # the line starts LEAD into the beat and the next beat starts where this one ends,
            # so a beat of line_s + GAP puts the next line exactly GAP after this one's last
            # word. The last beat keeps END_TAIL of picture after the voice instead.
            hold = line_s + (LEAD + END_TAIL if last else GAP)
        else:
            hold = beat.get('hold', DEFAULT_HOLD)
        ops = sum(op_seconds(a) for a in actions)
        hold = max(hold, ops + ACTION_PAD)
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
    if old_caps:
        caps = []
        for i, cap in enumerate(old_caps[:len(timeline['lines'])]):
            start = timeline['lines'][i]['start']
            end = (timeline['lines'][i + 1]['start'] if i + 1 < len(timeline['lines'])
                   else timeline['duration'])
            caps.append({'from': round(start, 3), 'to': round(end, 3),
                         'dots': cap.get('dots', i), 'html': cap['html']})
        timeline['captions'] = caps
        if len(old_caps) != len(timeline['lines']):
            print('  %d captions for %d lines: only the first %d were re-timed'
                  % (len(old_caps), len(timeline['lines']), len(caps)))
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
