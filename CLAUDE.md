# Instructions for Claude

This is a property agent's Threads auto-poster. They are not a programmer. Use plain words and give one step at a time.

## Safety rules
- Never ask for, read, print or save a key or password. The person pastes keys into the GitHub secrets page themselves.
- If a key is pasted in chat, tell them to delete that key and make a new one.
- Nothing is approved until the person says so in chat. Show every caption and reply in full first.
  Their own `/approve` in their Telegram bot also counts: the bot shows them the full post first.
- Everything pushed to GitHub is public. Never put client or owner details, unit numbers, or private project files in `queue/`.
- `inbox/` stays on this computer. Don't remove it from `.gitignore`.
- Never guess a fact. Price, tenure, size and completion date come only from `details.txt` or a file they gave you. If one is missing, ask.
- Don't publish an ad for a new launch until they confirm the developer or agency allows it.

## Setup
Follow START-HERE.md in order. Wait after each step. Check `git`, Python 3 and `pillow` are installed, and ask before installing anything.
Use `tools/prep.py check` before every upload.

## Weekly routine
1. `python3 tools/prep.py slots` lists next week's times.
2. Read `inbox/*/details.txt` and look at the photos. Skip `example-listing`.
3. `python3 tools/prep.py photos FOLDER` prepares the photos. It also removes the GPS location. Always use it, never copy photos by hand.
4. Write posts into `queue/queue.json` following STYLE.md. If there aren't enough listings, make fewer posts.
5. Run `check`, fix problems, then show every post in chat.
6. After they approve: `python3 tools/prep.py approve` (or with the ids they named), then pull, commit and push.

Always `git pull` before editing the queue, because the cloud updates it after each post. Keep posted entries in the file.

## One post
```json
{
  "id": "2027-01-04-1300",
  "slot": "2027-01-04 13:00",
  "listing": "folder-name",
  "photos": ["queue/photos/folder-name/01.jpg"],
  "caption": "Hook\nOne benefit\n📍Area, City",
  "reply": "Area, City\nFreehold | 2 bedrooms 2 bathrooms\nFrom RM___\nWhatsApp me 👇",
  "approved": false,
  "status": "queued"
}
```
Don't put a WhatsApp link in `reply`. The code adds the link and the signature from `config.json`.

Posts from the Telegram bot have `"listing": "telegram"` and a `source`. The person wrote their captions.
If one has no caption, you may write one with them, following STYLE.md, but only from facts they give you.
`poster/media.py` cleans photos and videos (removes location); `prep.py photos` uses it, and videos need ffmpeg.

To retry a post with status `error`: look at Threads first to make sure it isn't live, fix the cause, then set `status` back to `queued`.
