#!/usr/bin/env python3
"""Publish one finished tutorial episode to every channel that accepts it.

    python3 scripts/publish_episode.py --video videos/ep03-final.mp4 --episode ep03 \
        --title "IF: अंक हेरेर पास/फेल" --caption-file out/ep03-caption.txt [--dry] [--threads]

Channels: TikTok and YouTube through Buffer (the Khabar Minute channels already connected to
pk's Buffer account), Instagram Reels and the Facebook Page through the Meta Graph API, and
Threads when a THREADS_TOKEN is present. Each channel is attempted and reported on its own:
one refusal never hides another channel's result.

The video is served from this repo's GitHub Pages site, fed by the `reels` branch, because
Buffer and Instagram both fetch the file from a public https URL rather than taking an upload.
Nothing is sent until the URL serves a file of exactly the same size as the local one.

Secrets (repo secrets in CI, environment locally): BUFFER_API_KEY, IG_TOKEN, FB_PAGE_TOKEN,
optionally THREADS_TOKEN, and GITHUB_TOKEN with contents:write for hosting.
"""
import argparse, base64, hashlib, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER, REPO = 'perfectprajwal1', 'khabar-tutorial'
PAGES = 'https://%s.github.io/%s' % (OWNER, REPO)
BUFFER_API = 'https://api.buffer.com/graphql'
GRAPH = 'https://graph.facebook.com/v25.0'
FB_PAGE_ID = '1404139492777541'
YOUTUBE_CATEGORY_ID = '25'
AI_LABEL = True
LEDGER = ROOT / 'assets' / 'posted.json'
CHANNELS = ('query($o: OrganizationId!){channels(input:{organizationId:$o})'
            '{id name service isDisconnected}}')
CREATE = ('mutation CreatePost($input: CreatePostInput!) { createPost(input: $input) { '
          '... on PostActionSuccess { post { id status } } ... on MutationError { message } } }')


def env(name):
    v = os.environ.get(name, '').strip()
    if not v:
        raise SystemExit('missing %s' % name)
    return v


# ---------------------------------------------------------------- hosting
def host(video, episode):
    """Put the mp4 on the reels branch and wait until Pages serves exactly that file."""
    token = env('GITHUB_TOKEN')
    data = Path(video).read_bytes()
    name = '%s-final.mp4' % episode
    url = '%s/api/v3/repos/%s/%s/contents/%s' % ('https://api.github.com', OWNER, REPO, name)
    api = 'https://api.github.com/repos/%s/%s/contents/%s' % (OWNER, REPO, name)
    body = {'message': 'reel %s' % episode, 'content': base64.b64encode(data).decode(),
            'branch': 'reels'}
    req = urllib.request.Request(api, method='PUT', data=json.dumps(body).encode(),
                                 headers={'Authorization': 'Bearer ' + token,
                                          'Accept': 'application/vnd.github+json',
                                          'User-Agent': 'khabar-tutorial'})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            info = json.loads(r.read())
        sha = info['content']['sha']
        if info.get('content', {}).get('size') and info['content'].get('sha'):
            body['sha'] = sha           # an update needs the previous sha
    except urllib.error.HTTPError as e:
        detail = e.read()[:200].decode('utf-8', 'replace')
        if e.code == 422 and 'sha' in detail:
            cur = json.loads(urllib.request.urlopen(urllib.request.Request(
                api + '?ref=reels', headers={'Authorization': 'Bearer ' + token,
                                             'User-Agent': 'khabar-tutorial'}), timeout=60).read())
            body['sha'] = cur['sha']
            req = urllib.request.Request(api, method='PUT', data=json.dumps(body).encode(),
                                         headers={'Authorization': 'Bearer ' + token,
                                                  'Accept': 'application/vnd.github+json',
                                                  'User-Agent': 'khabar-tutorial'})
            with urllib.request.urlopen(req, timeout=180) as r:
                json.loads(r.read())
        else:
            raise SystemExit('hosting failed: %s %s' % (e.code, detail))
    public = '%s/%s' % (PAGES, name)
    want = hashlib.sha256(data).hexdigest()
    for _ in range(60):
        try:
            with urllib.request.urlopen(public, timeout=120) as r:
                got = hashlib.sha256(r.read()).hexdigest()
            if got == want:
                print('hosted %s (sha256 %s…)' % (public, want[:16]), flush=True)
                return public
            print('served bytes do not match yet, waiting', flush=True)
        except urllib.error.HTTPError:
            pass
        time.sleep(10)
    raise SystemExit('Pages never served %s with the same sha256 as the local file' % public)


