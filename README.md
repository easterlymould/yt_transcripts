# YouTube Transcript Checker

A Flask web app for fetching YouTube video transcripts and searching them against keyword groups. No API key required.

## Features

- **Single mode** — Paste a YouTube URL to fetch its transcript with title and author
- **Bulk mode** — Process up to 20 URLs at once with a progress bar and per-video results
- **Paste mode** — Paste a manually copied YouTube transcript (timestamps are stripped automatically)
- **Keyword search** — Select a keyword group from the dropdown to highlight matches across transcripts
- **Match navigation** — Navigate between keyword matches with prev/next arrows (single and paste modes)
- **Timestamps toggle** — View transcripts with or without timestamps

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

The app runs on `http://localhost:5004`.

## Keyword groups

Keyword groups are JSON files in the `keyword_groups/` directory. Each file defines a named set of keywords:

```json
{
  "name": "Example Group",
  "keywords": [
    "keyword_display",
    "some phrase",
    "=exact_word="
  ]
}
```

- Plain keywords match anywhere (e.g. `"climate"` matches `"acclimate"`)
- Keywords wrapped in `=...=` use word boundary matching (e.g. `"=trump="` matches `"trump"` but not `"trumped"`)
- `"keyword_display"` is a reserved sentinel value and is filtered out

## Rate limiting

The app enforces server-side rate limits to avoid getting your IP blocked by YouTube:

- Max **10 transcript fetches per minute**
- Max **40 transcript fetches per hour**
- Bulk mode adds a **5-second delay** between each video

If you hit the rate limit, wait a minute before trying again. If YouTube blocks your IP (persistent error even after waiting), try:

1. Restarting your router (may assign a new IP)
2. Using a VPN
3. Waiting — blocks typically clear within hours, though occasionally longer

## Project structure

```
app.py                  # Flask application
requirements.txt        # Python dependencies (flask, youtube-transcript-api)
templates/
  index.html            # Single URL mode
  bulk.html             # Bulk URL mode
  paste.html            # Paste transcript mode
keyword_groups/         # JSON keyword group files
```

## Notes

- Transcripts rely on YouTube's auto-generated or manually uploaded subtitles. Videos without subtitles will return an error.
- The app uses the `youtube-transcript-api` library (no API key needed) and YouTube's oembed endpoint for video metadata.
- Bulk mode makes 2 requests per video (oembed + transcript), so 20 videos = 40 requests to YouTube.
