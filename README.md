# quran-ayah-daily

Makes one short vertical video per day for the next Quran ayah, automatically.

- Ayah text (Uthmani script) and recitation (Minshawi murattal) come from the
  AlQuran Cloud API (api.alquran.cloud) - never written by an AI.
- Optional AI (Gemini) writes only the video title, description and hashtags.
- Backgrounds come from Pixabay clips when `PIXABAY_API_KEY` is set, otherwise an
  animated gradient is used. The Amiri font is downloaded automatically from the
  google/fonts repo on each run.
- Runs daily on GitHub Actions (08:00 Africa/Cairo winter time). The ayah counter
  lives in `state.json` and is committed back after each scheduled run.
- The video and metadata are uploaded as build artifacts (kept 14 days).
- YouTube publishing (`publish.py`) is built but OFF: it runs only when the repo
  variable `PUBLISH=true` is set, using the OAuth secrets below. Until then
  nothing is posted anywhere. Note: a Google OAuth app that has not passed
  Google's audit can only upload videos as private.

## Secrets (Settings > Secrets and variables > Actions)

- `PIXABAY_API_KEY` (optional): nature clip backgrounds
- `GEMINI_API_KEY` (optional): AI-written title/description/hashtags
- `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` (only when publishing):
  OAuth credentials for the YouTube channel

## Variables (Settings > Secrets and variables > Actions)

- `PUBLISH` = `true` enables the YouTube upload step (anything else keeps it off)
- `YT_PRIVACY` = `private` (default), `unlisted` or `public`

## Manual run

Actions > daily-ayah-video > Run workflow. An optional `ayah` input like `55:27`
renders a test video without advancing the counter.
