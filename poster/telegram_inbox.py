#!/usr/bin/env python3
"""Telegram inbox. GitHub Actions runs this every 15 minutes.

Send your bot an album of photos and videos, with the post as the caption:

    POV : balik kerja terus rasa macam staycation
    Balcony view sampai ke tasik
    📍Cyberjaya, Selangor
    ---
    Cyberjaya, Selangor
    Freehold | 2 bedrooms 2 bathrooms
    From RM450k
    WhatsApp me 👇

Above the --- line is the Threads post, below it the reply (the code adds your
WhatsApp link). The bot puts it in the next free time slot, sends you a preview,
and posts nothing until you send /approve with its id.

Commands: /approve ID (or /approve all), /cancel ID, /list, /help

  python3 poster/telegram_inbox.py fetch OUT_DIR    read new messages, download and clean the files
  python3 poster/telegram_inbox.py apply OUT_DIR    add them to queue/queue.json (run on the latest copy)
  python3 poster/telegram_inbox.py send OUT_DIR     send the replies, after the queue is saved

Only messages from TELEGRAM_CHAT_ID are used. Anyone else who finds the bot is ignored.
"""
import datetime as dt
import json
import os
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import media  # noqa: E402
import post as poster  # noqa: E402

STATE = os.path.join(poster.ROOT, "queue", "telegram_state.json")
MIN_LEAD = dt.timedelta(hours=1)  # a new post is never put less than an hour from now
MAX_FILE_MB = 20                  # bots can only download files up to 20 MB
HELP = ("Send me photos and videos as one album, with the post as the caption.\n"
        "Put a line with only --- between the post and the reply.\n\n"
        "/list  waiting posts\n/approve ID  approve one (or /approve all)\n/cancel ID  remove one")


# ---------- Telegram ----------

def token():
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def owner():
    return os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def tg(method, params=None):
    url = f"https://api.telegram.org/bot{token()}/{method}"
    data = urllib.parse.urlencode(params or {}).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=60) as r:
            body = json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b"{}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"could not reach Telegram ({e.reason})") from None
    if not body.get("ok"):
        raise RuntimeError(f"Telegram said: {body.get('description', 'unknown error')}")
    return body["result"]


def download(file_id, dst):
    info = tg("getFile", {"file_id": file_id})
    url = f"https://api.telegram.org/file/bot{token()}/{info['file_path']}"
    with urllib.request.urlopen(url, timeout=300) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)
    return os.path.splitext(info["file_path"])[1].lower()


def say(text, chat=None):
    try:
        tg("sendMessage", {"chat_id": chat or owner(), "text": text[:4000]})
    except Exception as e:
        print(f"(Telegram message not sent: {e})")


# ---------- fetch ----------

def media_of(msg):
    """(file_id, size, kind) for a photo, video or photo/video file, else None."""
    if msg.get("photo"):
        p = msg["photo"][-1]  # the biggest size
        return p["file_id"], p.get("file_size", 0), "photo"
    if msg.get("video"):
        v = msg["video"]
        return v["file_id"], v.get("file_size", 0), "video"
    d = msg.get("document")
    if d and (d.get("mime_type", "").startswith(("image/", "video/"))):
        return d["file_id"], d.get("file_size", 0), "video" if d["mime_type"].startswith("video/") else "photo"
    return None


