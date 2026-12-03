# Privacy Policy - Quran Ayah Daily

Quran Ayah Daily is a personal automation run by its owner, Mohammed Hegazy.

What it does: once a day it builds a short video for one Quran ayah and, only when
the owner switches publishing on, uploads that video to the owner's own YouTube
channel through the YouTube Data API.

Data it handles:

- Quran text and audio from the public AlQuran Cloud API (api.alquran.cloud).
- Background clips from Pixabay when configured.
- The Google/YouTube OAuth refresh token of the owner's own channel, stored as an
  encrypted GitHub Actions secret in this repository. It is used only to upload
  videos to that channel and is never sent anywhere else.

It collects, stores, and shares no personal data about anyone. No analytics, no
tracking, no ads. No data is sold or given to third parties.

Contact: mohamed12hegazy11@gmail.com
