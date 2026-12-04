# Deploying SentenceBuster to Cloudflare Pages

This repo (`Documents/GitHub/sentencebuster`, remote `origin` → `pastepotpete/sentencebuster`) is an Astro 5 + MDX static site. The original Python/Streamlit proof-of-concept is archived untouched inside `humanizer-app/`.

## 1. Connect to Cloudflare Pages (one-time, $0/month)

1. Open the Cloudflare dashboard → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**.
2. Select `pastepotpete/sentencebuster`.
3. Build settings:
   - **Framework preset:** Astro
   - **Build command:** `npm run build`
   - **Build output directory:** `dist`
4. Click **Save and Deploy**.

## 2. Attach `sentencebuster.com`

1. In the Pages project → **Custom domains** → **Set up a custom domain**.
2. Add `sentencebuster.com` (and optionally `www.sentencebuster.com`).

## 3. Publishing & AI Images

- Posts live in `src/content/posts/*.md` or `*.mdx`.
- Templates: `quick-hit`, `listicle`, `dispatch`, `rant`.
- Drop KlingAI / X / Muse images into `_image-incoming/<slug>/` and run `npm run ingest-images` (or `node scripts/ingest-images.mjs --bw` for high-contrast xerox B&W).
- Commit and push to `main` — Cloudflare Pages rebuilds automatically in ~1 minute.
