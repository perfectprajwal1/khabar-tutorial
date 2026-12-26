#!/usr/bin/env python3
"""Build the tutorial face plate and composite the lip-sync render back into it.

The plate is the wide framing pk approved: the 500-square studio still scaled to the slot
width (918) and cropped to 660 from 80 px down, graded so it sits on the near-black page.

The render comes back from SoulX as a 512 face crop, so it is placed back through the
inverse of that crop: `align` finds the scale and offset that put the render's face where
the plate's face is, then `composite` feathers it in. Nothing is keyed: the background stays
the studio newspaper wall, only graded down.

    python3 make_face_plate.py plate   --still photo.jpg --out plate.png
    python3 make_face_plate.py align   --plate plate.png --render render_0001.png
    python3 make_face_plate.py still   --plate plate.png --render presenter_face.png --out preview.png
    python3 make_face_plate.py video   --plate plate.png --render lipsync.mp4 --out slot.mp4
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SLOT = (918, 660)
CROP_TOP = 80            # in scaled pixels, the framing pk picked
PLATE_GAIN = 0.60
PLATE_SAT = 0.85
VIGNETTE_EDGE = 0.45
RADIUS = 18


def build_plate(still, out):
    im = Image.open(still).convert('RGB')
    w, h = im.size
    scaled = im.resize((SLOT[0], int(round(h * SLOT[0] / w))), Image.LANCZOS)
    top = min(CROP_TOP, max(0, scaled.size[1] - SLOT[1]))
    plate = scaled.crop((0, top, SLOT[0], top + SLOT[1]))

    out_im = plate
    mask = Image.new('L', SLOT, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SLOT[0] - 1, SLOT[1] - 1], RADIUS, fill=255)
    out_im.putalpha(mask)
    out_im.save(out)
    print('plate %s %dx%d (ungraded; grading is applied after the patch is merged)' % (out, SLOT[0], SLOT[1]))
    return out


def face_transform(still_side=500, box=(56, 10, 456, 410)):
    """Where the 512 face render goes on the plate, from the crop that made it.

    pipeline/face.py crops the still to FACE_BOX and resizes that to 512 before the model
    sees it, so the render is exactly that box. Put the box back on the plate and the
    render lands where the face already is - no search, no guess.
    """
    k = SLOT[0] / float(still_side)
    side = int(round((box[2] - box[0]) * k))
    return {'scale': round(side / 512.0, 4), 'side': side,
            'x': int(round(box[0] * k)), 'y': int(round(box[1] * k - CROP_TOP))}


def _red_band(path, r_min=150, diff=70):
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    m = (r > r_min) & (r - np.maximum(g, b) > diff)
    rows = m.sum(axis=1)
    if rows.size == 0 or rows.max() < 20:
        return None
    ys = np.where(rows >= rows.max() * 0.35)[0]
    band = m[ys.min():ys.max() + 1]
    xs = np.where(band.any(axis=0))[0]
    return (float(xs.min()), float(ys.min()), float(xs.max() - xs.min() + 1))


def align_glasses(plate_path, render_path, search=40):
    """Line the render up on the sunglasses, then refine with a small pixel search.

    The glasses are the one strong red landmark in both frames, so their width gives the
    scale directly. The vertical and horizontal position is then refined inside a window
    around the geometric estimate, because a face crop's own box is never exactly ours.
    """
    base = face_transform()
    pb = _red_band(plate_path)
    rb = _red_band(render_path)
    if pb and rb:
        scale = pb[2] / rb[2]
        side = int(round(512 * scale))
        x0 = int(round(pb[0] - rb[0] * scale))
        y0 = int(round(pb[1] - rb[1] * scale))
    else:
        scale, side, x0, y0 = base['scale'], base['side'], base['x'], base['y']

    plate = Image.open(plate_path).convert('RGB')
    render = Image.open(render_path).convert('RGB')
    pg = np.asarray(plate.convert('L').resize((SLOT[0] // 6, SLOT[1] // 6), Image.LANCZOS)).astype(np.float32)
    best = None
    for dy in range(-search, search + 1, 4):
        for dx in range(-search, search + 1, 4):
            tf = {'scale': scale, 'side': side, 'x': x0 + dx, 'y': y0 + dy}
            frame = composite_frame(plate, render, tf).convert('L')
            small = np.asarray(frame.resize((SLOT[0] // 6, SLOT[1] // 6), Image.LANCZOS)).astype(np.float32)
            # the composite should be close to the plate where the patch sits: minimise the
            # difference in the band above the shoulders
            d = float(np.abs(small - pg).mean())
            if best is None or d < best[0]:
                best = (d, dx, dy)
    d, dx, dy = best
    return {'scale': round(scale, 4), 'side': side, 'x': x0 + dx, 'y': y0 + dy, 'score': round(d, 3)}


def _grey_small(im, side=128):
    g = im.convert('L').resize((side, side), Image.LANCZOS)
    a = np.asarray(g).astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6)
    return a


def align(plate_path, render_path, scales=None, step=2):
    """Find the scale and offset that put the render's face where the plate's face is."""
    plate = Image.open(plate_path).convert('RGB')
    render = Image.open(render_path).convert('RGB')
    pr = _grey_small(plate, 96)
    rr = _grey_small(render, 96)
    best = None
    scales = scales or [round(s, 2) for s in np.arange(0.70, 1.60, 0.05)]
    for s in scales:
        side = int(round(96 * s))
        if side < 24 or side > 190:
            continue
        r = np.asarray(Image.fromarray(((rr - rr.min()) / (rr.max() - rr.min()) * 255).astype(np.uint8))
                       .resize((side, side), Image.LANCZOS)).astype(np.float32)
        r = (r - r.mean()) / (r.std() + 1e-6)
        for y in range(0, 96 - side + 1, step):
            for x in range(0, 96 - side + 1, step):
                win = pr[y:y + side, x:x + side]
                score = float((win * r).mean())
                if best is None or score > best[0]:
                    best = (score, s, x, y)
    score, s, x, y = best
    k = SLOT[0] / 96.0
    scale = s
    dx = x * k
    dy = y * k
    side_px = 96 * s * k
    return {'score': round(score, 3), 'scale': round(scale, 3),
            'x': int(round(dx)), 'y': int(round(dy)), 'side': int(round(side_px))}


def _feather(size, pad=0.18):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2.0, h / 2.0
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    inner = 1.0 - pad
    m = np.clip((1.0 - r) / max(1e-6, pad), 0.0, 1.0)
    return m


def grade(img):
    a = np.asarray(img.convert('RGB')).astype(np.float32) / 255.0
    grey = a.mean(axis=2, keepdims=True)
    a = grey + (a - grey) * PLATE_SAT
    a = a * PLATE_GAIN
    yy, xx = np.mgrid[0:SLOT[1], 0:SLOT[0]]
    cx, cy = SLOT[0] / 2.0, SLOT[1] / 2.0
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / np.sqrt(2)
    a = a * (1.0 - (1.0 - VIGNETTE_EDGE) * (r ** 1.6))[:, :, None]
    fade = np.clip((SLOT[1] - yy) / 90.0, 0.0, 1.0)[:, :, None]
    a = a * (0.25 + 0.75 * fade)
    out = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8))
    mask = Image.new('L', SLOT, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SLOT[0] - 1, SLOT[1] - 1], RADIUS, fill=255)
    out.putalpha(mask)
    return out


def composite_frame(plate, render, tf):
    w = tf['side']
    face = render.convert('RGB').resize((w, w), Image.LANCZOS)
    face = np.asarray(face).astype(np.float32)
    canvas = np.zeros((SLOT[1], SLOT[0], 3), np.float32)
    x0, y0 = tf['x'], tf['y']
    x1, y1 = x0 + w, y0 + w
    cx0, cy0 = max(0, x0), max(0, y0)
    cx1, cy1 = min(SLOT[0], x1), min(SLOT[1], y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return plate
    canvas[cy0:cy1, cx0:cx1] = face[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    alpha = _feather((w, w))[:, :, None]
    full_a = np.zeros((SLOT[1], SLOT[0], 1), np.float32)
    full_a[cy0:cy1, cx0:cx1] = alpha[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    base = np.asarray(plate.convert('RGB')).astype(np.float32)
    merged = base * (1 - full_a) + canvas * full_a
    return grade(Image.fromarray(np.clip(merged, 0, 255).astype(np.uint8)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['plate', 'align', 'glasses', 'still', 'video'])
    ap.add_argument('--still', default='photo.jpg')
    ap.add_argument('--plate', default='plate.png')
    ap.add_argument('--render', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--tf', default=None, help='transform json from align, or scale/x/y/side')
    ap.add_argument('--scale', type=float, default=None)
    ap.add_argument('--x', type=int, default=None)
    ap.add_argument('--y', type=int, default=None)
    args = ap.parse_args()

    if args.mode == 'plate':
        build_plate(args.still, args.out or args.plate)
        return 0

    if args.mode == 'glasses':
        tf = align_glasses(args.plate, args.render)
        print(json.dumps(tf))
        if args.out:
            json.dump(tf, open(args.out, 'w'))
        return 0

    if args.mode == 'align':
        tf = align(args.plate, args.render)
        print(json.dumps(tf))
        if args.out:
            json.dump(tf, open(args.out, 'w'))
        return 0

    if args.tf:
        tf = json.load(open(args.tf))
    elif args.scale is not None:
        tf = {'scale': args.scale, 'x': args.x, 'y': args.y}
        tf['side'] = int(round(512 * tf['scale']))
    else:
        tf = face_transform()
        print('transform from the face box:', json.dumps(tf))

    plate = Image.open(args.plate)
    if args.mode == 'still':
        out = composite_frame(plate, Image.open(args.render), tf)
        out.save(args.out)
        print('wrote', args.out)
        return 0

    # video: decode the render, composite each frame, encode the slot clip
    probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                            'stream=width,height,r_frame_rate', '-of', 'json', args.render],
                           capture_output=True, text=True)
    info = json.loads(probe.stdout)['streams'][0]
    num, den = info['r_frame_rate'].split('/')
    fps = float(num) / float(den)
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', args.render, '-f', 'rawvideo',
                            '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', '%dx%d' % SLOT, '-r', str(fps), '-i', '-', '-an',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                            '-pix_fmt', 'yuv420p', args.out], stdin=subprocess.PIPE)
    fw, fh = info['width'], info['height']
    n = 0
    while True:
        buf = dec.stdout.read(fw * fh * 3)
        if len(buf) < fw * fh * 3:
            break
        frame = Image.frombytes('RGB', (fw, fh), buf)
        enc.stdin.write(np.asarray(composite_frame(plate, frame, tf)).tobytes())
        n += 1
    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    enc.wait()
    print('wrote %s (%d frames)' % (args.out, n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