def fetch(out):
    if not token():
        print("Telegram is not set up (no TELEGRAM_BOT_TOKEN secret). Nothing to do.")
        return
    state = poster.load(STATE) if os.path.exists(STATE) else {"offset": 0}
    updates = tg("getUpdates", {"offset": state["offset"], "timeout": 0,
                                "allowed_updates": json.dumps(["message"])})
    if not updates:
        print("No new messages.")
        return
    os.makedirs(out, exist_ok=True)
    batch = {"offset": updates[-1]["update_id"] + 1, "groups": [], "commands": [], "notes": []}
    groups = {}
    for u in updates:
        msg = u.get("message")
        if not msg:
            continue
        chat = str(msg["chat"]["id"])
        if not owner():
            # First-time setup: tell the sender their chat id, in Telegram only (logs are public).
            say(f"Your chat id is {chat}\nSave it in GitHub as the TELEGRAM_CHAT_ID secret.", chat)
            continue
        if chat != owner():
            continue  # a stranger found the bot
        text = (msg.get("text") or "").strip()
        if text.startswith("/"):
            batch["commands"].append(text)
            continue
        m = media_of(msg)
        if not m:
            if text:
                batch["notes"].append("I only read photos and videos. Put the post in the album's caption.\n\n" + HELP)
            continue
        key = f"tg-{msg.get('media_group_id') or msg['message_id']}"
        g = groups.get(key)
        if not g:
            g = groups[key] = {"source": key, "caption": "", "files": [], "errors": []}
            batch["groups"].append(g)
        if msg.get("caption"):
            g["caption"] = msg["caption"]
        file_id, size, kind = m
        if size > MAX_FILE_MB * 1024 * 1024:
            g["errors"].append(f"a {kind} is over {MAX_FILE_MB} MB, so Telegram won't give it to me. Send a smaller one.")
            continue
        n = len(g["files"]) + len(g["errors"]) + 1
        raw = os.path.join(out, f"raw-{key}-{n}")
        try:
            ext = download(file_id, raw)
            if kind == "video" and ext not in media.VIDEO_EXT:
                ext = ".mp4"
            os.rename(raw, raw + ext)
            folder = os.path.join(out, key)
            os.makedirs(folder, exist_ok=True)
            g["files"].append(os.path.join(key, media.clean(raw + ext, folder, n)))
        except Exception as e:
            g["errors"].append(f"could not use a {kind}: {e}")
    with open(os.path.join(out, "batch.json"), "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)
    print(f"{len(updates)} message(s): {len(batch['groups'])} album(s), {len(batch['commands'])} command(s)")


# ---------- apply ----------

def split(text):
    lines = text.strip().splitlines()
    if "---" in [l.strip() for l in lines]:
        i = [l.strip() for l in lines].index("---")
        return "\n".join(lines[:i]).strip(), "\n".join(lines[i + 1:]).strip()
    return text.strip(), ""


def next_slot(q, cfg):
    taken = {p["slot"] for p in q["posts"]} | {p["id"] for p in q["posts"]}
    start = poster.now() + MIN_LEAD
    day = start.date()
    for _ in range(366):
        for t in sorted(cfg["slots"]):
            slot = f"{day} {t}"
            when = dt.datetime.strptime(slot, "%Y-%m-%d %H:%M").replace(tzinfo=poster.MYT)
            pid = f"{day}-{t.replace(':', '')}"
            if when >= start and slot not in taken and pid not in taken:
                return slot, pid
        day += dt.timedelta(days=1)
    raise RuntimeError("no free time slot in the next year")


def nice(slot):
    return dt.datetime.strptime(slot, "%Y-%m-%d %H:%M").strftime("%a %d %b, %I:%M %p")


def preview(p, cfg):
    bad = poster.problems(p, cfg)
    reply = poster.reply_text(p, cfg) or "(no reply)"
    text = (f"New post {p['id']}\n{nice(p['slot'])}, {len(p['photos'])} file(s)\n\n"
            f"--- post ---\n{p['caption'] or '(no caption yet)'}\n\n--- reply ---\n{reply}\n\n")
    if bad:
        return text + "Can't be approved yet: " + "; ".join(bad) + f"\nSend /cancel {p['id']} and send the album again with a caption."
    return text + f"Nothing goes out until you send:\n/approve {p['id']}\n\nTo remove it: /cancel {p['id']}"


def waiting(q):
    return [p for p in sorted(q["posts"], key=lambda p: p["slot"]) if p.get("status") == "queued"]


def command(text, q, cfg):
    word, *args = text.split()
    word = word.split("@")[0].lower()
    if word == "/list":
        w = waiting(q)
        if not w:
            return "No posts waiting."
        return "\n\n".join(f"{p['id']}  {'✅ approved' if p.get('approved') is True else '⏳ not approved'}\n"
                           f"{nice(p['slot'])}\n{(p.get('caption') or '(no caption)').splitlines()[0]}" for p in w)
    if word == "/approve":
        if not args:
            return "Which one? Send /approve ID, or /approve all. /list shows the ids."
        todo = [p for p in waiting(q) if p.get("approved") is not True and ("all" in args or p["id"] in args)]
        if not todo:
            return "Nothing to approve with that id. /list shows the ids."
        out = []
        for p in todo:
            bad = poster.problems(p, cfg)
            if bad:
                out.append(f"❌ {p['id']} not approved: {'; '.join(bad)}")
            else:
                p["approved"] = True
                out.append(f"✅ {p['id']} approved, goes out {nice(p['slot'])}")
        return "\n".join(out)
    if word == "/cancel":
        hit = [p for p in waiting(q) if p["id"] in args]
        for p in hit:
            p.update(status="cancelled", approved=False)
        return "\n".join(f"🗑 {p['id']} removed" for p in hit) or "No waiting post with that id. /list shows the ids."
    return HELP


def apply(out):
    path = os.path.join(out, "batch.json")
    if not os.path.exists(path):
        return False
    batch, q, cfg = poster.load(path), poster.load(poster.QUEUE), poster.load(poster.CONFIG)
    state = poster.load(STATE) if os.path.exists(STATE) else {"offset": 0}
    seen = {p.get("source") for p in q["posts"]}
    msgs = list(batch["notes"])
    for g in batch["groups"]:
        if g["source"] in seen:
            continue  # already added by an earlier run
        if not g["files"]:
            msgs.append("I couldn't use that album: " + "; ".join(g["errors"] or ["no files"]))
            continue
        files = g["files"][:20]
        dest = os.path.join(poster.ROOT, "queue", "photos", g["source"])
        os.makedirs(dest, exist_ok=True)
        for f in files:
            shutil.copy(os.path.join(out, f), os.path.join(dest, os.path.basename(f)))
        caption, reply = split(g["caption"])
        slot, pid = next_slot(q, cfg)
        p = {"id": pid, "slot": slot, "listing": "telegram", "source": g["source"],
             "photos": [f"queue/photos/{g['source']}/{os.path.basename(f)}" for f in files],
             "caption": caption, "reply": reply or ("WhatsApp me 👇" if caption else ""),
             "approved": False, "status": "queued"}
        q["posts"].append(p)
        note = preview(p, cfg)
        if g["errors"] or len(g["files"]) > 20:
            note += "\n\nLeft out: " + "; ".join(g["errors"] + (["files after the 20th"] if len(g["files"]) > 20 else []))
        msgs.append(note)
    for c in batch["commands"]:
        msgs.append(command(c, q, cfg))
    state["offset"] = max(state.get("offset", 0), batch["offset"])
    poster.save_queue(q)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
    with open(os.path.join(out, "outbox.json"), "w", encoding="utf-8") as f:
        json.dump(msgs, f, ensure_ascii=False)
    print(f"added {sum(1 for g in batch['groups'] if g['source'] not in seen and g['files'])} post(s)")
    return True


def send(out):
    path = os.path.join(out, "outbox.json")
    for m in (poster.load(path) if os.path.exists(path) else []):
        say(m)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("fetch", "apply", "send"):
        sys.exit(__doc__)
    {"fetch": fetch, "apply": apply, "send": send}[sys.argv[1]](sys.argv[2])
