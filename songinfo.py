import json
import ssl
from urllib.parse import urlencode
from urllib.request import urlopen

import truststore

SSL_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

SOURCES = {
    "youtube": ("https://www.youtube.com/oembed", "https://www.youtube.com/watch?v="),
    "spotify": ("https://open.spotify.com/oembed", "https://open.spotify.com/track/"),
}

def fetch_info(source, track_id):
    """Returns title, artist and thumbnail. Any of them can be None."""
    info = {"title": None, "artist": None, "thumbnail": None}
    if source not in SOURCES:
        return info  # never fetch addresses that people paste
    endpoint, prefix = SOURCES[source]
    query = urlencode({"url": prefix + track_id, "format": "json"})
    try:
        with urlopen(f"{endpoint}?{query}", timeout=5, context=SSL_CONTEXT) as response:
            data = json.load(response)
    except (OSError, ValueError):
        return info  # the song is still saved
    info["title"] = data.get("title")
    info["artist"] = data.get("author_name")  # YouTube: channel name
    info["thumbnail"] = data.get("thumbnail_url")
    return info