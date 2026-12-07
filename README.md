# sklavenitis-cli

[![tests](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/tests.yml)
[![live](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/live.yml/badge.svg)](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/live.yml)
[![account-live](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/account-live.yml/badge.svg)](https://github.com/glogiotatidis/sklavenitis-cli/actions/workflows/account-live.yml)

[Sklavenitis.gr](https://www.sklavenitis.gr) in the terminal: product search, delivery slots, your
real cart, and order history — guest or logged in. Search, cart, and orders are plain HTTP:
the package talks to the site with `urllib` and parses its HTML with the standard library, with
no API key and **no runtime dependencies**. Only the browser sign-in form uses the optional
Playwright extra.

The site requires a delivery address and a delivery slot before the first item lands in the cart.
The CLI handles that: set an address once, then `cart add` defaults to the **nearest available
delivery slot** and walks the guest checkout wizard for you.

## Install

```bash
pipx install git+https://github.com/glogiotatidis/sklavenitis-cli
# or, from a checkout
python3 -m venv .venv && .venv/bin/pip install -e . && ln -s "$PWD/.venv/bin/sklavenitis" /usr/local/bin/sklavenitis
```

Python 3.9+. Nothing else.

## Guest cart in two commands

```bash
sklavenitis address set "Ερμού 1, Αθήνα"    # looks up the address and stores it (0600)
sklavenitis cart add 1709870 -q 2           # first add: address -> nearest slot -> cart
sklavenitis cart                            # items, totals, address, selected slot
```

No account is needed. The cart lives in the cookie jar under
`~/.config/sklavenitis-cli/` (override with `SKLAVENITIS_CONFIG_DIR`), so it survives between
invocations.

## Log in (optional)

```bash
sklavenitis auth login                     # real sign-in form via Playwright (default)
sklavenitis auth login --direct            # direct POST, best-effort
sklavenitis auth status                    # logged in or guest, address, cookie path
sklavenitis auth import --cookie '...'     # paste the Cookie header from a logged-in browser
sklavenitis auth logout                    # POSTs the site's logout and clears local cookies
```

Credentials are never stored. `--email`/`--password` or `SKLAVENITIS_EMAIL`/`SKLAVENITIS_PASSWORD`
avoid the prompt; the password flag is visible in the process list, so prefer the prompt or the
environment.

The sign-in form submits asynchronously and the site may challenge automated browsers, so
`auth login` uses Playwright to submit the real form by default, verifies the protected
order-history page, and stores the cookies. `--browser` is still accepted and is already the
default. It needs the optional browser extra and a display:

```bash
pip install playwright
python -m playwright install --with-deps chromium
sklavenitis auth login
# headless server: xvfb-run -a sklavenitis auth login
# no browser available: sklavenitis auth login --direct
```

`auth login --direct` posts the form over HTTP; `auth import` remains the manual fallback.
Imported cookies are validated against the protected order-history page before they replace the
current jar.

## Search

```bash
sklavenitis search "γάλα"                  # relevance, 10 results
sklavenitis search "γάλα" -n 30            # one full page
sklavenitis search "αλεύρι" -s cheapest    # price ascending
sklavenitis search "καφές" --json          # machine readable, for assistants
sklavenitis orders -n 10                   # order history (requires login)
sklavenitis orders -n 10 --json
sklavenitis order <number>                 # one order with its products
```

Sorts: `relevance`, `cheapest`, `expensive`, `name`, `unit`. The site serves 30 products per page;
`-n` above 30 fetches the following pages.

## Cart

```bash
sklavenitis cart                           # show the cart
sklavenitis cart add 1709870 -q 2          # add 2 (additive); defaults to the nearest slot
sklavenitis cart add <product-url>         # a product URL works too
sklavenitis cart set 1709870 -q 3          # absolute quantity
sklavenitis cart remove 1709870            # remove the line
sklavenitis cart clear                     # remove every line
sklavenitis cart --json                    # one JSON document
```

`cart add --slot N` picks another slot from `sklavenitis delivery` instead of the nearest.

## Delivery

```bash
sklavenitis delivery                       # current slot, address, available slots (nearest first)
sklavenitis delivery set 1                 # select the nearest
sklavenitis delivery set "2026-11-28 15:00:00"
sklavenitis delivery --json
```

A slot is required before the first add. `cart add` selects the nearest enabled slot automatically
if the cart has none; the choice is also saved in `config.json`.

## JSON shapes

`search` → `{query, sort, page, count, total, results: [...]}`. Per product:
`sku, product_id, name, price, unit, step, max_quantity, available, not_buyable, url`.

`cart` → `{authenticated, address, slot, summary, items}`:

```json
{
  "authenticated": false,
  "address": "Ερμού 1, 10563",
  "slot": {"info": "15:00 - 17:00", "day": "28/11/2026",
           "with_day": "28/11/2026, 15:00 - 17:00",
           "date": "2026-11-28T15:00:00+02:00",
           "end": "2026-11-28T17:00:00+02:00", "hub": "Πειραιά", "is_valid": true},
  "summary": {"items": 2, "total": "3,78 €", "can_checkout": null,
              "minimum_order_reached": null},
  "items": [{"sku": "1709870", "product_id": 273610, "name": "...", "quantity": 2.0,
             "unit_price": 1.89, "line_total": 3.78, "url": "https://..."}]
}
```

`cart add|set|remove|clear` → `{ok, action, sku, quantity, result, cart}`, where `result` is the
normalized mutation result (`cart add` also carries the site's item array) and `cart` is the
document above. `quantity` is the **final** line quantity (`0` for remove, `null` for clear);
`cart add` also reports `added_quantity`, the amount requested. Adding 2 to a line already at 1
yields `quantity: 3`.

`delivery` →
`{current, saved, address, nearest, slots: [{key, start, end, display, date, day, timespan}]}`.
`nearest` is `slots[0]`, in chronological order.

`orders` → `{count, orders: [{number, date, total, status, detail_url, items}], has_more}`. It
requires a logged-in session; the order-history list is paginated with `pg`. List rows carry an
empty `items` array and a `detail_url`.

`order <number|url>` → `{order: {number, date, total, status, items}, url}`. Each item is
`{name, sku, quantity, price, line_total, unit_price}`; `price` is the site’s display string and
`line_total`/`unit_price` are numbers. Missing fields are `null`, not guessed.

`auth login` (default, Playwright) → `{authenticated, browser, cookies}`; `auth login --direct` →
`{authenticated, email}`; `auth status` → `{authenticated, cookies, config, address}`.

Errors with `--json` are `{"error": "..."}` on stderr with exit code `2`. A search with no results
exits `1`.

## Notes that cost time to learn

- Search is server-rendered HTML at `/apotelesmata-anazitisis/?q=…&srt=…&pg=…`; there is no JSON
  search endpoint. 30 products per page; the total is the `remain` counter.
- The first add selects a delivery address and slot through the site's `DeliveryPickupFlow`
  stateful form: `MethodModel` → `AddressModel` (geocode, then confirm) → `TimeslotModel`. Only
  then does `/$component/CartAdd/` accept the item. `cart add` selects the nearest slot; `--slot N`
  picks another.
- Cart mutations are JSON array posts: `CartAdd` is **additive**; `CartUpdate` sets the absolute
  quantity; `CartRemove` takes just the SKU.
- Address selection posts Greek-locale coordinates (`37,9755972`, comma decimal), not
  `37.9755972`.
- Address lookup is `GET /api/Address/Search?term=…&languageId=4` then
  `GET /api/Address/Details?id=…&text=…&languageId=4`; `ZipCodeServed` must be true.
- Login posts the component form to `/$component/AccountLogin/`; logout is `POST /account/logout/`.
  The order history lives at `/account/my-orders/`.
- The sign-in form submits asynchronously and may be challenged, so `auth login` submits the real
  form with Playwright by default (`--direct` is the HTTP path; `--browser` is still accepted and is
  the default). The daily job uses that command, so the same login path is tested locally and in
  CI.
- Sklavenitis sits behind Akamai. From GitHub-hosted runners, `curl` with a Firefox UA still gets
  HTTP 403, while Python `urllib` with the same UA gets 200; a UA with a custom suffix such as
  `sklavenitis-cli/0.1.0` is also rejected. That is why `_http.UA` is a plain browser string with
  no version token, matching the Chrome UA used by the CI browser login. Do not add a suffix, and
  do not replace the transport with `curl` for CI.

## Tests and CI

```bash
pytest                                   # offline: parsers, cart wizard, orders, storage
SKLAVENITIS_LIVE=1 pytest -m live        # real search and address lookup, read-only
```

The offline suite uses synthetic HTML fragments and a scripted session; no network, no account.

GitHub-hosted runners are blocked by Sklavenitis' Akamai edge for authenticated/live traffic: the
same commit passes locally but gets HTTP 403 from `ubuntu-latest`. Set the repository variable
**`SKLAVENITIS_RUNNER`** to a self-hosted runner label (for example `self-hosted`) to run the two
live workflows from a non-datacenter network. Without it they default to `ubuntu-latest` and the
`live`/`account-live` jobs will fail at the 403 or browser login. The `tests` workflow is
unaffected.

Two scheduled workflows:

- **`live.yml`** (05:30 UTC): the read-only live tests against the real search and address
  endpoints.
- **`account-live.yml`** (05:45 UTC): the full account lifecycle in `scripts/daily-smoke.sh` —
  login, status, delivery, address, search, add, set quantity, remove, order history, one order
  detail, logout, and a post-logout status check. The job installs the optional `[browser]` extra
  and runs `sklavenitis auth login --browser` under Xvfb; the core CLI stays dependency-free.

Configure the repository secrets **`SKLAVENITIS_EMAIL`** and **`SKLAVENITIS_PASSWORD`**. Use a
dedicated test account **with at least one past order** — the job asserts `.count >= 1` and then
fetches one order detail, so a broken order-history parser fails the daily run. The job skips with
a warning when the secrets are absent. The script only adds an in-stock SKU that is **not already
in the cart**, sets it to 2, then removes it, so the account's cart is restored. A trap removes the
line and logs out even when a step fails. The browser step is authoritative: after submit it loads
the protected order-history page and fails if it lands on `/account/signin*` or still shows
`#login_form`. (`/account/` itself redirects to sign-in even for a logged-in session; do not use it
as the auth check.) A sign-in page means the `SKLAVENITIS_EMAIL`/`SKLAVENITIS_PASSWORD` secrets are
wrong, the account is unconfirmed/blocked, or the site is rejecting the automated browser. Verify
the same credentials in a normal browser; it is not a UA or header issue.

## Layout

```
sklavenitis_cli/_http.py   urllib transport and a persistent cookie jar
sklavenitis_cli/store.py   ~/.config/sklavenitis-cli (cookies 0600, address, slot)
sklavenitis_cli/parse.py   the site's markup: search cards, cart lines, slots, orders
sklavenitis_cli/api.py     endpoints, login, add-to-cart wizard, delivery, orders
sklavenitis_cli/browser.py optional Playwright login (lazy import)
sklavenitis_cli/cli.py     argparse surface and human/JSON output
scripts/daily-smoke.sh     daily account lifecycle, used by account-live.yml
SKILL.md                   agent skill: when and how to call the CLI
```

If Sklavenitis changes its markup, `parse.py` is the only file to touch; if it changes an endpoint
or a form field, `api.py` is the only file to touch. The CLI surface stays put.

## Security

- Cookies and config are written mode `0600`; passwords are never stored.
- The repository ignores `*.har`, `cookies.json`, `config.json` and `.env`. Do not commit captured
  traffic or a live session.
- `auth logout` clears local cookies; `cart clear` and `cart remove` are explicit and never
  triggered implicitly.

## License

GPL-3.0, see [LICENSE](LICENSE).
