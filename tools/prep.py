#!/usr/bin/env python3
"""Weekly helper. Claude runs this for you on your computer.

  python3 tools/prep.py photos FOLDER   copy photos from inbox/FOLDER, resized, with hidden location removed
  python3 tools/prep.py slots           list next week's posting times
  python3 tools/prep.py check           check every waiting post
  python3 tools/prep.py approve [IDS]   approve all waiting posts, or only these
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "poster"))
import post as poster  # noqa: E402


def photos(folder):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        sys.exit("Needs one package first:  python3 -m pip install pillow pillow-heif")
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()  # iPhone HEIC photos
    except ImportError:
        pass
    src = os.path.join(ROOT, "inbox", folder)
    out = os.path.join(ROOT, "queue", "photos", folder)
    names = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg", ".png", ".heic", ".webp")))
    if not names:
        sys.exit(f"No photos in inbox/{folder}")
    os.makedirs(out, exist_ok=True)
    paths = []
    for i, name in enumerate(names[:20], 1):
        with Image.open(os.path.join(src, name)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440, 1440))
            clean = Image.new("RGB", im.size)  # new picture, so no GPS or camera data is kept
            clean.paste(im)
            clean.save(os.path.join(out, f"{i:02d}.jpg"), quality=88)
        paths.append(f"queue/photos/{folder}/{i:02d}.jpg")
    print(json.dumps(paths, indent=2))


def slots():
    cfg, today = poster.load(poster.CONFIG), poster.now().date()
    monday = today + dt.timedelta(days=7 - today.weekday())
    for i in range(7):
        day = monday + dt.timedelta(days=i)
        for t in cfg["slots"]:
            print(f"{day}-{t.replace(':', '')}   {day} {t}   {day:%a}")


def waiting(q):
    return [p for p in q["posts"] if p.get("status") == "queued"]


def check():
    q, cfg, bad = poster.load(poster.QUEUE), poster.load(poster.CONFIG), 0
    ids = [p["id"] for p in q["posts"]]
    if len(ids) != len(set(ids)):
        print("BAD  two posts have the same id")
        bad += 1
    for p in waiting(q):
        pr = poster.problems(p, cfg)
        bad += bool(pr)
        print(f"{'BAD ' if pr else 'OK  '} {p['id']}  {'approved' if p.get('approved') is True else 'not approved'}  {'; '.join(pr)}")
    print(f"{len(waiting(q))} waiting, {bad} with problems")
    sys.exit(1 if bad else 0)


def approve(ids):
    q, cfg, n = poster.load(poster.QUEUE), poster.load(poster.CONFIG), 0
    for p in waiting(q):
        if ids and p["id"] not in ids:
            continue
        pr = poster.problems(p, cfg)
        if pr:
            print(f"not approved: {p['id']}: {'; '.join(pr)}")
            continue
        p["approved"] = True
        n += 1
    poster.save_queue(q)
    print(f"approved {n}")


if __name__ == "__main__":
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "photos" and args:
        photos(args[0])
    elif cmd in ("slots", "check"):
        {"slots": slots, "check": check}[cmd]()
    elif cmd == "approve":
        approve(args)
    else:
        sys.exit(__doc__)
