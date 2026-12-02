"""Build index.html: one self-contained page with Garvee's public catalog inside.

    python -I build.py                 # download the catalog (about a minute) and build
    python -I build.py --cache DIR     # reuse sitemap files already in DIR (p_*.xml)

Source: Garvee's public product sitemaps. Each entry gives the product URL (which ends
in the sticker code, e.g. ...-phk-35hubvu7), a title and one photo. No price.
The page is static: it never calls a server of ours, only Garvee for the product photo.
"""
import argparse, base64, datetime, glob, gzip, html, os, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0"
# Sticker code inside a product URL. Garvee writes it several ways: -phk-35hubvu7, -phk_35hubvu7,
# with a trailing -1 / -a, or followed by words (-pho-0y2sis4z-out-sold). The code part must contain
# a digit, so ordinary words like "-pro-wireless" are not mistaken for a code. The last match wins.
CODE_IN_URL = re.compile(r"(?:^|[-_])(p[a-z]{2})[-_]((?=[a-z]*\d)[0-9a-z]{6,9})(?=$|[-_])")


def code_from(handle):
    m = CODE_IN_URL.findall(handle)
    return (m[-1][0] + "_" + m[-1][1]).upper() if m else None


def fetch(url, dest):
    subprocess.run(["curl", "-s", "-L", "-A", UA, url, "-o", dest], check=True)


def download(cache):
    os.makedirs(cache, exist_ok=True)
    index = os.path.join(cache, "sitemap.xml")
    fetch("https://www.garvee.com/sitemap.xml", index)
    urls = re.findall(r"<loc>([^<]*sitemap_products[^<]*)</loc>", open(index, encoding="utf-8").read())
    if not urls:
        sys.exit("No product sitemaps found. Garvee may have changed their site.")
    for i, u in enumerate(urls, 1):
        fetch(html.unescape(u), os.path.join(cache, f"p_{i}.xml"))
        time.sleep(1)  # be polite: one request a second
    return len(urls)


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def parse(cache):
    rows, products, no_code, missing = [], 0, 0, []
    for f in sorted(glob.glob(os.path.join(cache, "p_*.xml"))):
        x = open(f, encoding="utf-8", errors="ignore").read()
        for u in re.findall(r"<url>(.*?)</url>", x, re.S):
            loc = re.search(r"<loc>(.*?)</loc>", u)
            if not loc or "/products/" not in loc.group(1):
                continue
            products += 1
            handle = loc.group(1).split("/products/")[1].strip()
            code = code_from(handle) if re.fullmatch(r"[a-z0-9\-_]+", handle) else None
            if not code:
                no_code += 1
                missing.append(handle)
                continue
            title = re.search(r"<image:title>(.*?)</image:title>", u, re.S)
            img = re.search(r"<image:loc>(.*?)</image:loc>", u, re.S)
            rows.append((code,
                         clean(title.group(1)) if title else "",
                         clean(img.group(1)).split("?")[0] if img else "",
                         handle))
    # Products whose URL has no readable code: pull_skus.py looks these up one by one.
    with open(os.path.join(HERE, "no-code-products.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(missing))
    extra = os.path.join(HERE, "sku-extra.tsv")
    if os.path.exists(extra):
        have = {r[0] for r in rows}
        for line in open(extra, encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 4 and parts[0] not in have:
                rows.append(tuple(parts))
    return rows, products, no_code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", help="folder with p_*.xml already downloaded; skips the download")
    ap.add_argument("--out", default=os.path.join(HERE, "index.html"))
    a = ap.parse_args()

    cache = a.cache or os.path.join(tempfile.gettempdir(), "garvee-lookup-cache")
    if not a.cache:
        print("downloading", download(cache), "sitemaps to", cache)
    rows, products, no_code = parse(cache)
    if len(rows) < 1000:
        sys.exit(f"Only {len(rows)} codes parsed; not building. Check the sitemap files in {cache}.")

    # Most photos share one long prefix; store it once.
    imgs = [r[2] for r in rows if r[2]]
    prefix = os.path.commonprefix(imgs) if imgs else ""
    prefix = prefix[: prefix.rfind("/") + 1]
    lines = "\n".join("\t".join((c, t, i[len(prefix):] if prefix and i.startswith(prefix) else i, h)) for c, t, i, h in rows)
    data = base64.b64encode(gzip.compress(lines.encode("utf-8"), 9)).decode("ascii")

    codes = len({r[0] for r in rows})
    page = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    page = (page.replace("__DATA__", data).replace("__IMG_PREFIX__", prefix)
                .replace("__COUNT__", f"{codes:,}").replace("__DATE__", datetime.date.today().strftime("%b %d, %Y").replace(" 0", " ")))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"products {products:,} | no code in URL {no_code:,} | codes {codes:,} | page {os.path.getsize(a.out)/1e6:.1f} MB -> {a.out}")


if __name__ == "__main__":
    main()
