#!/usr/bin/env python3
"""Tutorial presenter band on the owner's free Kaggle T4: EchoMimicV2 half-body at 768.

Inputs are embedded in this file, so the kernel needs no dataset:
  PHOTO_B64  the studio still (newspaper wall, red glasses)
  VOICE_B64  the 49.17 s narration track, voice only
  G1/G2/G3   the three gesture clips from the 23 Dec footage, pose-cropped

The poses are extracted here from those clips (DWPose, which ships with EchoMimicV2), never
taken from the repo's demo performance. Each clip is extracted twice, once as-is and once
horizontally flipped, so the mirrored poses are real poses rather than flipped keypoints.

PROBE=1 renders five seconds and stops with the numbers: peak VRAM, seconds per frame
extrapolated to the full length, and the frames themselves for an eye check.

    PROBE=1 python pk_tutorial_echomimic.py
"""
import base64
import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

WORK = '/kaggle/working'
TMP = '/tmp'
REPO = os.path.join(TMP, 'echomimic_v2')
W = os.path.join(TMP, 'v2weights')
OUT = os.path.join(WORK, 'out')
POSE = os.path.join(TMP, 'pose_seq')
IN = os.path.join(WORK, 'in')

PROBE = os.environ.get('PROBE', '1') == '1'
PROBE_SECONDS = 5.0
FPS = 25
STEPS = int(os.environ.get('STEPS', '6'))
W2 = H2 = 768
CHUNK_FRAMES = int(os.environ.get('CHUNK_FRAMES', '200'))
SLOT = (918, 660)
CROP_TOP = int(os.environ.get('CROP_TOP', '190'))
WALL_MIN = 120

PHOTO_B64 = "@@PHOTO@@"
VOICE_B64 = "@@VOICE@@"
G1_B64 = "@@G1@@"
G2_B64 = "@@G2@@"
G3_B64 = "@@G3@@"

# narration timeline: line starts/ends and the shot boundaries that sit in the gaps
TIMELINE = json.loads("""@@TIMELINE@@""")

_t0 = time.time()


def _wall():
    while time.time() - _t0 < WALL_MIN * 60:
        time.sleep(15)
    print('KERNEL_WALL min=%d s=%.1f' % (WALL_MIN, time.time() - _t0), flush=True)
    os._exit(9)


threading.Thread(target=_wall, daemon=True).start()
print('KERNEL_WALL_ARMED min=%d' % WALL_MIN, flush=True)


def log(tag, **kw):
    print('LOG %s %s' % (tag, json.dumps(kw, ensure_ascii=False)), flush=True)


def sh(cmd):
    print('$ %s' % cmd[:200], flush=True)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout[-2000:], flush=True)
    if r.returncode != 0:
        print('STDERR:', (r.stderr or '')[-2000:], flush=True)
        print('KERNEL_FAILED_STAGE=' + cmd[:80], flush=True)
        sys.exit(1)
    return r


