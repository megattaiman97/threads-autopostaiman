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

## Every week
1. Make one folder per listing in `inbox/`, with the photos and a filled-in `details.txt`.
2. Tell Claude: **"prepare next week's posts"**.
3. Read every caption, then say **"approve all"**. Nothing goes out until you do.

## If something goes wrong
- **Stop everything:** GitHub > Actions > Post to Threads > **...** > Disable workflow.
- **Late posts:** GitHub can start late, so each time has two back-up runs. Posts over 10 hours late are skipped.
- **A red cross in Actions:** open it, copy the message and ask Claude.
