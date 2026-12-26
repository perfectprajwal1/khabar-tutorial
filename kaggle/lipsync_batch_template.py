import base64, json, os, subprocess, sys, threading, time

# The tutorial's face-band kernel, batched: one session renders several episodes instead of one
# queue slot per episode. Same SoulX-FlashHead route as the news reels (pinned commit, same
# deps), same one second of silence padded on the front and cut off after, same Real-ESRGAN
# 2x strip at 1080x960. The only difference is that PHOTO is inlined once and AUDIO_JOBS is a
# list, so three episodes cost one GPU wait instead of three.
PHOTO_B64 = "@@PHOTO@@"
JOBS = json.loads("""@@JOBS@@""")     # [{"id": "ep03", "b64": "<mp3 base64>"}, ...]

WALL_MIN = 170
_T0 = time.time()


def _wall():
    while time.time() - _T0 < WALL_MIN * 60:
        time.sleep(15)
    print('KERNEL_WALL min=%d s=%.1f' % (WALL_MIN, time.time() - _T0), flush=True)
    sys.stdout.flush()
    os._exit(9)


threading.Thread(target=_wall, daemon=True).start()
print('KERNEL_WALL_ARMED min=%d' % WALL_MIN, flush=True)


def sh(c, check=True):
    print('+', c.split(' --')[0][:160], flush=True)
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    print((r.stdout or '')[-2000:], flush=True)
    if r.returncode != 0:
        print('STDERR:', (r.stderr or '')[-2000:], flush=True)
        if check:
            print('KERNEL_FAILED_STAGE=' + c[:80], flush=True)
            sys.exit(1)
    return r


def snapshot(repo, local_dir):
    for attempt in range(3):
        r = sh('python -c "from huggingface_hub import snapshot_download; snapshot_download(%r, local_dir=%r)"'
               % (repo, local_dir), check=False)
        if r.returncode == 0:
            print('SNAPSHOT_OK ' + repo, flush=True)
            return
        print('snapshot attempt %d failed, retrying in 20s' % (attempt + 1), flush=True)
        time.sleep(20)
    print('KERNEL_FAILED_STAGE=download ' + repo, flush=True)
    sys.exit(1)


W = '/kaggle/working'
open(W + '/photo.jpg', 'wb').write(base64.b64decode(PHOTO_B64))
print('JOBS ' + json.dumps([j['id'] for j in JOBS]), flush=True)
for job in JOBS:
    open('%s/voice_%s.mp3' % (W, job['id']), 'wb').write(base64.b64decode(job['b64']))
    sh('ffmpeg -y -v error -i %s/voice_%s.mp3 -ar 16000 -ac 1 %s/voice_%s.wav' % (W, job['id'], W, job['id']))

sh('nvidia-smi | head -12', check=False)
sh('git clone -q https://github.com/Soul-AILab/SoulX-FlashHead ' + W + '/fh && git -C ' + W
   + '/fh checkout -q 7859361 && echo CLONED_PINNED_7859361')
os.chdir(W + '/fh')
sh('pip install -q diffusers "transformers==4.57.3" accelerate easydict ftfy imageio imageio-ffmpeg scikit-image loguru pyloudnorm')
sh('pip install -q "mediapipe==0.10.35"', check=False)
sh('pip install -q decord', check=False)
sh('pip install -q "xfuser>=0.4.3"')
sh('pip freeze > ' + W + '/requirements-frozen.txt')
snapshot('Soul-AILab/SoulX-FlashHead-1_3B', 'models/SoulX-FlashHead-1_3B')
snapshot('facebook/wav2vec2-base-960h', 'models/wav2vec2-base-960h')

