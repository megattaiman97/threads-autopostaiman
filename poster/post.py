#!/usr/bin/env python3
"""Threads auto-poster. GitHub Actions runs this on a timer.

It takes the next approved post in queue/queue.json that is due, publishes the
photos and videos with the caption to Threads, then replies to it with the details and your
WhatsApp link. No extra packages needed (Python 3.9+).

  python3 poster/post.py --dry-run     show what would go out, post nothing
  python3 poster/post.py --whoami      show which Threads account the key posts as
  python3 poster/post.py --id POST_ID  post one approved post now
  python3 poster/post.py               post whatever is due

Keys come from GitHub secrets, never from this file:
  THREADS_TOKEN                            needed
  TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID  optional, for a message after each post
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.threads.net/v1.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, "queue", "queue.json")
CONFIG = os.path.join(ROOT, "config.json")
MYT = dt.timezone(dt.timedelta(hours=8))  # Malaysia time
LATE_HOURS = 10    # a post more than 10 hours late is skipped
TEXT_MAX = 500     # Threads limit
REPLY_WAIT = 20    # seconds between the post and its reply
POLL_WAIT = 5
VIDEO_EXT = (".mp4", ".mov")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_queue(q):
    with open(QUEUE, "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False, indent=2)
        f.write("\n")


def now():
    return dt.datetime.now(MYT)


def slot_time(post):
    return dt.datetime.strptime(post["slot"], "%Y-%m-%d %H:%M").replace(tzinfo=MYT)


def api(method, path, params, token):
    data = urllib.parse.urlencode(dict(params, access_token=token))
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data}")
    else:
        req = urllib.request.Request(url, data=data.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Threads said {e.code}: {e.read().decode(errors='replace')}") from None


# ---------- checks ----------

def whatsapp_number(cfg):
    n = re.sub(r"\D", "", cfg.get("whatsapp_number", ""))
    return n if n.startswith("60") and 11 <= len(n) <= 12 else None


def reply_text(post, cfg):
    """Details, your signature, then the WhatsApp link on its own last line.
    Threads refuses wa.me links with ?text= in them, so the link is kept plain."""
    if not post.get("reply"):
        return ""
    parts = [post["reply"].strip(), cfg.get("signature", "").strip(), f"wa.me/{whatsapp_number(cfg)}"]
    return "\n".join(p for p in parts if p)


def problems(post, cfg):
    out = []
    if not whatsapp_number(cfg):
        out.append("put your own WhatsApp number in config.json, like 60123456789")
    if not post.get("caption", "").strip():
        out.append("no caption")
    if len(post.get("caption", "")) > TEXT_MAX:
        out.append(f"caption is {len(post['caption'])} characters (max {TEXT_MAX})")
    if len(reply_text(post, cfg)) > TEXT_MAX:
        out.append(f"reply is {len(reply_text(post, cfg))} characters (max {TEXT_MAX})")
    photos = post.get("photos", [])
    if not 1 <= len(photos) <= 20:
        out.append(f"{len(photos)} photos or videos (needs 1 to 20)")
    for p in photos:
        full = os.path.join(ROOT, p)
        video = p.lower().endswith(VIDEO_EXT)
        if not (video or p.lower().endswith((".jpg", ".jpeg", ".png"))):
            out.append(f"{p} must be a JPG, PNG or MP4")
        limit = 95 if video else 8  # GitHub refuses files over 100 MB
        if not os.path.exists(full):
            out.append(f"missing file {p}")
        elif os.path.getsize(full) > limit * 1024 * 1024:
            out.append(f"{p} is over {limit} MB")
    return out


def pick_due(q):
    """The earliest approved post whose time has come. Very late ones are marked missed."""
    for post in sorted(q["posts"], key=lambda p: p["slot"]):
        if post.get("status") != "queued" or post.get("approved") is not True:
            continue
        late = now() - slot_time(post)
        if late < dt.timedelta(0):
            continue
        if late > dt.timedelta(hours=LATE_HOURS):
            post["status"] = "missed"
            print(f"{post['id']}: missed, more than {LATE_HOURS} hours late")
            continue
        return post
    return None


# ---------- posting ----------

def photo_url(path):
    """Threads downloads each photo from this public link."""
    repo, ref = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("PHOTO_REF", "main")
    if not repo:
        raise RuntimeError("real posts must run from GitHub Actions, not from your computer")
    return f"https://raw.githubusercontent.com/{repo}/{ref}/{urllib.parse.quote(path)}"


def wait_ready(cid, token):
    for _ in range(120):  # videos can take a few minutes
        r = api("GET", cid, {"fields": "status,error_message"}, token)
        if r.get("status") == "FINISHED":
            return
        if r.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threads could not process it: {r.get('error_message')}")
        time.sleep(POLL_WAIT)
    raise RuntimeError("Threads took too long to process it")


def publish(params, token):
    """Two steps: create a draft, wait until Threads is ready, then publish it."""
    cid = api("POST", "me/threads", params, token)["id"]
    wait_ready(cid, token)
    for i in range(4):
        try:
            return api("POST", "me/threads_publish", {"creation_id": cid}, token)["id"]
        except RuntimeError as e:
            # Threads sometimes says "not found" just after a draft is ready
            if i == 3 or ('"code":24' not in str(e) and "cannot be found" not in str(e)):
                raise
            time.sleep(POLL_WAIT * (i + 1))


def media_params(path):
    if path.lower().endswith(VIDEO_EXT):
        return {"media_type": "VIDEO", "video_url": photo_url(path)}
    return {"media_type": "IMAGE", "image_url": photo_url(path)}


def publish_photos(post, token):
    photos, caption = post["photos"], post["caption"]
    if len(photos) == 1:
        return publish(dict(media_params(photos[0]), text=caption), token)
    children = [api("POST", "me/threads", dict(media_params(p), is_carousel_item="true"), token)["id"]
                for p in photos]
    for c in children:
        wait_ready(c, token)
    return publish({"media_type": "CAROUSEL", "children": ",".join(children), "text": caption}, token)


def already_live(post, token):
    """Stops double posting: is this exact caption among the account's latest posts?"""
    recent = api("GET", "me/threads", {"fields": "id,text,permalink", "limit": 10}, token).get("data", [])
    return next((r for r in recent if (r.get("text") or "").strip() == post["caption"].strip()), None)


