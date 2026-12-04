"""Add price, photo, description, category and stock to Chad's Costway SKU file.

    python -I pull_costway.py            # fetch what is missing, then write the CSV
    python -I pull_costway.py --csv-only  # just rebuild the CSV from what is cached

Opens each distinct product page in data/costway-catalog.csv, one a second (costway.com's
robots.txt asks for a 1 second crawl delay), and reads the product data the page publishes
for search engines. A link that now redirects to a category page or returns 404 is recorded
as "not on site". Results go to costway-cache.jsonl as they arrive, so it can be stopped and
restarted without losing work. Output: data/costway-catalog-detailed.csv, one row per input row.
Costway's pages carry no UPC, and price and stock are for the page, not for each color.
"""
import csv, gzip, html, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "costway-catalog.csv")
DEST = os.path.join(HERE, "data", "costway-catalog-detailed.csv")
CACHE = os.path.join(HERE, "costway-cache.jsonl")
EXTRA = ["costway_page_sku", "price_usd", "in_stock", "category", "rating", "review_count",
         "photo_url", "description_text", "final_url", "fetch_status"]
LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def full_size(u):
    # .../catalog/product/cache/0/small_image/360x/<hash>/a/d/x.jpeg -> .../catalog/product/a/d/x.jpeg
    return re.sub(r"/catalog/product/cache/[^/]+/[^/]+/[^/]+/[0-9a-f]{32}/", "/catalog/product/", u or "")


def parse(url, final, body):
    out = {"u": url, "s": "ok", "final": final}
    for block in LD.findall(body):
        try:
            d = json.loads(block, strict=False)
        except Exception:
            continue
        if d.get("@type") == "Product":
            offer = d.get("offers") or {}
            offer = offer[0] if isinstance(offer, list) and offer else offer
            img = d.get("image")
            img = img.get("url") if isinstance(img, dict) else (img[0] if isinstance(img, list) and img else img)
            rating = d.get("aggregateRating") or {}
            out.update(name=d.get("name"), sku=d.get("sku"), price=offer.get("price"),
                       stock=(offer.get("availability") or "").rsplit("/", 1)[-1],
                       img=full_size(img), desc=text(d.get("description"))[:1500],
                       rating=rating.get("ratingValue"), reviews=rating.get("reviewCount"))
        elif d.get("@type") == "BreadcrumbList":
            names = [i.get("name") for i in d.get("itemListElement") or []]
            out["cat"] = " > ".join(n for n in names if n and n != "Home")
    if "name" not in out:
        out["s"] = "no product data"
    return out


def fetch(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=40) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                final = r.geturl().split("?")[0]
            if final.rstrip("/") != url.rstrip("/"):
                return {"u": url, "s": "not on site", "final": final}   # sent to a category page
            return parse(url, final, raw.decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return {"u": url, "s": "not on site"}
            if e.code in (403, 429) or e.code >= 500:
                print(f"HTTP {e.code}: pausing {120 * (attempt + 1)}s", flush=True)
                time.sleep(120 * (attempt + 1))
                continue
            return {"u": url, "s": f"failed: HTTP {e.code}"}
        except Exception as e:
            print(f"{type(e).__name__} on {url}", flush=True)
            time.sleep(10)
    return {"u": url, "s": "failed: retry"}


def load_cache():
    done = {}
    if os.path.exists(CACHE):
        for line in open(CACHE, encoding="utf-8"):
            try:
                r = json.loads(line)
                if not r["s"].startswith("failed"):
                    done[r["u"]] = r
            except Exception:
                pass
    return done


def write_csv(rows, done):
    with open(DEST, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) + EXTRA)
        w.writeheader()
        for r in rows:
            out = dict(r, **{k: "" for k in EXTRA})
            d = done.get(r["costway_page"])
            if not d:
                out["fetch_status"] = "not fetched"
            elif d["s"] != "ok":
                out.update(fetch_status=d["s"], final_url=d.get("final", ""))
            else:
                out.update(costway_page_sku=d.get("sku") or "", price_usd=d.get("price") or "",
                           in_stock={"InStock": "true", "OutOfStock": "false"}.get(d.get("stock"), d.get("stock") or ""),
                           category=d.get("cat") or "", rating=d.get("rating") or "", review_count=d.get("reviews") or "",
                           photo_url=d.get("img") or "", description_text=(d.get("desc") or "")[:300],
                           final_url=d.get("final") or "", fetch_status="ok")
            w.writerow(out)
    print(f"wrote {len(rows):,} rows, {os.path.getsize(DEST) / 1e6:.1f} MB -> {DEST}", flush=True)


def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    done = load_cache()
    todo = list(dict.fromkeys(r["costway_page"] for r in rows if r["costway_page"] not in done))
    print(f"{len(rows):,} rows, {len(done):,} pages cached, {len(todo):,} to fetch", flush=True)
    if "--csv-only" not in sys.argv and todo:
        start = time.time()
        with open(CACHE, "a", encoding="utf-8", newline="\n") as cache:
            for n, url in enumerate(todo, 1):
                t = time.time()
                res = fetch(url)
                cache.write(json.dumps(res, ensure_ascii=False) + "\n")
                cache.flush()
                if not res["s"].startswith("failed"):
                    done[url] = res
                if n % 250 == 0:
                    rate = n / (time.time() - start)
                    print(f"{n:,}/{len(todo):,}  {rate:.2f}/s  about {(len(todo) - n) / rate / 60:.0f} min left", flush=True)
                time.sleep(max(0, 1 - (time.time() - t)))   # the 1 second crawl delay, counted from the request start
    write_csv(rows, done)


if __name__ == "__main__":
    main()
