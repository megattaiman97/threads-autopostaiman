# Threads auto-poster: set up your own

Posts your listings to Threads at 1 PM and 8 PM, then replies with the details and your WhatsApp link.
The code is done. You only connect your own accounts. Allow about an hour the first time.

**Easiest way:** open this folder in the Claude desktop app (Code tab) and type:

> Read START-HERE.md and CLAUDE.md, then set this up with me one step at a time. Wait for me to finish each step.

**Never paste a key or password into a chat, WhatsApp or a file.** You paste keys only into the GitHub secrets page.

## 1. Your details
Give Claude your name and WhatsApp number (like `60123456789`). It fills in `config.json`.
Ask your agency which registration details your posts must show. Put them in `signature`, and they appear in every reply.

## 2. GitHub (free)
1. Sign up at github.com.
2. Click **+ > New repository**. Name it `threads-autopost`, choose **Public**, and leave the README off.
   It must be public because Threads downloads your photos from it. Anyone can see what you upload, including posts that haven't gone out yet.
3. Ask Claude to upload this folder to it. Sign in yourself when asked.

## 3. Threads permission (Meta)
1. Go to developers.facebook.com, log in, and register as a developer (free).
2. **My Apps > Create App > Access the Threads API**. Any name works.
3. Open **Use cases > Access the Threads API > Customize** and add:
   `threads_basic`, `threads_content_publish`
4. **App roles > Roles > Add people > Threads Tester**: add your own Threads username.
5. In the Threads app on your phone: **Settings > Account > Website permissions > Invites**, then accept.
6. Back on the Meta page: **Use cases > Access the Threads API > Settings > User Token Generator**. Click **Generate access token** and copy it.

Meta moves these buttons sometimes. If yours looks different, tell Claude what you see, but don't show it the key.

## 4. Save the keys in GitHub
In your repository: **Settings > Secrets and variables > Actions > New repository secret**.

| Name | What to paste |
|---|---|
| `THREADS_TOKEN` | The key from step 3 |
| `GH_PAT` | A GitHub key, so the Threads key can renew itself (see below) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Optional, for a Telegram message after each post |

To make `GH_PAT`: your profile photo **> Settings > Developer settings > Fine-grained tokens > Generate new token**.
Choose only your `threads-autopost` repository, with **Secrets: Read and write**. Put its expiry date in your calendar.

## 5. Test
In GitHub open **Actions > Post to Threads > Run workflow** and go in order:
1. **Check my key** shows which account it posts as. Make sure it's yours.
2. Make one post with Claude, approve it, then run **Preview only** with its post id. Nothing goes out.
3. **Post for real** with the same post id. Check it on Threads, including the reply and WhatsApp link.

Two days later, run **Renew Threads key** once and check that it turns green. A new key can't be renewed on its first day.

## Telegram inbox (optional)
Send photos and videos to your own Telegram bot from your phone, and they become Threads posts.

1. In Telegram, open **@BotFather**, send `/newbot` and follow it. Copy the key it gives you.
2. Save that key in GitHub secrets as `TELEGRAM_BOT_TOKEN`.
3. Send your bot any message, then in GitHub open **Actions > Collect from Telegram > Run workflow**.
   The bot replies with your chat id. Save it in GitHub secrets as `TELEGRAM_CHAT_ID`.
   From then on the bot only listens to you.

To make a post, send the photos and videos as **one album**, with the post in the caption:

```
POV : balik kerja terus rasa macam staycation
Balcony view sampai ke tasik
📍Cyberjaya, Selangor
---
Cyberjaya, Selangor
Freehold | 2 bedrooms 2 bathrooms
From RM450k
WhatsApp me 👇
```

Above the `---` line is the post, below it is the reply. Your WhatsApp link is added for you.
Within 15 minutes the bot puts it in the next free time (1 PM or 8 PM) and sends you a preview.
**Nothing goes out until you send `/approve` with its id.** Other commands: `/list`, `/cancel ID`, `/approve all`.

- Up to 20 photos or videos per post. Telegram only lets the bot take files up to 20 MB, so send long videos shorter.
- The location hidden in photos and videos is removed before anything is saved.
- Everything you send the bot ends up public in your GitHub repository, so never send client details or unit numbers.

## Every week
1. Make one folder per listing in `inbox/`, with the photos and a filled-in `details.txt`.
2. Tell Claude: **"prepare next week's posts"**.
3. Read every caption, then say **"approve all"**. Nothing goes out until you do.

## If something goes wrong
- **Stop everything:** GitHub > Actions > Post to Threads > **...** > Disable workflow.
- **Late posts:** GitHub can start late, so each time has two back-up runs. Posts over 10 hours late are skipped.
- **A red cross in Actions:** open it, copy the message and ask Claude.