# ---------------------------------------------------------------- buffer
def gql(key, query, variables=None):
    body = {'query': query}
    if variables is not None:
        body['variables'] = variables
    req = urllib.request.Request(BUFFER_API, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json',
                                          'Authorization': 'Bearer ' + key,
                                          'User-Agent': 'khabar-tutorial'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {'errors': [{'message': '%s %s' % (e.code, e.read()[:200].decode('utf-8', 'replace'))}]}


def buffer_channels(key):
    out = gql(key, 'query{account{organizations{id name}}}')
    orgs = ((out.get('data') or {}).get('account') or {}).get('organizations') or []
    if not orgs:
        raise RuntimeError('buffer: %s' % json.dumps(out)[:200])
    org = orgs[0]['id']
    out = gql(key, CHANNELS, {'o': org})
    if 'errors' in out:
        raise RuntimeError('buffer channels: %s' % json.dumps(out['errors'])[:200])
    return {c['service']: c for c in out['data']['channels'] if not c.get('isDisconnected')}


def buffer_post(key, channel, service, caption, url, title):
    meta = {}
    if service == 'tiktok':
        meta['tiktok'] = {'isAiGenerated': AI_LABEL}
    elif service == 'youtube':
        meta['youtube'] = {'title': title[:100], 'categoryId': YOUTUBE_CATEGORY_ID,
                           'isAiGenerated': AI_LABEL}
    inp = {'text': caption, 'channelId': channel['id'], 'schedulingType': 'automatic',
           'mode': 'shareNow', 'aiAssisted': AI_LABEL,
           'assets': [{'video': {'url': url}}]}
    if meta:
        inp['metadata'] = meta
    out = gql(key, CREATE, {'input': inp})
    if 'errors' in out:
        raise RuntimeError(json.dumps(out['errors'])[:250])
    res = out['data']['createPost']
    if res.get('message'):
        raise RuntimeError(res['message'])
    return res['post']['id']


# ---------------------------------------------------------------- meta
def graph(path, token, data=None, params=None, method=None):
    if params:
        path += '?' + urllib.parse.urlencode(params)
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(GRAPH + path, data=body, method=method or ('POST' if body else 'GET'),
                                 headers={'Authorization': 'Bearer ' + token})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError('%s %s' % (e.code, e.read()[:300].decode('utf-8', 'replace')))


def instagram(token, caption, url):
    me = graph('/me', token, params={'fields': 'id,username'})
    iga = me.get('id')
    page = graph('/' + FB_PAGE_ID, token, params={'fields': 'instagram_business_account{id}'})
    iga = str((page.get('instagram_business_account') or {}).get('id') or iga)
    if not iga:
        raise RuntimeError('no instagram account for this token')
    c = graph('/%s/media' % iga, token, data={'media_type': 'REELS', 'video_url': url,
                                              'caption': caption, 'share_to_feed': 'true'})
    cid = str(c.get('id') or '')
    if not cid:
        raise RuntimeError('no container id')
    for _ in range(40):
        st = graph('/' + cid, token, params={'fields': 'status_code'})
        code = str(st.get('status_code') or '')
        if code == 'FINISHED':
            break
        if code in ('ERROR', 'EXPIRED'):
            raise RuntimeError('container %s' % code)
        time.sleep(15)
    else:
        raise RuntimeError('container still processing')
    done = graph('/%s/media_publish' % iga, token, data={'creation_id': cid})
    pid = str(done.get('id') or cid)
    link = ''
    try:
        link = str(graph('/' + pid, token, params={'fields': 'permalink'}).get('permalink') or '')
    except RuntimeError:
        pass
    return pid, link


def facebook(token, caption, url):
    page = graph('/' + FB_PAGE_ID, token, params={'fields': 'name,access_token'})
    ptoken = page.get('access_token') or token
    res = graph('/%s/videos' % FB_PAGE_ID, ptoken,
                data={'file_url': url, 'description': caption})
    vid = str(res.get('id') or '')
    if not vid:
        raise RuntimeError('no video id')
    return vid, 'https://www.facebook.com/' + vid


def threads(token, caption, url):
    me = graph('/me', token, params={'fields': 'id,username'})
    uid = me.get('id')
    c = graph('/%s/threads' % uid, token, data={'media_type': 'VIDEO', 'video_url': url,
                                                'text': caption[:480]})
    cid = str(c.get('id') or '')
    if not cid:
        raise RuntimeError('no container id')
    for _ in range(40):
        st = graph('/' + cid, token, params={'fields': 'status'})
        code = str(st.get('status') or '')
        if code == 'FINISHED':
            break
        if code in ('ERROR', 'EXPIRED'):
            raise RuntimeError('container %s' % code)
        time.sleep(15)
    done = graph('/%s/threads_publish' % uid, token, data={'creation_id': cid})
    return str(done.get('id') or cid), ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--episode', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--caption-file', required=True)
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--threads', action='store_true')
    ap.add_argument('--expect-band', choices=['present', 'none'], default='present')
    ap.add_argument('--timeline')
    ap.add_argument('--narration')
    a = ap.parse_args()
    caption = Path(a.caption_file).read_text(encoding='utf-8').strip()
    if not Path(a.video).is_file():
        raise SystemExit('no video at %s' % a.video)
    ledger = json.loads(LEDGER.read_text()) if LEDGER.is_file() else {'posts': []}
    if any(p['episode'] == a.episode for p in ledger['posts']):
        raise SystemExit('%s has already posted; the ledger says so' % a.episode)
    need = ['GITHUB_TOKEN', 'BUFFER_API_KEY', 'IG_TOKEN']
    missing = [n for n in need if not os.environ.get(n, '').strip()]
    if missing:
        raise SystemExit('refusing to publish: missing %s. Nothing was sent.' % ', '.join(missing))
    print('caption:\n%s\n' % caption)
    # frame-level QC before anything leaves: every frame decoded, and any flag stops the post
    qc = ['python3', str(ROOT / 'scripts' / 'check_video.py'), a.video,
          '--expect-band', a.expect_band]
    if a.timeline:
        qc += ['--timeline', a.timeline]
    if a.narration:
        qc += ['--narration', a.narration]
    qc += ['--json-out', '/tmp/qc.json']
    print('running frame QC', flush=True)
    r = subprocess.run(qc, capture_output=True, text=True)
    try:
        rep = json.loads(Path('/tmp/qc.json').read_text())
    except Exception:
        raise SystemExit('frame QC did not produce a report; refusing to publish:\n' + (r.stdout + r.stderr)[-800:])
    if rep.get('flags'):
        raise SystemExit('frame QC flagged %d things; refusing to publish:\n  %s'
                         % (len(rep['flags']), '\n  '.join(rep['flags'])))
    print('frame QC clean: %d frames' % rep['frames'], flush=True)
    if a.dry:
        print('dry run: nothing sent')
        return
    url = host(a.video, a.episode)
    entry = {'episode': a.episode, 'title': a.title, 'url': url,
             'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'results': {}}
    ledger['posts'].append(entry)

    def mark(channel, value):
        """Record one channel's outcome the moment it is known.

        A crash between Buffer and Meta must leave the ledger saying exactly what went out,
        so a rerun reposts nothing that already landed and finishes what did not.
        """
        entry['results'][channel] = value
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding='utf-8')
        print('%s: %s' % (channel, 'ok' if value.get('ok') else 'refused: %s' % value.get('error')), flush=True)

    key = os.environ['BUFFER_API_KEY']
    try:
        chans = buffer_channels(key)
        for service in ('tiktok', 'youtube'):
            ch = chans.get(service)
            if not ch:
                mark(service, {'ok': False, 'error': 'no connected %s channel' % service})
                continue
            try:
                pid = buffer_post(key, ch, service, caption, url, a.title)
                mark(service, {'ok': True, 'id': pid, 'channel': ch['name']})
            except (RuntimeError, KeyError) as e:
                mark(service, {'ok': False, 'error': str(e)[:300]})
    except RuntimeError as e:
        mark('buffer', {'ok': False, 'error': str(e)[:300]})

    tok = os.environ['IG_TOKEN']
    for name, fn in (('instagram', instagram), ('facebook', facebook)):
        try:
            pid, link = fn(tok, caption, url)
            mark(name, {'ok': True, 'id': pid, 'url': link})
        except (RuntimeError, KeyError) as e:
            mark(name, {'ok': False, 'error': str(e)[:300]})

    if a.threads:
        t = os.environ.get('THREADS_TOKEN', '').strip()
        if not t:
            mark('threads', {'ok': False, 'error': 'no THREADS_TOKEN'})
        else:
            try:
                pid, link = threads(t, caption, url)
                mark('threads', {'ok': True, 'id': pid, 'url': link})
            except (RuntimeError, KeyError) as e:
                mark('threads', {'ok': False, 'error': str(e)[:300]})
    results = entry['results']
    results['linkedin'] = {'ok': False, 'error': 'no LinkedIn credential exists for this account'}
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(results, ensure_ascii=False, indent=1))
    ok = [k for k, v in results.items() if v.get('ok')]
    print('accepted: %s' % (', '.join(sorted(ok)) or 'none'))
    print('refused:  %s' % (', '.join(sorted(k for k in results if not results[k].get('ok'))) or 'none'))


main()
