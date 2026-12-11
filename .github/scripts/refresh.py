"""Daily README refresh: today's joke and the latest Secretly Smart Shorts.

Each part is independent: if a source is down, that section keeps yesterday's content.
"""
import html
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from PIL import Image


README = Path("README.md")
CHANNEL = "UCLJmmLEEOyGXdGzyIgOEqgA"  # Secretly Smart
MIN_VIEWS = 1000  # below this, show only the date (a low count undersells)
SUBSCRIBE = (
    "[![Subscribe](https://img.shields.io/badge/Subscribe-f2b01e?style=for-the-badge&logo=youtube&logoColor=1b1e22)]"
    "(https://www.youtube.com/@TheSecretlySmart?sub_confirmation=1)"
)


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "profile-refresh"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def put(text: str, name: str, body: str) -> str:
    pattern = rf"(<!-- {name}:START -->\n).*?(\n<!-- {name}:END -->)"
    return re.sub(pattern, lambda m: m.group(1) + body + m.group(2), text, flags=re.S)


def joke() -> str:
    data = json.loads(get("https://v2.jokeapi.dev/joke/Programming?safe-mode&type=single"))
    lines = [html.escape(line, quote=False) for line in data["joke"].strip().splitlines()]
    return "\n".join(f"> {line}<br>" if i < len(lines) - 1 else f"> {line}" for i, line in enumerate(lines))


def vertical_thumb(video_id: str) -> Image.Image:
    """YouTube's own vertical thumbnail if it exists, else the centre strip of the standard one
    (Shorts sit in the middle at full height, with a blurred copy either side)."""
    img = Image.open(io.BytesIO(get(f"https://i.ytimg.com/vi/{video_id}/oardefault.jpg")))
    if img.width >= 200:
        return img.convert("RGB")
    img = Image.open(io.BytesIO(get(f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"))).convert("RGB")
    w = round(img.height * 9 / 16)
    left = (img.width - w) // 2
    return img.crop((left, 0, left + w, img.height))


def compact(n: int) -> str:
    return f"{n / 1000:.1f}K".replace(".0K", "K") if n >= 1000 else str(n)


def shorts() -> str:
    """The latest Short: thumbnail, title, and views + likes once it passes 1K views."""
    ns = {
        "a": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    feed = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"))
    entry = feed.find("a:entry", ns)
    vid = entry.find("yt:videoId", ns).text
    raw = entry.find("a:title", ns).text
    title = html.escape(raw)  # for the alt text
    link_text = html.escape(raw, quote=False).replace("[", "\\[").replace("]", "\\]")
    url = f"https://www.youtube.com/shorts/{vid}"
    day = datetime.fromisoformat(entry.find("a:published", ns).text).strftime("%-d %b")
    stats = entry.find("media:group/media:community/media:statistics", ns)
    rating = entry.find("media:group/media:community/media:starRating", ns)
    views = int(stats.get("views", 0)) if stats is not None else 0
    likes = int(rating.get("count", 0)) if rating is not None else 0
    line = f"{compact(views)} views · {compact(likes)} likes · {day}" if views >= MIN_VIEWS else day

    Path("assets").mkdir(exist_ok=True)
    vertical_thumb(vid).resize((340, 604)).save("assets/latest-short.jpg", quality=88)
    return f"""<div align="center">

<a href="{url}"><img src="assets/latest-short.jpg" width="170" alt="{title}" /></a>

**[{link_text}]({url})**<br>
<sub>{line}</sub>

{SUBSCRIBE}

</div>"""


text = README.read_text(encoding="utf-8")
for name, build in (("JOKE", joke), ("SHORTS", shorts)):
    try:
        text = put(text, name, build())
    except Exception as e:  # keep yesterday's content
        print(f"{name}: source unavailable, kept as is ({e})")
README.write_text(text, encoding="utf-8")