def tell_me(text):
    """Optional Telegram message. A Telegram problem never stops a post."""
    bot, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (bot and chat):
        return
    try:
        data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{bot}/sendMessage", data=data, timeout=30).read()
    except Exception:
        print("(Telegram message not sent)")


def post_one(q, post, cfg, dry_run):
    """Returns True if all went well."""
    print(f"Post {post['id']} for {post['slot']}, {len(post.get('photos', []))} photos")
    bad = problems(post, cfg)
    if bad:
        print("NOT POSTED: " + "; ".join(bad))
        if not dry_run:
            post.update(status="error", error="; ".join(bad))
            save_queue(q)
            tell_me(f"Threads post {post['id']} did not go out: {'; '.join(bad)}")
        return False
    if dry_run:
        print(f"--- caption ---\n{post['caption']}\n--- reply ---\n{reply_text(post, cfg)}\n(dry run: nothing posted)")
        return True

    token = os.environ.get("THREADS_TOKEN") or sys.exit("THREADS_TOKEN is not set in GitHub secrets")
    try:
        live = already_live(post, token)
        if live:
            post.update(status="posted", post_id=live["id"], permalink=live.get("permalink"),
                        error="already on Threads, so not posted again")
            save_queue(q)
            print("Already on Threads, so not posted again")
            return True
        media_id = publish_photos(post, token)
    except Exception as e:
        post.update(status="error", error=str(e)[:500])
        save_queue(q)
        print(f"FAILED: {e}")
        tell_me(f"Threads post {post['id']} failed: {str(e)[:300]}")
        return False

    # It is live now. Save that first, so a problem below can never cause a second post.
    post.update(status="posted", post_id=media_id, posted_at=f"{now():%Y-%m-%d %H:%M}", error=None)
    save_queue(q)
    ok = True
    try:
        post["permalink"] = api("GET", media_id, {"fields": "permalink"}, token).get("permalink")
        if post.get("reply"):
            time.sleep(REPLY_WAIT)
            post["reply_id"] = publish({"media_type": "TEXT", "text": reply_text(post, cfg),
                                        "reply_to_id": media_id}, token)
    except Exception as e:
        ok = False
        post["error"] = f"the post is live but the reply failed: {str(e)[:400]}"
        print(post["error"])
    save_queue(q)
    print(f"Posted: {post.get('permalink')}")
    tell_me(f"Posted on Threads: {post.get('permalink')}" + ("" if ok else "\nThe reply failed. Add it by hand."))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--whoami", action="store_true")
    ap.add_argument("--id")
    a = ap.parse_args()

    if a.whoami:
        token = os.environ.get("THREADS_TOKEN") or sys.exit("THREADS_TOKEN is not set in GitHub secrets")
        print(f"The key works. It posts as @{api('GET', 'me', {'fields': 'username'}, token)['username']}")
        return

    q, cfg = load(QUEUE), load(CONFIG)
    print(f"Now {now():%Y-%m-%d %H:%M} Malaysia time")
    if a.id:
        post = next((p for p in q["posts"] if p["id"] == a.id), None)
        if not post:
            sys.exit(f"No post called {a.id}")
        if post.get("status") == "posted":
            sys.exit(f"{a.id} was already posted")
        if not a.dry_run and post.get("approved") is not True:
            sys.exit(f"{a.id} is not approved yet")
    else:
        post = pick_due(q)
        if not post:
            print("Nothing due.")
            if not a.dry_run:
                save_queue(q)
            return
    sys.exit(0 if post_one(q, post, cfg, a.dry_run) else 1)


if __name__ == "__main__":
    main()
