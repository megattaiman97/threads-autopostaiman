"""Clean photos and videos before they go into the public repository.

Every photo is redrawn as a new JPG, so no GPS location or camera data is kept.
Every video is copied without its metadata (iPhones store the location there).
Photos need the pillow package; videos need ffmpeg.
"""
import json
import os
import shutil
import subprocess

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp")
VIDEO_EXT = (".mp4", ".mov", ".m4v")


def is_video(path):
    return path.lower().endswith(VIDEO_EXT)


def clean_image(src, dst):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise RuntimeError("needs one package first:  python3 -m pip install pillow pillow-heif")
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()  # iPhone HEIC photos
    except ImportError:
        pass
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1440, 1440))
        clean = Image.new("RGB", im.size)  # new picture, so no GPS or camera data is kept
        clean.paste(im)
        clean.save(dst, quality=88)


def _codecs(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name",
                          "-of", "json", src], capture_output=True, text=True, check=True).stdout
    streams = json.loads(out).get("streams", [])
    video = next((s["codec_name"] for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s["codec_name"] for s in streams if s.get("codec_type") == "audio"), None)
    return video, audio


def clean_video(src, dst):
    """MP4 with H.264/HEVC and AAC, as Threads wants, and no metadata or location."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("videos need ffmpeg installed")
    video, audio = _codecs(src)
    if not video:
        raise RuntimeError("this file has no video in it")
    copy = video in ("h264", "hevc") and audio in (None, "aac")
    codec = ["-c", "copy"] if copy else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                                         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k"]
    if copy and video == "hevc":
        codec += ["-tag:v", "hvc1"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-map", "0:v:0", "-map", "0:a:0?",          # only picture and sound, no location track
                    "-map_metadata", "-1", "-map_metadata:s:v", "-1", "-map_metadata:s:a", "-1",
                    "-map_chapters", "-1", *codec, "-movflags", "+faststart", dst],
                   check=True, capture_output=True)


def clean(src, out_dir, number):
    """Clean one file into out_dir as 01.jpg / 02.mp4 ... and return the new file name."""
    if is_video(src):
        name = f"{number:02d}.mp4"
        clean_video(src, os.path.join(out_dir, name))
    else:
        name = f"{number:02d}.jpg"
        clean_image(src, os.path.join(out_dir, name))
    return name
