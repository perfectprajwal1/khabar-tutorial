#!/usr/bin/env python3
"""Generate the episode's narration, one WAV per line, on the news reels' own voice route.

Same as the brain: gemini-2.5-flash-preview-tts, voice Sadachbia, one request per line, a
"[DELIVERY ONLY, DO NOT SPEAK: ...]" direction in front of the Nepali text. The key is read
from a private file and never printed.

    python3 make_voice.py ep03            # every line in scenarios/ep03.voice.json
    python3 make_voice.py ep03 --only L1  # one line
"""
import base64, json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

MODEL = os.environ.get('GEMINI_TTS_MODEL', 'gemini-2.5-flash-preview-tts')
VOICE = os.environ.get('GEMINI_TTS_VOICE', 'Sadachbia')
KEY_FILE = os.environ.get('GEMINI_KEY_FILE', '/home/sandbox/.vault/gemini-api-key/password')
OUT = Path('voice')

TONES = {
    'warm': 'Say this in a warm, clear, encouraging tone, like a friendly Nepali teacher explaining something simply:',
    'neutral': 'Say this in a calm, clear, neutral tone, like a friendly Nepali teacher explaining something simply:',
    'serious': 'Say this in a steady, careful tone, like a Nepali teacher pointing out a mistake to watch for:',
}


def key():
    k = os.environ.get('GEMINI_API_KEY', '').strip()
    if not k:
        k = Path(KEY_FILE).read_text().strip()
    return k


def speech(text, tone='neutral'):
    prompt = ('Read the following Nepali paragraph VERBATIM, in a clear Nepali presenter voice. '
              'Bracketed DELIVERY ONLY lines are stage directions, NOT narration: never speak them. '
              'Emotion is only in delivery; keep every narration word unchanged.\n\n'
              '[DELIVERY ONLY, DO NOT SPEAK: %s]\n%s' % (TONES[tone], text))
    body = json.dumps({
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {
            'responseModalities': ['AUDIO'],
            'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': VOICE}}},
        },
    }).encode()
    req = urllib.request.Request(
        'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s' % (MODEL, key()),
        data=body, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit('TTS failed %s: %s' % (e.code, e.read()[:400].decode('utf-8', 'replace')))
    parts = []
    for cand in data.get('candidates') or []:
        for p in (cand.get('content') or {}).get('parts') or []:
            inline = p.get('inlineData') or {}
            if inline.get('data'):
                parts.append(base64.b64decode(inline['data']))
    if not parts:
        raise SystemExit('TTS returned no audio: %s' % json.dumps(data)[:400])
    return b''.join(parts)


def main():
    ep = sys.argv[1] if len(sys.argv) > 1 else 'ep03'
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    spec = json.loads(Path('scenarios/%s.voice.json' % ep).read_text())
    OUT.mkdir(exist_ok=True)
    for line in spec['lines']:
        name = line['id']
        if only and name != only:
            continue
        dst = OUT / ('%s-%s.wav' % (ep, name))
        pcm = speech(line['text'], line.get('tone', 'neutral'))
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 's16le', '-ar', '24000', '-ac', '1',
                        '-i', '-', str(dst)], input=pcm, check=True)
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                    '-of', 'csv=p=0', str(dst)], capture_output=True, text=True).stdout.strip())
        slot = line['end'] - line['start']
        flag = 'OVER' if dur > slot - 0.05 else 'ok'
        print('%s  %.2fs  slot %.2fs (%.2f-%.2f)  %s' % (name, dur, slot, line['start'], line['end'], flag), flush=True)


main()