def write_b64(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(base64.b64decode(data))
    log('WROTE', path=path, mb=round(os.path.getsize(path) / 1e6, 2))


def hf_files(repo):
    with urllib.request.urlopen('https://huggingface.co/api/models/%s?blobs=true' % repo, timeout=60) as fh:
        data = json.load(fh)
    return [(s['rfilename'], s.get('size') or 0) for s in data['siblings']]


def fetch(repo, dest):
    for name, size in hf_files(repo):
        if name.endswith('.gitattributes') or name.lower().startswith('readme'):
            continue
        path = os.path.join(dest, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.isfile(path) and os.path.getsize(path) == size:
            continue
        url = 'https://huggingface.co/%s/resolve/main/%s' % (repo, name)
        for attempt in (1, 2, 3):
            try:
                with urllib.request.urlopen(url, timeout=300) as src, open(path, 'wb') as dst:
                    shutil.copyfileobj(src, dst, 1 << 22)
                break
            except Exception as exc:
                log('RETRY', file=name, attempt=attempt, err=str(exc)[:120])
                time.sleep(3)
    log('FETCHED', repo=repo)


# ---------------------------------------------------------------- inputs
write_b64(PHOTO_B64, os.path.join(IN, 'photo.jpg'))
# the narration travels as a 24 kbit/s mono opus file so the kernel source stays under
# Kaggle's 1 MB limit; it is decoded back to the 16 kHz mono wav the model expects
write_b64(VOICE_B64, os.path.join(IN, 'narration.ogg'))
sh('ffmpeg -y -v error -i %s -ar 16000 -ac 1 -c:a pcm_s16le %s'
   % (os.path.join(IN, 'narration.ogg'), os.path.join(IN, 'narration.wav')))
for i, blob in enumerate((G1_B64, G2_B64, G3_B64), start=1):
    write_b64(blob, os.path.join(IN, 'g%d.mp4' % i))

import librosa  # noqa: E402

dur = librosa.get_duration(path=os.path.join(IN, 'narration.wav'))
TOTAL = int(dur * FPS)
TOTAL = int((TOTAL - 1) // 4 * 4) + 1
log('INPUTS', seconds=round(dur, 3), frames=TOTAL)

# ---------------------------------------------------------------- install
sh("python -m pip install -q --disable-pip-version-check "
   "'diffusers==0.31.0' 'numpy==1.26.4' 'einops==0.8.0' 'omegaconf==2.3.0' 'av==13.1.0' "
   "'imageio==2.36.0' 'imageio-ffmpeg==0.5.1' 'moviepy==1.0.3' 'huggingface_hub==0.26.2' "
   "'scikit-image==0.24.0' 'scikit-learn==1.5.2' 'scipy==1.14.1' 'Pillow>=10.2,<10.3' "
   "opencv-python-headless matplotlib soundfile librosa ffmpeg-python tqdm torchmetrics "
   "torchtyping torchdiffeq torchsde accelerate decord")
import torch  # noqa: E402
log('DEPS_DONE', torch=torch.__version__, s=round(time.time() - _t0, 1))

if not os.path.isdir(REPO):
    sh('git clone --depth 1 https://github.com/antgroup/echomimic_v2.git %s' % REPO)

os.makedirs(W, exist_ok=True)
fetch('BadToBest/EchoMimicV2', W)
fetch('stabilityai/sd-vae-ft-mse', os.path.join(W, 'sd-vae-ft-mse'))
fetch('lambdalabs/sd-image-variations-diffusers', os.path.join(W, 'sd-image-variations-diffusers'))
WHISPER_TINY = ('https://openaipublic.azureedge.net/main/whisper/models/'
                '65147644a518d12f04e32d6f3b26facc3f8dd46e5390956a9424a650c0ce22b9/tiny.pt')
if not os.path.isfile(os.path.join(W, 'audio_processor', 'tiny.pt')):
    os.makedirs(os.path.join(W, 'audio_processor'), exist_ok=True)
    with urllib.request.urlopen(WHISPER_TINY, timeout=300) as src, \
            open(os.path.join(W, 'audio_processor', 'tiny.pt'), 'wb') as dst:
        shutil.copyfileobj(src, dst, 1 << 22)
log('WEIGHTS_DONE', s=round(time.time() - _t0, 1))

# ---------------------------------------------------------------- poses
sys.path.insert(0, REPO)
os.chdir(REPO)
from EMTD_dataset import preprocess as pre  # noqa: E402

os.makedirs(POSE, exist_ok=True)
sets = {}
for clip in (1, 2, 3):
    src = os.path.join(IN, 'g%d.mp4' % clip)
    for mirror in (False, True):
        tag = 'g%d%s' % (clip, 'm' if mirror else '')
        work = os.path.join(TMP, 'clip_%s.mp4' % tag)
        if mirror:
            sh('ffmpeg -y -v error -i %s -vf hflip -an -c:v libx264 -crf 18 %s' % (src, work))
        else:
            work = src
        poses, hh, ww, _frames = pre.get_video_pose(work)
        pre.height, pre.width = hh, ww
        res = pre.get_pose_params(poses, max(W2, H2))
        d = os.path.join(TMP, 'poses_%s' % tag)
        os.makedirs(d, exist_ok=True)
        for i, p in enumerate(poses):
            pre.save_pose_params_item([p, res['pose_params'], res['draw_pose_params'], d])
        sets[tag] = sorted(glob.glob(os.path.join(d, '*.npy')), key=lambda p: int(os.path.basename(p)[:-4]))
        log('POSE_SET', tag=tag, frames=len(sets[tag]))

# build the 49.17 s sequence: shots cut in the gaps, gestures permuted, holds through silence
order = ['g1', 'g2', 'g3', 'g2m', 'g3m', 'g1m']
shots = TIMELINE['shots']
line_spans = TIMELINE['lines']
seq = []
k = 0
for (s0, s1) in shots:
    n = int(round((s1 - s0) * FPS))
    made = 0
    while made < n:
        name = order[k % len(order)]
        k += 1
        frames = sets[name]
        take = min(n - made, len(frames))
        # hold the last pose through a silence gap rather than cutting mid-gesture
        for i in range(take):
            seq.append(frames[min(i, len(frames) - 1)])
        made += take
seq = seq[:TOTAL]
while len(seq) < TOTAL:
    seq.append(seq[-1])
for i, src in enumerate(seq):
    shutil.copyfile(src, os.path.join(POSE, '%d.npy' % i))
log('POSE_SEQ', frames=len(seq), sets={k: len(v) for k, v in sets.items()})

# ---------------------------------------------------------------- config
cfg = os.path.join(REPO, 'configs', 'prompts', 'pk.yaml')
with open(cfg, 'w', encoding='utf-8') as fh:
    fh.write("""pretrained_base_model_path: "{base}"
pretrained_vae_path: "{vae}"
denoising_unet_path: '{dunet}'
reference_unet_path: "{runet}"
pose_encoder_path: "{pose}"
motion_module_path: '{motion}'
audio_model_path: "{audio}"
inference_config: "./configs/inference/inference_v2.yaml"
weight_dtype: 'fp16'
test_cases:
  "{photo}":
    - "{wav}"
    - "{pose_dir}/"
""".format(base=os.path.join(W, 'sd-image-variations-diffusers'),
           vae=os.path.join(W, 'sd-vae-ft-mse'),
           dunet=os.path.join(W, 'denoising_unet_acc.pth'),
           runet=os.path.join(W, 'reference_unet.pth'),
           pose=os.path.join(W, 'pose_encoder.pth'),
           motion=os.path.join(W, 'motion_module_acc.pth'),
           audio=os.path.join(W, 'audio_processor', 'tiny.pt'),
           photo=os.path.join(IN, 'photo.jpg'), wav=os.path.join(IN, 'narration.wav'),
           pose_dir=POSE))

# ---------------------------------------------------------------- render
def render(frames, tag):
    torch.cuda.reset_peak_memory_stats()
    t = time.time()
    sh('python infer_acc.py --config=./configs/prompts/pk.yaml -W %d -H %d -L %d --fps %d '
       '--steps %d --seed 420' % (W2, H2, frames, FPS, STEPS))
    made = sorted(glob.glob(os.path.join(REPO, '**', '*_sig.mp4'), recursive=True), key=os.path.getmtime)
    if not made:
        raise SystemExit('NO OUTPUT for %s' % tag)
    dst = os.path.join(OUT, '%s.mp4' % tag)
    os.makedirs(OUT, exist_ok=True)
    shutil.copyfile(made[-1], dst)
    secs = time.time() - t
    peak = torch.cuda.max_memory_allocated() / 1e9
    log('RENDER', tag=tag, frames=frames, s=round(secs, 1), per_frame=round(secs / max(1, frames), 2),
        peak_vram_gb=round(peak, 2))
    return dst, secs, peak


if PROBE:
    n = int(PROBE_SECONDS * FPS)
    out, secs, peak = render(n, 'probe')
    # composite the probe through the final path so the eye check is on the real framing
    sh('ffmpeg -y -v error -i %s -vf "scale=%d:-2:flags=lanczos,crop=%d:%d:0:%d" -an -c:v libx264 '
       '-crf 16 -pix_fmt yuv420p %s' % (out, SLOT[0], SLOT[0], SLOT[1], CROP_TOP,
                                        os.path.join(OUT, 'probe_slot.mp4')))
    log('PROBE_DONE', frames=n, s=round(secs, 1), per_frame=round(secs / n, 2),
        extrapolated_min=round(secs / n * TOTAL / 60.0, 1), peak_vram_gb=round(peak, 2))
    log('DONE', mode='probe')
    sys.exit(0)

# ---------------------------------------------------------------- full run, chunked at the gaps
bounds = [0] + [int(round(s[0] * FPS)) for s in TIMELINE['cuts']] + [TOTAL]
bounds = sorted(set([b for b in bounds if 0 <= b <= TOTAL]))
chunks = []
for a, b in zip(bounds, bounds[1:]):
    while b - a > CHUNK_FRAMES:
        chunks.append((a, a + CHUNK_FRAMES))
        a += CHUNK_FRAMES
    if b > a:
        chunks.append((a, b))
log('CHUNKS', plan=chunks, total=TOTAL)

pieces = []
for idx, (a, b) in enumerate(chunks):
    keep = os.path.join(TMP, 'chunk_%02d' % idx)
    os.makedirs(keep, exist_ok=True)
    for f in glob.glob(os.path.join(POSE, '*.npy')):
        os.remove(f)
    for i in range(a, b):
        shutil.copyfile(os.path.join(TMP, 'pose_seq', '%d.npy' % i), os.path.join(keep, '%d.npy' % (i - a)))
    for f in glob.glob(os.path.join(keep, '*.npy')):
        shutil.copyfile(f, os.path.join(POSE, os.path.basename(f)))
    out, secs, peak = render(b - a, 'chunk%02d' % idx)
    pieces.append(out)

with open(os.path.join(OUT, 'list.txt'), 'w') as fh:
    for p in pieces:
        fh.write("file '%s'\n" % p)
sh('ffmpeg -y -v error -f concat -safe 0 -i %s -c copy %s' % (os.path.join(OUT, 'list.txt'),
                                                              os.path.join(OUT, 'band_native.mp4')))
sh('ffmpeg -y -v error -i %s -vf "scale=%d:-2:flags=lanczos,crop=%d:%d:0:%d" -an -c:v libx264 '
   '-crf 16 -pix_fmt yuv420p %s' % (os.path.join(OUT, 'band_native.mp4'), SLOT[0], SLOT[0], SLOT[1],
                                    CROP_TOP, os.path.join(OUT, 'band_slot.mp4')))
log('DONE', mode='full', s=round(time.time() - _t0, 1))
