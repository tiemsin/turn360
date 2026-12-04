# Turn360: short stories at turn360.uk

## One-time setup

1. Create a GitHub repository (public on the free plan), with a `main` branch.
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.** Do this first.
3. Upload everything in this folder (**Add file → Upload files**).
4. The `.github` folder is hidden on many computers and is easy to miss. If it did not upload,
   use **Add file → Create new file**, type `.github/workflows/publish.yml` as the name,
   paste in the contents of that file and commit.
5. Open the **Actions** tab and wait for a green tick. If nothing ran, choose
   **Publish site → Run workflow**.

## Connect turn360.uk

1. Recommended first: verify the domain in your GitHub **account** settings → Pages
   (add the TXT record GitHub shows you). This stops others claiming it.
2. Repository **Settings → Pages → Custom domain**: `turn360.uk` → Save.
3. At your domain registrar add:

| Type  | Name | Value |
|-------|------|-------|
| A     | @    | 185.199.108.153 |
| A     | @    | 185.199.109.153 |
| A     | @    | 185.199.110.153 |
| A     | @    | 185.199.111.153 |
| AAAA  | @    | 2606:50c0:8000::153 |
| AAAA  | @    | 2606:50c0:8001::153 |
| AAAA  | @    | 2606:50c0:8002::153 |
| AAAA  | @    | 2606:50c0:8003::153 |
| CNAME | www  | YOUR-USERNAME.github.io |

   Remove any old parking records for `@` and `www`. Do not add a wildcard (`*`) record.
4. DNS can take up to 24 hours. Then tick **Enforce HTTPS**.

No `CNAME` file is needed: GitHub ignores it when publishing with Actions.

## Add a story

1. Copy `_story-template.html`, rename it (for example `the-red-kite.html`) and write.
2. Name the cover the same way: `the-red-kite.jpg`. A 2:3 shape works best (800 × 1200),
   ideally under 300 KB.
3. Drag the HTML file into the repository root, and the picture into `covers/`
   (the root also works). Commit to `main`.

After a minute or two the story is listed A–Z and, being the newest, is featured.

- `index.html` is generated for you. You never edit or upload it.
- Re-uploading a file with the same name updates the story and keeps its original date.
- Add `<meta name="date" content="2027-01-15">` to set a date yourself. The two samples
  have one, so delete them or leave them as you like.
- Delete a file to remove a story.
- Files beginning with `_` are treated as drafts and not published on the site
  (they are still visible in a public repository).
- For safety, scripts, embeds and custom styling in story files are removed.

## AdSense

1. Edit `contact_email` in `site.json` and make sure that address works.
2. Publish some original stories, then apply to AdSense with turn360.uk.
3. When you have your IDs, fill in `adsense_client` (`ca-pub-…`), `adsense_slot_side`
   and `adsense_slot_bottom`. `ads.txt` is then created automatically. If Google asks
   you to add its code before approval, filling in `adsense_client` alone does that.
4. In AdSense, **Privacy & messaging**, publish a European regulations message.
   A Google-certified consent tool is required for UK, EEA and Swiss visitors.
5. Review `pages/privacy.html` so that it matches what you actually do.

Set `show_ad_placeholders` to `false` to hide the dashed boxes while you wait.

## Security

- Static files only: no database, logins or server code.
- Story HTML is filtered through an allow-list.
- Without ads, a strict Content Security Policy is applied. With AdSense on it is relaxed,
  because Google only supports nonce-based policies, which GitHub Pages cannot generate.
- Turn on two-factor authentication for your GitHub and domain registrar accounts.

## Preview on your computer (optional)

    python3 build.py
    python3 -m http.server -d _site

Then open http://localhost:8000
