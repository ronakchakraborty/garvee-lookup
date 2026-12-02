"""Pull price, UPC, vendor and variants for every product in data/garvee-catalog.csv.

    python -I pull_details_full.py            # fetch what is missing, then write the CSV
    python -I pull_details_full.py --csv-only  # just rebuild the CSV from what is cached

Fetches /products/<handle>.js for each distinct product page, a few at a time. Results go to
details-cache.jsonl as they arrive, so it can be stopped and restarted without losing work.
If Garvee starts refusing requests (429 / 403 / 5xx) every worker pauses and the pace halves.
Output: data/garvee-catalog-detailed.csv, one row per catalog row.
"""
import csv, html, json, os, re, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "garvee-catalog.csv")
DEST = os.path.join(HERE, "data", "garvee-catalog-detailed.csv")
CACHE = os.path.join(HERE, "details-cache.jsonl")
WORKERS = 4
EXTRA = ["garvee_product_id", "vendor", "product_type", "variant_title", "price_usd", "list_price_usd",
         "upc", "available", "variant_count", "all_variant_skus", "image_count", "image_urls", "description_text", "fetch_status"]

lock = threading.Lock()
pause_until = 0.0
delay = 0.25          # seconds each worker rests between requests; doubles when Garvee pushes back


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def fetch(handle):
    """Returns a small dict for the cache: {"h": handle, "s": status, ...product fields}."""
    global pause_until, delay
    for attempt in range(5):
        wait = pause_until - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(f"https://www.garvee.com/products/{handle}.js", headers={"User-Agent": "Mozilla/5.0"})
            d = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore"))
            time.sleep(delay)
            return {"h": handle, "s": "ok", "id": d.get("id"), "vendor": d.get("vendor"), "type": d.get("type"),
                    "desc": text(d.get("description"))[:1500],
                    "images": [("https:" + u if u.startswith("//") else u).split("?")[0] for u in d.get("images") or []][:8],
                    "n_images": len(d.get("images") or []),
                    "variants": [{"sku": v.get("sku"), "title": v.get("title"), "price": v.get("price"),
                                  "list": v.get("compare_at_price"), "upc": v.get("barcode"), "avail": v.get("available")}
                                 for v in d.get("variants") or []]}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                time.sleep(delay)
                return {"h": handle, "s": "not on site"}
            if e.code in (403, 429) or e.code >= 500:
                with lock:
                    pause_until = time.time() + 60 * (attempt + 1)
                    delay = min(delay * 2, 4)
                    print(f"HTTP {e.code}: pausing {60 * (attempt + 1)}s, delay now {delay}s", flush=True)
                continue
            return {"h": handle, "s": f"failed: HTTP {e.code}"}
        except Exception as e:
            time.sleep(5)
            last = type(e).__name__
    return {"h": handle, "s": "failed: " + locals().get("last", "refused")}


def load_cache():
    done = {}
    if os.path.exists(CACHE):
        for line in open(CACHE, encoding="utf-8"):
            try:
                r = json.loads(line)
                if r["s"] == "ok" or r["s"] == "not on site":
                    done[r["h"]] = r
            except Exception:
                pass
    return done


def money(cents):
    return "" if cents in (None, "") else f"{int(cents) / 100:.2f}"


def write_csv(rows, done):
    with open(DEST, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) + EXTRA)
        w.writeheader()
        for r in rows:
            out = dict(r, **{k: "" for k in EXTRA})
            d = done.get(r["garvee_page"].rsplit("/products/", 1)[-1])
            if not d:
                out["fetch_status"] = "not fetched"
            elif d["s"] != "ok":
                out["fetch_status"] = d["s"]
            else:
                vs = d["variants"]
                v = next((x for x in vs if (x.get("sku") or "").upper().startswith(r["sku_no"])), vs[0] if vs else {})
                out.update(garvee_product_id=d.get("id") or "", vendor=d.get("vendor") or "", product_type=d.get("type") or "",
                           variant_title=v.get("title") or "", price_usd=money(v.get("price")), list_price_usd=money(v.get("list")),
                           upc=v.get("upc") or "", available=v.get("avail", ""), variant_count=len(vs),
                           all_variant_skus=" | ".join(x.get("sku") or "" for x in vs), image_count=d.get("n_images", ""),
                           # The full file keeps 5 photos and 300 characters of description so it stays under GitHub's size limit.
                           image_urls=" | ".join(d["images"][:5]), description_text=d["desc"][:300], fetch_status="ok")
            w.writerow(out)
    print(f"wrote {len(rows):,} rows, {os.path.getsize(DEST) / 1e6:.1f} MB -> {DEST}", flush=True)


def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    done = load_cache()
    handles = []
    for r in rows:
        h = r["garvee_page"].rsplit("/products/", 1)[-1]
        if h not in done and re.fullmatch(r"[A-Za-z0-9\-_.%]+", h) and h not in handles[-1:]:
            handles.append(h)
    handles = list(dict.fromkeys(handles))
    if "--reverse" in sys.argv:          # a second machine works from the end, so the two meet in the middle
        handles.reverse()
    print(f"{len(rows):,} rows, {len(done):,} products cached, {len(handles):,} to fetch", flush=True)
    if "--csv-only" not in sys.argv and handles:
        start, n = time.time(), 0
        with open(CACHE, "a", encoding="utf-8", newline="\n") as cache, ThreadPoolExecutor(WORKERS) as pool:
            for res in pool.map(fetch, handles):
                n += 1
                with lock:
                    cache.write(json.dumps(res, ensure_ascii=False) + "\n")
                    if res["s"] in ("ok", "not on site"):
                        done[res["h"]] = res
                if n % 500 == 0:
                    cache.flush()
                    rate = n / (time.time() - start)
                    print(f"{n:,}/{len(handles):,}  {rate:.1f}/s  about {(len(handles) - n) / rate / 60:.0f} min left", flush=True)
    write_csv(rows, done)


if __name__ == "__main__":
    main()
