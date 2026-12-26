#!/usr/bin/env python3
"""Run the tutorial's own lip-sync notebook and collect the face band.

    python3 push_lipsync.py push            # push (starts one GPU session)
    python3 push_lipsync.py status
    python3 push_lipsync.py collect OUTDIR  # download lipsync.mp4 + the ESRGAN strip

New notebook, khabar-tutorial-lipsync: the news chain's own SoulX-FlashHead route, its own
template, the tutorial's studio still and this episode's narration. Nothing existing is
edited or re-versioned. Refuses to push while any session of it is queued or running.
"""
import base64, json, os, sys, urllib.error, urllib.request
from pathlib import Path

API = 'https://www.kaggle.com/api/v1'
OWNER, SLUG = 'prajwalkarkipk', 'khabar-tutorial-lipsync'
ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'kaggle' / 'lipsync_template.py'
PHOTO = ROOT / 'tutorial' / 'photo.jpg'
AUDIO = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == 'push' else ROOT / 'tutorial' / 'voice' / 'ep03-narration.mp3'
KEY = '/home/sandbox/.vault/kaggle-9b773e/password'


def token():
    return Path(KEY).read_text().strip()


def call(path, method='GET', body=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, method=method, data=data,
                                 headers={'Authorization': 'Bearer ' + token(),
                                          'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, (r.read() if raw else json.loads(r.read() or b'{}'))
    except urllib.error.HTTPError as e:
        raise SystemExit('%s %s -> %s %s\n%s' % (method, path, e.code, e.reason,
                                                 e.read()[:600].decode('utf-8', 'replace')))


def build():
    tpl = TEMPLATE.read_text()
    photo64 = base64.b64encode(PHOTO.read_bytes()).decode()
    audio64 = base64.b64encode(AUDIO.read_bytes()).decode()
    code = tpl.replace('@@PHOTO@@', photo64).replace('@@AUDIO@@', audio64)
    if len(code) > 950_000:
        raise SystemExit('kernel source %d bytes, over the 1 MB cap; shrink the audio' % len(code))
    return code


def status():
    try:
        _, d = call('/kernels/status?userName=%s&kernelSlug=%s' % (OWNER, SLUG))
        return d.get('status')
    except SystemExit as e:
        # a notebook that does not exist yet answers 403, not 404
        if '403' in str(e):
            return 'none'
        raise


def push():
    st = status()
    print('status before push:', st)
    if st in ('queued', 'running'):
        raise SystemExit('a session is already %s; not starting a second one' % st)
    code = build()
    print('kernel source %.2f MB' % (len(code) / 1e6))
    body = {'slug': '%s/%s' % (OWNER, SLUG), 'newTitle': 'khabar-tutorial-lipsync',
            'text': code, 'language': 'python', 'kernelType': 'script',
            'isPrivate': True, 'enableGpu': True, 'enableTpu': False, 'enableInternet': True,
            'datasetDataSources': [], 'kernelDataSources': [], 'competitionDataSources': [],
            'modelDataSources': [], 'categoryIds': [], 'dockerImagePinningType': 'original'}
    st, ans = call('/kernels/push', 'POST', body)
    print('push', st, json.dumps(ans)[:220])


def collect(outdir):
    _, ans = call('/kernels/output?userName=%s&kernelSlug=%s' % (OWNER, SLUG))
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    got = []
    for f in ans.get('files') or []:
        name = f.get('fileName') or ''
        if not (name.endswith('.mp4') or name.endswith('.txt')):
            continue
        req = urllib.request.Request(f['url'], headers={'Authorization': 'Bearer ' + token()})
        with urllib.request.urlopen(req, timeout=900) as r:
            data = r.read()
        (out / name).write_bytes(data)
        got.append((name, len(data)))
        print('collected %s (%.2f MB)' % (name, len(data) / 1e6))
    if not got:
        print('no files in the output yet:', json.dumps(ans)[:400])


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'push':
        push()
    elif cmd == 'status':
        print(json.dumps({'status': status()}))
    elif cmd == 'collect':
        collect(sys.argv[2] if len(sys.argv) > 2 else './band')
    else:
        raise SystemExit('unknown command %s' % cmd)
