"""Artwork metadata for the app (titles, years, image file names) from Wikidata, cached on disk.

The 1,200 CSV has no images, years or Turkish titles, so they are fetched once from Wikidata
(wbgetentities, 50 artworks per request, ~23 requests) and stored in data/artwork_meta.json.
Images are then loaded by the browser straight from Wikimedia Commons by URL.

Run it once by hand (the backend also starts it in the background when the cache is missing):
    python meta.py
"""
import hashlib
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


def _ssl_context():
    """Use certifi's CA bundle when available (fixes CERTIFICATE_VERIFY_FAILED
    on macOS / Homebrew / python.org Pythons that lack system certificates)."""
    import os
    if os.environ.get("SSL_CERT_FILE"):
        return ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


SSL_CTX = _ssl_context()

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data" / "artwork_meta.json"
API = "https://www.wikidata.org/w/api.php"
UA = os.environ.get("BAGLAM_UA", "BaglamArtDemo/1.1 (https://github.com/oykuyalcnkaya-ui/baglam_app; university course project) python-urllib")


def commons_url(filename, width=960):
    """Direct thumbnail URL on upload.wikimedia.org (standard width, sends CORS headers, so the 3D view
    can use it as a texture). Formats without a plain thumb (svg, tif, pdf) go through Special:FilePath."""
    name = filename.replace(" ", "_")
    ext = name.rsplit(".", 1)[-1].lower()
    if ext not in ("jpg", "jpeg", "png", "gif", "webp"):
        return filepath_url(filename, width)
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    q = urllib.parse.quote(name)
    return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{width}px-{q}"


def filepath_url(filename, width=960):
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.parse.quote(filename.replace(' ', '_'))}?width={width}"


def _get(params, tries=5):
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
                return json.load(r)
        except Exception as e:                      # 429 / network: back off and retry
            wait = 2 ** i * 3
            ra = getattr(e, "headers", None) and e.headers.get("Retry-After")
            if ra and str(ra).isdigit():
                wait = max(wait, int(ra))
            print(f"   wikidata: {e}; retry in {wait}s", file=sys.stderr)
            time.sleep(wait)
    return None


def _year(claims):
    for c in claims.get("P571", []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value", {})
        t = v.get("time")
        if t:
            y = int(t[1:5]) if t[0] in "+-" else int(t[:4])
            return str(-y if t[0] == "-" else y)
    return None


def parse_entity(e):
    labels = e.get("labels", {})
    claims = e.get("claims", {})
    img = None
    for c in claims.get("P18", []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v:
            img = v
            break
    return dict(title_tr=labels.get("tr", {}).get("value"), title_en=labels.get("en", {}).get("value"),
                year=_year(claims), image_file=img)


def load_cache():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def fetch(qids, cache=None, save_every=5, progress=None, batch=10, pause=2.0):
    """Fill the cache for every qid not in it yet. Returns the cache dict."""
    cache = load_cache() if cache is None else cache
    todo = [q for q in qids if q not in cache]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(todo), batch):
        ids = todo[i:i + batch]
        d = _get(dict(action="wbgetentities", ids="|".join(ids), props="labels|claims",
                      languages="tr|en", format="json"))
        if d is None:
            print("   wikidata: giving up for now; run `python meta.py` again later.", file=sys.stderr)
            break
        for q, e in d.get("entities", {}).items():
            cache[q] = parse_entity(e)
        if progress:
            progress(len(cache))
        if (i // batch) % save_every == 0 or i + batch >= len(todo):
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        time.sleep(pause)                            # be polite (Wikidata rate-limits shared cloud IPs)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


if __name__ == "__main__":
    import pandas as pd
    sys.path.insert(0, str(HERE))
    from app_paths import CARDS_CSV
    qids = pd.read_csv(CARDS_CSV, usecols=["artwork_qid"])["artwork_qid"].unique().tolist()
    c = fetch(qids, progress=lambda n: print(f"   {n}/{len(qids)}"))
    print(f"Cached {len(c)} artworks, {sum(1 for v in c.values() if v.get('image_file'))} with an image -> {CACHE}")
