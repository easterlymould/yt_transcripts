import json
import os
import re
import time
import requests as http_requests
from flask import Flask, jsonify, render_template, request
from youtube_transcript_api import YouTubeTranscriptApi

app = Flask(__name__)

# Rate limiting: track YouTube API requests globally
_rate_limit = {
    "timestamps": [],       # list of request timestamps
    "max_per_minute": 10,   # max YouTube fetches per minute
    "max_per_hour": 40,     # max YouTube fetches per hour
}


def _check_rate_limit():
    """Return True if request is allowed, False if rate limited."""
    now = time.time()
    # Clean old entries
    _rate_limit["timestamps"] = [t for t in _rate_limit["timestamps"] if now - t < 3600]
    recent_minute = [t for t in _rate_limit["timestamps"] if now - t < 60]
    if len(recent_minute) >= _rate_limit["max_per_minute"]:
        return False
    if len(_rate_limit["timestamps"]) >= _rate_limit["max_per_hour"]:
        return False
    return True


def _record_request():
    _rate_limit["timestamps"].append(time.time())

KEYWORD_DIR = os.path.join(os.path.dirname(__file__), "keyword_groups")


def load_keyword_groups():
    groups = {}
    for filename in sorted(os.listdir(KEYWORD_DIR)):
        if not filename.endswith(".json"):
            continue
        filepath = os.path.join(KEYWORD_DIR, filename)
        with open(filepath) as f:
            data = json.load(f)
        key = os.path.splitext(filename)[0]
        keywords = [kw for kw in data.get("keywords", []) if kw != "keyword_display"]
        groups[key] = {"name": data.get("name", key), "keywords": keywords}
    return groups


def extract_video_id(url):
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r'(?:youtube\.com/watch\?v=)([a-zA-Z0-9_-]{11})',
        r'(?:youtu\.be/)([a-zA-Z0-9_-]{11})',
        r'(?:youtube\.com/embed/)([a-zA-Z0-9_-]{11})',
        r'(?:youtube\.com/shorts/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def fetch_video_data(url):
    """Fetch metadata and transcript for a single YouTube URL. Returns a dict."""
    result = {"url": url, "title": None, "author": None, "transcript": None, "entries": None, "error": None}
    video_id = extract_video_id(url)

    if not video_id:
        result["error"] = "Invalid YouTube URL."
        return result

    if not _check_rate_limit():
        result["error"] = "Rate limit reached. Please wait before making more requests."
        return result

    _record_request()

    try:
        oembed = http_requests.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            timeout=5,
        )
        if oembed.ok:
            data = oembed.json()
            result["title"] = data.get("title")
            result["author"] = data.get("author_name")
    except Exception:
        pass

    try:
        ytt = YouTubeTranscriptApi()
        transcript = ytt.fetch(video_id)
        entries = []
        for entry in transcript:
            total_seconds = int(entry.start)
            minutes, seconds = divmod(total_seconds, 60)
            hours, minutes = divmod(minutes, 60)
            if hours:
                timestamp = f"{hours}:{minutes:02d}:{seconds:02d}"
            else:
                timestamp = f"{minutes}:{seconds:02d}"
            entries.append({"timestamp": timestamp, "text": entry.text})
        result["entries"] = entries
        result["transcript"] = " ".join(entry.text for entry in transcript)
    except Exception as e:
        result["error"] = f"Could not retrieve transcript: {e}"

    return result


@app.route("/", methods=["GET", "POST"])
def index():
    transcript_text = None
    transcript_entries = None
    error = None
    title = None
    author = None
    url = ""

    if request.method == "POST":
        url = request.form.get("url", "").strip()
        data = fetch_video_data(url)
        title = data["title"]
        author = data["author"]
        transcript_text = data["transcript"]
        transcript_entries = data["entries"]
        error = data["error"]

    keyword_groups = load_keyword_groups()
    return render_template("index.html", transcript=transcript_text, entries=transcript_entries, error=error, url=url, title=title, author=author, keyword_groups=keyword_groups)


MAX_BULK_URLS = 20


@app.route("/bulk")
def bulk():
    keyword_groups = load_keyword_groups()
    return render_template("bulk.html", keyword_groups=keyword_groups, max_urls=MAX_BULK_URLS)


@app.route("/paste", methods=["GET", "POST"])
def paste():
    transcript_text = None
    raw_text = ""

    if request.method == "POST":
        raw_text = request.form.get("raw_transcript", "")
        # Strip YouTube copy-paste timestamps like "0:02", "1:23:45"
        lines = raw_text.splitlines()
        cleaned = []
        for line in lines:
            stripped = line.strip()
            if re.match(r'^\d{1,2}(:\d{2}){1,2}$', stripped):
                continue  # skip pure timestamp lines
            if stripped:
                cleaned.append(stripped)
        transcript_text = " ".join(cleaned)

    keyword_groups = load_keyword_groups()
    return render_template("paste.html", transcript=transcript_text, raw_text=raw_text, keyword_groups=keyword_groups)


@app.route("/api/fetch", methods=["POST"])
def api_fetch():
    data = request.get_json()
    url = data.get("url", "").strip() if data else ""
    if not url:
        return jsonify({"error": "No URL provided."}), 400
    result = fetch_video_data(url)
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True, port=5004)
