# Garvee Lookup

One page that turns the SKU NO. printed on a Garvee box (for example `PHK_35HUBVU7`) into the product: photo, title, and a button that searches Amazon for it. Built for warehouse processors on their phones.

Live page: https://ronakchakraborty.github.io/garvee-lookup/

## How it works

There is no backend. `index.html` holds Garvee's public catalog (gzip + base64, about 4 MB) and does every lookup in the browser. After it loads it makes no calls, apart from loading the product photo from Garvee's CDN.

| File | What it does |
|---|---|
| `index.html` | The whole tool. Built, not hand-edited. |
| `template.html` | Page layout and logic, without the data. Edit this. |
| `build.py` | Downloads Garvee's public product sitemaps, reads the SKU out of each product URL, and writes `index.html`. About a minute. |
| `pull_skus.py` | For products whose URL has no readable SKU, asks Garvee for the product's data and writes `sku-extra.tsv`, which `build.py` merges in. |
| `pull_details.py` | Adds price, UPC, vendor and variants to a catalog CSV, one request per product. |
| `vendor/zxing-browser.min.js` | Barcode reader for browsers with no built-in one (every iPhone browser). |

To refresh the page: `python -I build.py`, then commit and push `index.html`.

## The catalog data

| File | Rows | Columns |
|---|---|---|
| `data/garvee-catalog.csv` | 43,300 | `sku_no`, `garvee_title`, `photo_url`, `garvee_page` |
| `data/garvee-catalog-sample-500.csv` | 500 | Same columns. A random sample of the full file (fixed seed). |
| `data/garvee-catalog-sample-500-detailed.csv` | 500 | The sample plus price, list price, UPC, vendor, product type, variants, image list and description. |

Where it comes from:

- **Sitemaps** (`sitemap_products_*.xml`): 45,291 products. Each entry has the product URL, a title and one photo. The SKU is read from the end of the URL, which Garvee writes several ways (`-phk-35hubvu7`, `-phk_35hubvu7`, or followed by extra words).
- **Per-product data** (`/products/<handle>.js`): price, list price, UPC, vendor, variants, all images, description. This is one request per product, so the full catalog takes about 12 hours at one request a second. Only the 500-row sample has it so far.

Known gaps:

- **No Amazon ASIN.** Nothing in Garvee's data links a product to an Amazon listing. Garvee's UPC is the most promising bridge and has not been tested against Amazon yet.
- **About 2,000 of the 45,291 products have no SKU** readable from the URL or the product data, so they are not in the catalog.
- **35 SKUs appear on two product pages.** Both rows are kept.
- **15 rows have no title or photo.**
- **Delisted products are missing.** Of 298 distinct SKUs scanned on real loads in one week, 227 (76%) were in the catalog. The rest return nothing on Garvee's site.
- **A SKU can carry a variant suffix** on the box (`PHO_161HMVC6_A`, sometimes printed with a space before `_A`). The catalog keys on the base SKU (`PHO_161HMVC6`).
- **Garvee's price is their own site's price**, not Amazon's.

Garvee's photos and titles are theirs.
