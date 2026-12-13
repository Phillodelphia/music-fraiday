import re
from urllib.parse import urlparse, parse_qs

def parse_link(link):
    url = urlparse(link.strip())
    if url.scheme not in ("http", "https"):
        return None

    host = re.sub(r"^(www|m|music)\.", "", url.hostname or "")
    parts = [p for p in url.path.split("/") if p]

    video_id = None

    # Youtube parser
    if host == "youtube.com" and parts:
        if parts[0] == "watch":
            video_id = parse_qs(url.query).get("v", [None])[0]
        if parts[0] == "shorts" and len(parts) > 1:
            video_id = parts[1]

    if host == "youtu.be" and parts:
        video_id = parts[0]

    if video_id and re.fullmatch(r"[\w-]{11}", video_id):
        return ("youtube", video_id)

    # Spotify parser
    if host == "open.spotify.com":
        if parts and parts[0].startswith("intl-"):
            parts.pop(0)
        if len(parts) > 1 and parts[0] == "track":
            if re.fullmatch(r"[A-Za-z0-9]{22}", parts[1]):
                return ("spotify", parts[1])

    if url.hostname and len(link) <= 500:
        return ("other", link.strip())

    return None
