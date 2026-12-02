"""Look up sticker codes for Garvee products whose web address doesn't carry one.

    python -I pull_skus.py

Reads no-code-products.txt (written by build.py), asks Garvee for each product's public
data (one request a second), and appends any sticker codes it finds to sku-extra.tsv,
which build.py merges into the page. Safe to stop and restart: it skips products already done.
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = re.compile(r"^(P[A-Z]{2})_([0-9A-Z]{6,9})")
todo = [h for h in open(os.path.join(HERE, "no-code-products.txt"), encoding="utf-8").read().split("\n") if h]
done_path = os.path.join(HERE, "pull-done.txt")
done = set(open(done_path, encoding="utf-8").read().split("\n")) if os.path.exists(done_path) else set()

found = fails = 0
with open(os.path.join(HERE, "sku-extra.tsv"), "a", encoding="utf-8", newline="\n") as out, \
     open(done_path, "a", encoding="utf-8", newline="\n") as log:
    for n, handle in enumerate(todo, 1):
        if handle in done or not re.fullmatch(r"[A-Za-z0-9\-_.%]+", handle):
            continue
        try:
            raw = subprocess.run(["curl", "-s", "-L", "-A", "Mozilla/5.0", "--max-time", "30",
                                  f"https://www.garvee.com/products/{handle}.js"], capture_output=True).stdout
            d = json.loads(raw.decode("utf-8", "ignore"))
            title = re.sub(r"\s+", " ", d.get("title") or "").strip()
            imgs = d.get("images") or []
            img = ("https:" + imgs[0] if imgs and imgs[0].startswith("//") else (imgs[0] if imgs else "")).split("?")[0]
            seen = set()
            for v in d.get("variants") or []:
                m = CODE.match((v.get("sku") or "").upper().strip())
                if m and m.group(0) not in seen:
                    seen.add(m.group(0))
                    out.write("\t".join((m.group(0), title, img, handle)) + "\n")
                    found += 1
            out.flush()
            log.write(handle + "\n"); log.flush()
        except Exception:
            fails += 1
        if n % 250 == 0:
            print(f"{n}/{len(todo)} checked, {found} codes found, {fails} failed", flush=True)
        time.sleep(1)
print(f"finished: {len(todo)} products, {found} codes found, {fails} failed")
