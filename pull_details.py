"""Add the fields an importer would want to a catalog CSV: price, UPC, vendor, variants.

    python -I pull_details.py data/garvee-catalog-sample-500.csv data/garvee-catalog-sample-500-detailed.csv

For each row it asks Garvee for that product's public data (/products/<handle>.js), one
request a second, and writes one output row per input row. The sitemap catalog has only
SKU, title, photo and page link; everything else here comes from this slower per-product call.
"""
import csv, html, json, re, subprocess, sys, time

src, dest = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
EXTRA = ["garvee_product_id", "vendor", "product_type", "variant_title", "price_usd", "list_price_usd",
         "upc", "available", "variant_count", "all_variant_skus", "image_count", "image_urls", "description_text", "fetch_status"]


def money(cents):
    return "" if cents in (None, "") else f"{int(cents) / 100:.2f}"


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


with open(dest, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]) + EXTRA)
    w.writeheader()
    for n, r in enumerate(rows, 1):
        handle = r["garvee_page"].rsplit("/products/", 1)[-1]
        out = dict(r, **{k: "" for k in EXTRA})
        try:
            if not re.fullmatch(r"[A-Za-z0-9\-_.%]+", handle):
                raise ValueError("unexpected handle")
            raw = subprocess.run(["curl", "-s", "-L", "-A", "Mozilla/5.0", "--max-time", "30",
                                  f"https://www.garvee.com/products/{handle}.js"], capture_output=True).stdout
            d = json.loads(raw.decode("utf-8", "ignore"))
            variants = d.get("variants") or []
            # The variant whose SKU is this row's code; otherwise the first one.
            v = next((x for x in variants if (x.get("sku") or "").upper().startswith(r["sku_no"])), variants[0] if variants else {})
            imgs = [("https:" + u if u.startswith("//") else u).split("?")[0] for u in d.get("images") or []]
            out.update(garvee_product_id=d.get("id", ""), vendor=d.get("vendor", ""), product_type=d.get("type", ""),
                       variant_title=v.get("title", ""), price_usd=money(v.get("price")), list_price_usd=money(v.get("compare_at_price")),
                       upc=v.get("barcode") or "", available=v.get("available", ""), variant_count=len(variants),
                       all_variant_skus=" | ".join(x.get("sku") or "" for x in variants), image_count=len(imgs),
                       image_urls=" | ".join(imgs[:8]), description_text=text(d.get("description"))[:1500], fetch_status="ok")
        except Exception as e:
            out["fetch_status"] = "failed: " + type(e).__name__
        w.writerow(out)
        f.flush()
        if n % 100 == 0:
            print(f"{n}/{len(rows)}", flush=True)
        time.sleep(1)
print("done", len(rows))