PAD_S = 1.0     # the render ramps for its first second; pad silence, then cut exactly that
for job in JOBS:
    eid = job['id']
    sh('ffmpeg -y -v error -f lavfi -t %.3f -i anullsrc=r=16000:cl=mono -i %s/voice_%s.wav '
       '-filter_complex "[0:a][1:a]concat=n=2:v=0:a=1[a]" -map "[a]" %s/voice_%s_pad.wav'
       % (PAD_S, W, eid, W, eid))
    t0 = time.time()
    r = sh('python generate_video.py --ckpt_dir models/SoulX-FlashHead-1_3B '
           '--wav2vec_dir models/wav2vec2-base-960h --model_type lite '
           '--cond_image %s/photo.jpg --audio_path %s/voice_%s_pad.wav '
           '--save_file %s/lipsync_%s_pad.mp4 --use_face_crop True' % (W, W, eid, W, eid), check=False)
    secs = time.time() - t0
    if r.returncode == 0 and os.path.exists('%s/lipsync_%s_pad.mp4' % (W, eid)):
        sh('ffmpeg -y -v error -ss %.3f -i %s/lipsync_%s_pad.mp4 -c:v libx264 -preset veryfast '
           '-crf 16 -pix_fmt yuv420p -an %s/lipsync_%s.mp4' % (PAD_S, W, eid, W, eid))
        d = subprocess.run('ffprobe -v error -show_entries format=duration -of csv=p=0 %s/lipsync_%s.mp4'
                           % (W, eid), shell=True, capture_output=True, text=True).stdout.strip()
        print('RENDER %s %.1fs -> %ss' % (eid, secs, d), flush=True)
    else:
        print('RENDER_FAILED %s' % eid, flush=True)

# one sharpening pass per clip, same recipe as the news reels
sh('pip install -q spandrel', check=False)
sh('wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth -O '
   + W + '/x2.pth && ls -la ' + W + '/x2.pth', check=False)
STRIP = r'''
import json, subprocess, sys, time
import numpy as np, torch, cv2
from PIL import Image
from spandrel import ModelLoader

SRC = "__SRC__"
OUT = "__OUT__"
W = "/kaggle/working"
STRIP_W, STRIP_H = 1080, 960
desc = ModelLoader().load_from_file(W + "/x2.pth")
model = desc.model.eval().cuda().half()
cap = cv2.VideoCapture(SRC)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps = cap.get(cv2.CAP_PROP_FPS) or 25
enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", "%dx%d" % (STRIP_W, STRIP_H), "-r", str(fps), "-i", "-",
                        "-i", SRC, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", "-shortest", OUT], stdin=subprocess.PIPE)
i = 0
with torch.no_grad():
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        x = torch.from_numpy(frame[:, :, ::-1].copy()).float().div(255).permute(2, 0, 1)[None].cuda().half()
        y = model(x).clamp(0, 1)
        esr = (y[0].permute(1, 2, 0).float().cpu().numpy() * 255.0)
        esr_im = Image.fromarray(esr.round().astype(np.uint8))
        lanc = Image.fromarray(frame[:, :, ::-1]).resize((1024, 1024), Image.LANCZOS)
        blend = 0.65 * np.asarray(esr_im, dtype=np.float32) + 0.35 * np.asarray(lanc, dtype=np.float32)
        rng = np.random.default_rng(7 + i)
        blend = blend + rng.normal(0, 5.0, blend.shape).astype(np.float32)
        strip = Image.fromarray(np.clip(blend, 0, 255).astype(np.uint8))
        strip = strip.resize((STRIP_W, STRIP_W), Image.LANCZOS).crop((0, 60, STRIP_W, 60 + STRIP_H))
        enc.stdin.write(strip.tobytes())
        i += 1
cap.release()
enc.stdin.close()
rc = enc.wait()
print("ENCODED %d frames rc %s" % (i, rc), flush=True)
if i == 0:
    print("NO_FRAMES " + SRC, flush=True)
    sys.exit(1)
'''
for job in JOBS:
    eid = job['id']
    src = '%s/lipsync_%s.mp4' % (W, eid)
    if not os.path.exists(src):
        print('ESRGAN skipped %s: no lipsync clip' % eid, flush=True)
        continue
    script = STRIP.replace('__SRC__', src).replace('__OUT__', '%s/strip_%s.mp4' % (W, eid))
    open('%s/run_strip_%s.py' % (W, eid), 'w').write(script)
    sh('python %s/run_strip_%s.py' % (W, eid), check=False)
    sh('ffprobe -v error -show_entries stream=width,height:format=duration -of default=nw=1 %s/strip_%s.mp4'
       % (W, eid), check=False)

sh('ls -la ' + W + '/*.mp4', check=False)
print('KERNEL_DONE jobs=' + json.dumps([j['id'] for j in JOBS]), flush=True)
