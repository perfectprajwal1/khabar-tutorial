#!/usr/bin/env python3
"""Push the tutorial presenter kernel, poll it and collect its output.

    KAGGLE_API_TOKEN=... python3 tutorial/push_echomimic.py push [--full]
    KAGGLE_API_TOKEN=... python3 tutorial/push_echomimic.py status
    KAGGLE_API_TOKEN=... python3 tutorial/push_echomimic.py collect OUTDIR

The token comes from the owner's vault into a private file; it is read here and never
printed. Everything the kernel needs is embedded in the code it pushes: the studio still,
the narration and the three gesture clips, so no dataset is touched.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = 'https://www.kaggle.com/api/v1'
OWNER, SLUG = 'prajwalkarkipk', 'khabar-tutorial-echomimic'
ROOT = Path(__file__).resolve().parent.parent
FACE = ROOT / 'tutorial' / 'face'
TEMPLATE = ROOT / 'kaggle' / 'pk_tutorial_echomimic.py'

TIMELINE = {
    'lines': [[0.15, 5.67], [7.35, 10.55], [13.43, 22.63], [22.64, 26.84], [30.46, 39.22], [43.19, 47.51]],
    'shots': [[0.0, 6.51], [6.51, 11.99], [11.99, 28.65], [28.65, 41.20], [41.20, 49.17]],
    'cuts': [[5.67, 7.35], [10.55, 13.43], [26.84, 30.46], [39.22, 43.19]],
}


def token():
    tok = os.environ.get('KAGGLE_API_TOKEN', '').strip()
    if not tok:
        raise SystemExit('no KAGGLE_API_TOKEN in the environment')
    return tok


def call(path, method='GET', body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={'Authorization': 'Bearer ' + token(),
                                          'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        body = e.read()[:600].decode('utf-8', 'replace')
        raise SystemExit('%s %s -> %s %s\n%s' % (method, path, e.code, e.reason, body))


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def build_code(full=False):
    code = TEMPLATE.read_text(encoding='utf-8')
    for placeholder, path in (('@@PHOTO@@', FACE / 'photo_small.jpg'),
                              ('@@VOICE@@', FACE / 'narration.ogg'),
                              ('@@G1@@', FACE / 'g1_md.mp4'),
                              ('@@G2@@', FACE / 'g2_md.mp4'),
                              ('@@G3@@', FACE / 'g3_md.mp4')):
        code = code.replace(placeholder, b64(path))
    code = code.replace('@@TIMELINE@@', json.dumps(TIMELINE))
    if full:
        code = code.replace("PROBE = os.environ.get('PROBE', '1') == '1'",
                            "PROBE = os.environ.get('PROBE', '0') == '1'")
    return code


def push(full=False):
    code = build_code(full)
    print('code size %.2f MB' % (len(code) / 1e6))
    body = {'slug': '%s/%s' % (OWNER, SLUG), 'newTitle': 'Khabar tutorial echomimic',
            'text': code, 'language': 'python', 'kernelType': 'script',
            'isPrivate': True, 'enableGpu': True, 'enableTpu': False, 'enableInternet': True,
            'datasetDataSources': [], 'kernelDataSources': [], 'competitionDataSources': [],
            'modelDataSources': [], 'categoryIds': [], 'dockerImagePinningType': 'original'}
    status, answer = call('/kernels/push', 'POST', body)
    print('push', status, json.dumps(answer)[:200])
    return status == 200


def status():
    _, answer = call('/kernels/status?userName=%s&kernelSlug=%s' % (OWNER, SLUG))
    print(json.dumps(answer))
    return answer.get('status')


def collect(outdir):
    _, answer = call('/kernels/output?userName=%s&kernelSlug=%s' % (OWNER, SLUG))
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for f in answer.get('files') or []:
        name = f.get('fileName') or ''
        if not (name.endswith('.mp4') or name.endswith('.json') or name.endswith('.log')):
            continue
        req = urllib.request.Request(f['url'], headers={'Authorization': 'Bearer ' + token()})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
        (out / name).write_bytes(data)
        print('collected %s (%.2f MB)' % (name, len(data) / 1e6))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'push':
        sys.exit(0 if push('--full' in sys.argv) else 1)
    if cmd == 'status':
        status()
    elif cmd == 'collect':
        collect(sys.argv[2] if len(sys.argv) > 2 else './out')
    else:
        raise SystemExit('unknown command %s' % cmd)
