# Garvee Lookup

One page that turns the sticker code on a Garvee box (for example `PHK_35HUBVU7`) into the product: photo, title, and a button that searches Amazon for it. Built for warehouse processors on their phones.

- `index.html` is the whole tool. Garvee's public catalog is inside it, so it needs no server and makes no calls after it loads, apart from loading the product photo.
- `build.py` re-downloads Garvee's public product sitemaps and rebuilds `index.html` (about a minute).
- `pull_skus.py` looks up codes for products whose web address doesn't carry one, and writes `sku-extra.tsv`, which `build.py` merges in.
- `template.html` is the page layout and logic without the data.

To refresh: `python -I build.py`, then commit and push `index.html`.

The catalog has no prices. Garvee's photos and titles are theirs, not Amazon's.