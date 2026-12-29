#!/usr/bin/env python3
"""Refresh this repository's Instagram long-lived token and save it to its own secret.

Instagram long-lived tokens last about 60 days and can be refreshed while still valid.
This repo owns its own token: nothing is read from or written to another repository.
Optional DRY_VIDEO_URL creates an unpublished container to prove the new token works.
"""
import base64, json, os, sys, time, urllib.parse, urllib.request

VERSION = os.environ.get("META_API_VERSION", "v25.0")
IG = "https://graph.instagram.com/" + VERSION
IG_ID = os.environ.get("IG_ACCOUNT_ID", "17841423978484959")
API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "perfectprajwal1/khabar-tutorial")


def http(url, method="GET", params=None, token=None, body=None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw.strip() else {}


def save_secret(name, value, pat):
    from nacl import encoding, public
    key = http(API + "/repos/" + REPO + "/actions/secrets/public-key", token=pat)
    pk = public.PublicKey(key["key"].encode(), encoding.Base64Encoder())
    sealed = public.SealedBox(pk).encrypt(value.encode())
    http(API + "/repos/" + REPO + "/actions/secrets/" + name, method="PUT", token=pat,
         body={"encrypted_value": base64.b64encode(sealed).decode(), "key_id": key["key_id"]})


def main():
    tok = os.environ.get("IG_TOKEN", "").strip()
    pat = os.environ.get("SECRETS_PAT", "").strip()
    if not tok:
        sys.exit("IG_TOKEN missing")
    r = http(IG + "/refresh_access_token",
             params={"grant_type": "ig_refresh_token", "access_token": tok})
    new = r.get("access_token", "")
    expires = int(r.get("expires_in", 0) or 0)
    if not new or expires <= 0:
        sys.exit("refresh returned no usable token")
    when = time.strftime("%Y-%m-%d", time.gmtime(time.time() + expires))
    print("refreshed; expires_in=%ss; expires around %s UTC" % (expires, when))
    if pat:
        save_secret("IG_TOKEN", new, pat)
        print("saved IG_TOKEN to this repository's secrets")
    else:
        print("SECRETS_PAT missing; new token not saved")
    url = os.environ.get("DRY_VIDEO_URL", "").strip()
    if url:
        c = http(IG + "/" + IG_ID + "/media", method="POST",
                 body={"media_type": "REELS", "video_url": url, "caption": "token check",
                       "share_to_feed": "false", "access_token": new})
        print("dry container", c.get("id", c))


if __name__ == "__main__":
    main()
