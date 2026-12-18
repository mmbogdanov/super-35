import re
from urllib.parse import parse_qsl, urlencode, urlsplit


def get_embed_url(url, *, showreel=False):
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
        if parts.username is not None or parts.port == 0 or any(c.isspace() for c in parts.netloc):
            return ""
        host = re.sub(r"^www\.", "", parts.hostname or "")
    except ValueError:
        return ""
    if parts.scheme not in ("https", "http") or not host or "\\" in parts.netloc:
        return ""
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    path = parts.path.strip("/")
    options = {"autoplay": "1", "muted": "1", "loop": "1"} if showreel else {}
    if host in ("youtube.com", "m.youtube.com", "youtu.be", "youtube-nocookie.com"):
        if host == "youtu.be":
            video_id = path
        elif path == "watch":
            video_id = query.pop("v", "")
        elif path.startswith(("embed/", "shorts/", "live/")):
            video_id = path.split("/", 1)[1]
        else:
            return ""
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", video_id):
            return ""
        if showreel:
            options = {"autoplay": "1", "mute": "1", "loop": "1", "playlist": video_id}
        domain = host if host == "youtube-nocookie.com" else "www.youtube.com"
        parts = parts._replace(scheme="https", netloc=domain, path=f"/embed/{video_id}")
    elif host in ("vimeo.com", "player.vimeo.com"):
        match = re.fullmatch(r"(?:video/)?(\d+)(?:/([a-zA-Z0-9]+))?", path)
        if match:
            parts = parts._replace(scheme="https", netloc="player.vimeo.com",
                                   path=f"/video/{match[1]}")
            if match[2]:
                query["h"] = match[2]
    elif not showreel:
        return parts.geturl()
    return parts._replace(query=urlencode({**query, **options})).geturl()
