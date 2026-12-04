# Garvee & Costway Lookup

One page that turns the code printed on a supplier's box into the product: photo, title, and a button that searches Amazon for it. Garvee boxes carry a SKU NO. (for example `PHK_35HUBVU7`); Costway boxes carry a model number (for example `CB10371DK`). Built for warehouse processors on their phones.

Live page: https://ronakchakraborty.github.io/garvee-lookup/

## How it works

There is no backend. `index.html` holds both catalogs (gzip + base64, about 5 MB) and does every lookup in the browser. After it loads it makes no calls, apart from loading the product photo from the supplier's site.

| File | What it does |
|---|---|
| `index.html` | The whole tool. Built, not hand-edited. |
| `template.html` | Page layout and logic, without the data. Edit this. |
| `build.py` | Downloads Garvee's public product sitemaps, reads the SKU out of each product URL, adds the Costway file, and writes `index.html`. About a minute. |
| `pull_skus.py` | For products whose URL has no readable SKU, asks Garvee for the product's data and writes `sku-extra.tsv`, which `build.py` merges in. |
| `pull_details.py` | Adds price, UPC, vendor and variants to a catalog CSV, one request per product. |
| `pull_details_full.py` | The same for the whole Garvee catalog, a few requests at a time, resumable. |
| `pull_costway.py` | Adds price, stock, category, rating, photo and description to the Costway list from each costway.com page, one a second (Costway's crawl delay). Resumable. |
| `vendor/zxing-browser.min.js` | Barcode reader for browsers with no built-in one (every iPhone browser). |

To refresh the page: `python -I build.py`, then commit and push `index.html`.

## The catalog data

| File | Rows | Columns |
|---|---|---|
| `data/garvee-catalog.csv` | 43,300 | `sku_no`, `garvee_title`, `photo_url`, `garvee_page` |
| `data/garvee-catalog-sample-500.csv` | 500 | Same columns. A random sample of the full file (fixed seed). |
| `data/garvee-catalog-sample-500-detailed.csv` | 500 | The sample plus price, list price, UPC, vendor, product type, variants, image list and description. |
| `data/garvee-catalog-detailed.csv` | 43,300 | Every row plus the same detail fields, with up to 5 photos and 300 characters of description per product. 41,291 live (all priced, 34,452 with a UPC, 25,445 in stock); 2,009 no longer on Garvee's site. |
| `data/costway-catalog.csv` | 24,170 | `sku_no` (model number), `costway_title`, `costway_page`, `costway_item_no`. Costway's model number list (Nov 16, 2026), tracking parameters removed from the links. |
| `data/costway-catalog-detailed.csv` | 24,170 | The list plus `costway_page_sku`, price, in stock, category, rating, review count, photo, 300 characters of description, final URL and fetch status. 8,961 live on costway.com; 14,979 no longer listed; 230 pages had no product data. |

Where it comes from:

- **Sitemaps** (`sitemap_products_*.xml`): 45,291 products. Each entry has the product URL, a title and one photo. The SKU is read from the end of the URL, which Garvee writes several ways (`-phk-35hubvu7`, `-phk_35hubvu7`, or followed by extra words).
- **Per-product data** (`/products/<handle>.js`): price, list price, UPC, vendor, variants, all images, description. Pulled for the whole catalog on Dec 2, 2026 with `pull_details_full.py` (about 2.5 hours).
- **Costway** product pages: the structured product data each page publishes for search engines (name, price, stock, rating, photo, description, category). Pulled Dec 3, 2026 with `pull_costway.py` (about 8 hours at one page a second). A link that redirects to a category page or returns 404 is marked "not on site".

Known gaps:

- **No Amazon ASIN.** Nothing in Garvee's data links a product to an Amazon listing. Garvee's UPC is the most promising bridge and has not been tested against Amazon yet.
- **About 2,000 of the 45,291 products have no SKU** readable from the URL or the product data, so they are not in the catalog.
- **35 SKUs appear on two product pages.** Both rows are kept.
- **15 rows have no title or photo.**
- **Delisted products are missing.** Of 298 distinct SKUs scanned on real loads in one week, 227 (76%) were in the catalog. The rest return nothing on Garvee's site.
- **A SKU can carry a variant suffix** on the box (`PHO_161HMVC6_A`, sometimes printed with a space before `_A`). The catalog keys on the base SKU (`PHO_161HMVC6`).
- **Garvee's price is their own site's price**, not Amazon's. The same goes for Costway.
- **Costway has no UPC** on its pages, and price and stock are per page, so colors of one product share them.
- **Most Costway models are discontinued.** The page still finds them by model number and shows the title from Costway's list, without a photo.
- **Costway pack and set codes** (`5*HW48504`, `OP2497+EP20941`) can also be found by each part, unless that part is a model number of its own.

Garvee's and Costway's photos and titles are theirs.
