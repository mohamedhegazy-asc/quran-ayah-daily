# quran-ayah-daily

Fully automatic daily Quran-ayah video, free tools only, no manual steps.

- Every day at **8:00 PM Cairo time** a GitHub Actions run builds one vertical
  video (1080x1920): consecutive **full ayahs** (never cut mid-ayah, never
  crossing a surah boundary) so the video lands around 20-25 seconds.
- Ayah text: [AlQuran Cloud](https://alquran.cloud/) `quran-uthmani` edition
  (Uthmani script with full tashkeel). Audio: Sheikh Minshawi (murattal),
  per-ayah files from `cdn.islamic.network`. **Quran text and audio always come
  from the API verbatim, never from an AI.**
- AI (Gemini) writes only the YouTube title, description and hashtags.
- Backgrounds: vertical nature clips from Pixabay (darkened), or animated
  gradients if `PIXABAY_API_KEY` is not set.
- The ayah counter lives in `state.json` and walks the whole Quran in order.

## Publishing to YouTube

Off by default. To enable, set repository **variables** (Settings > Secrets and
variables > Actions > Variables):

- `PUBLISH` = `true`
- `YT_PRIVACY` = `private` (or `unlisted` / `public`)

Secrets needed: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
(OAuth client for the channel), plus `GEMINI_API_KEY` and `PIXABAY_API_KEY`.
Note: an unaudited Google OAuth app can only upload as **private**; public
publishing requires the app to pass Google's verification.

## Change the daily time

Edit `.github/workflows/daily.yml` -> the two `cron:` lines at the top
(comments explain the math). GitHub cron is UTC; Cairo is UTC+2 in winter and
UTC+3 in summer (Egypt DST: last Friday of April to last Thursday of October).
The month ranges in the cron lines can drift by about an hour for a few days
around the DST switch weeks.

## Test one ayah without touching the counter

Actions > daily-ayah-video > Run workflow > set `ayah` (e.g. `55:27`).
The rendered video and metadata appear as run artifacts (kept 14 days).

Files: `pipeline.py` builds the video, `publish.py` uploads to YouTube.
Generated videos are never committed to this repo.
