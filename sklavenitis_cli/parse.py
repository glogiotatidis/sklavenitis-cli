"""HTML fragments from Sklavenitis, turned into small dictionaries.

The site is server-rendered ASP.NET. There is no JSON search endpoint, so the
search results and cart lines are read from the HTML. The markup is stable but
not semantic: keep every selector in this file, so a redesign touches one
module.
"""
from __future__ import annotations

import html as html_mod
import json
import re
import unicodedata
from typing import Any, Optional

TAG_ATTR = re.compile(r"""([:\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.S)
# The outer product container: the class value has a standalone ``product``
# token. Nested containers are ``product-options``, ``product-flags``, etc.
PRODUCT_TAG = re.compile(
    r"""<div\b[^>]*\bclass\s*=\s*["'](?:[^"']*\s)?product(?:\s[^"']*)?["'][^>]*>""",
    re.S | re.I,
)
ORDER_HEADER = re.compile(
    r"""<[a-z0-9]+\b[^>]*\bclass\s*=\s*["'][^"']*\border-header\b[^"']*["'][^>]*>""",
    re.S | re.I,
)
ORDER_SECTION = re.compile(
    r"""<[a-z0-9]+\b[^>]*\bclass\s*=\s*["'][^"']*\border-list\b[^"']*["'][^>]*>""",
    re.S | re.I,
)
ORDER_OPTIONS = re.compile(
    r"""\bdata-plugin-orderhistory\s*=\s*(["'])(.*?)\1""",
    re.S | re.I,
)
ORDER_TABLE = re.compile(
    r"""<table\b[^>]*\bclass\s*=\s*["'][^"']*\btable-order\b[^"']*["'][^>]*>(.*?)</table>""",
    re.S | re.I,
)
ORDER_TR = re.compile(r"""<tr\b[^>]*>(.*?)</tr>""", re.S | re.I)
ORDER_TD = re.compile(r"""<td\b[^>]*>(.*?)</td>""", re.S | re.I)
ORDER_ITEM_ROW = re.compile(
    r"""<tr\b[^>]*\bclass\s*=\s*["'][^"']*\bproduct\b[^"']*["'][^>]*>(.*?)</tr>""",
    re.S | re.I,
)
RECENT_ORDERS_TABLE = re.compile(
    r"""<table\b[^>]*\bclass\s*=\s*["'][^"']*\brecentOrders\b[^"']*["'][^>]*>(.*?)</table>""",
    re.S | re.I,
)
VIEW_ORDER_LINK = re.compile(
    r"""<a\b[^>]*\bclass\s*=\s*["'][^"']*\bview-order\b[^"']*["'][^>]*>""",
    re.S | re.I,
)
# Prefer the query parameter: a detail link is
# ``/account/my-orders/order-details/?orderNumber=<id>``, so a path-first
# alternation captures "order-details" instead of the id.
ORDER_URL_ID = re.compile(r"OrderNumber=([A-Za-z0-9-]{4,})", re.I)
ORDER_PATH_ID = re.compile(r"/my-orders/([A-Za-z0-9-]{4,})/?", re.I)
ORDER_PATH_SEGMENTS = {"order-details", "orders", "my-orders"}
ORDER_NUMBER = re.compile(
    r"""(?:Αρ\.?\s*Παραγγελίας|Αριθμός\s*Παραγγελίας|Κωδ\.?\s*[Ππ]αραγγελίας
        |Order\s*(?:Number|No\.?))
        \s*[:#]?\s*([A-Z0-9][A-Z0-9-]{5,})""",
    re.I | re.X,
)
ORDER_NUMBER_QS = re.compile(r"OrderNumber=([A-Za-z0-9-]{4,})", re.I)
# Greek month names carry accents (Νοεμβρίου, Μαΐου), so a plain α-ω class
# misses them; \w minus digits/underscore covers every letter.
ORDER_DATE = re.compile(
    r"\b(?:\d{1,2}/\d{1,2}/(?:\d{2}|\d{4})"
    r"(?:[,\s]+\d{1,2}:\d{2}(?:\s*-\s*\d{1,2}:\d{2})?)?"
    r"|\d{1,2}\s+[^\W\d_]+(?:\s+[^\W\d_]+)?\s+(?:\d{2}|\d{4}))\b",
    re.UNICODE,
)
ORDER_TOTAL = re.compile(
    r"(?:Σύνολο(?:\s*Παραγγελίας)?|Total)[^0-9]{0,40}(\d+[.,]\d{2})\s*€",
    re.I,
)
KNOWN_STATUSES = re.compile(
    r"(Ολοκληρώθηκε|Παραδόθηκε|Σε εξέλιξη|Υπό επεξεργασία|Σε προετοιμασία|Ακυρώθηκε|Απέσταλται)",
    re.I,
)
# The order pages dress the same delivery date three ways: ``09/12/26`` in the
# history table, ``9 Δεκεμβρίου 2026`` in the detail header, and a full ISO
# timestamp in the JSON blobs. Callers that need arithmetic (a restock model,
# a cron digest) cannot guess which one they got, so every date we emit carries
# a ``date_iso`` alongside the display string.
GREEK_MONTHS = {
    "ιανουαριου": 1, "φεβρουαριου": 2, "μαρτιου": 3, "απριλιου": 4,
    "μαιου": 5, "ιουνιου": 6, "ιουλιου": 7, "αυγουστου": 8,
    "σεπτεμβριου": 9, "οκτωβριου": 10, "νοεμβριου": 11, "δεκεμβριου": 12,
}


def _fold(value: str) -> str:
    """Lowercase and strip accents, so Νοεμβρίου == νοεμβριου."""
    value = unicodedata.normalize("NFD", value.lower())
    return "".join(ch for ch in value if not unicodedata.combining(ch))


def iso_date(value: Optional[str]) -> Optional[str]:
    """Normalise any date the order pages show to ``YYYY-MM-DD``.

    Returns ``None`` when the string carries no recognisable date, so callers
    keep the display value instead of guessing.
    """
    if not value:
        return None
    value = value.strip()
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})", value)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if year < 100:
            year += 2000
        return f"{year:04d}-{month:02d}-{day:02d}"
    m = re.match(r"(\d{1,2})\s+([^\W\d_]+)\s+(\d{4})", value, re.UNICODE)
    if m:
        month = GREEK_MONTHS.get(_fold(m.group(2)))
        if month:
            return f"{int(m.group(3)):04d}-{month:02d}-{int(m.group(1)):02d}"
    return None


def attr(tag: str, name: str) -> Optional[str]:
    """Read one HTML attribute, single- or double-quoted, entities decoded."""
    for m in TAG_ATTR.finditer(tag):
        if m.group(1).lower() == name.lower():
            value = m.group(2) if m.group(2) is not None else m.group(3)
            return html_mod.unescape(value)
    return None


def text(value: Optional[str]) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", value)
    value = html_mod.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def greek_number(value: str) -> Optional[float]:
    """Parse ``1.234,56`` and ``1,89``; tolerate currency and NBSP."""
    if value is None:
        return None
    s = html_mod.unescape(str(value))
    s = s.replace("\u00a0", " ").replace("€", " ").strip()
    s = re.sub(r"[^\d,.\-]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _json_attr(tag: str, name: str) -> dict[str, Any]:
    raw = attr(tag, name)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


# --------------------------------------------------------------------- search

def _product_blocks(page: str) -> list[str]:
    starts = [m.start() for m in PRODUCT_TAG.finditer(page)]
    return [page[a:b] for a, b in zip(starts, starts[1:] + [len(page)])]


def _product_url(href: Optional[str]) -> Optional[str]:
    if not href:
        return None
    if href.startswith("http://") or href.startswith("https://"):
        return href
    return "https://www.sklavenitis.gr" + href


def _product_name(block: str) -> tuple[str, Optional[str]]:
    # Current tiles put the title class and the href on the anchor itself.
    for m in re.finditer(
        r"""<a\b[^>]*\bclass\s*=\s*["'][^"']*\bproduct__title\b[^"']*["'][^>]*>(.*?)</a>""",
        block, re.S | re.I,
    ):
        name = text(m.group(1))
        if name:
            return name, _product_url(attr(m.group(0), "href"))
    # Older tiles wrap the anchor in an h4 or div carrying the class.
    for m in re.finditer(
        r"""<(\w+)\b[^>]*\bclass\s*=\s*["'][^"']*\bproduct__title\b[^"']*["'][^>]*>(.*?)</\1>""",
        block, re.S | re.I,
    ):
        inner = m.group(2)
        a = re.search(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",
                      inner, re.S | re.I)
        if not a:
            continue
        name = text(a.group(2))
        if name:
            return name, _product_url(a.group(1))
    return "", None


def _product_price(block: str) -> Optional[float]:
    m = re.search(r"""\bdata-price\s*=\s*["']([^"']+)["']""", block, re.I)
    if m:
        value = greek_number(m.group(1))
        if value is not None:
            return value
    m = re.search(
        r"""<div\b[^>]*\bclass\s*=\s*["'][^"']*\bprice\b[^"']*["'][^>]*>(.*?)</div>""",
        block, re.S | re.I,
    )
    return greek_number(text(m.group(1))) if m else None


def parse_search(page: str) -> dict[str, Any]:
    products: list[dict[str, Any]] = []
    for block in _product_blocks(page):
        plugin = _json_attr(block, "data-plugin-cartbuttoncontainer")
        item = _json_attr(block, "data-item")
        sku = str(plugin.get("SKU") or item.get("ProductSKU") or "")
        if not sku:
            m = re.search(r"""\bdata-sku\s*=\s*["'](\d{5,})["']""", block)
            if m:
                sku = m.group(1)
        if not sku:
            continue
        name, url = _product_name(block)
        products.append({
            "sku": sku,
            "product_id": item.get("ProductID"),
            "name": name,
            "price": _product_price(block),
            "unit": plugin.get("Unit"),
            "step": plugin.get("Quantity") or 1,
            "max_quantity": plugin.get("MaxSellableQuantity"),
            "available": plugin.get("RemainingStock"),
            "not_buyable": bool(plugin.get("Disabled")),
            "url": url,
        })

    total = len(products)
    m = re.search(
        r"""<span\b[^>]*\bclass\s*=\s*["'][^"']*\bremain\b[^"']*["'][^>]*>\s*(\d+)""",
        page, re.S | re.I)
    if m:
        total = int(m.group(1))
    else:
        m = re.search(r"(\d+)\s*από(?:\s*τα)?\s*(\d+)\s*προϊόντα", page)
        if m:
            total = int(m.group(2))
    return {"count": len(products), "total": total, "products": products}


# ------------------------------------------------------------------------ cart

CART_ROW = re.compile(
    r"""<div\b[^>]*\bclass\s*=\s*["'][^"']*\bbasketTable__row\b[^"']*["'][^>]*>""",
    re.S | re.I,
)


def _cart_price(block: str) -> Optional[float]:
    m = re.search(
        r"""<div\b[^>]*\bclass\s*=\s*["']priceContainer__price["'][^>]*>(.*?)</div>""",
        block, re.S | re.I,
    )
    if m:
        value = greek_number(text(m.group(1)))
        if value is not None:
            return value
    m = re.search(r"""\bdata-price\s*=\s*["']([^"']+)["']""", block, re.I)
    return greek_number(m.group(1)) if m else None


def parse_cart_items(page: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    starts = [m.start() for m in CART_ROW.finditer(page)]
    for a, b in zip(starts, starts[1:] + [len(page)]):
        block = page[a:b]
        plugin = _json_attr(block, "data-plugin-cartbuttoncontainer")
        item = _json_attr(block, "data-item")
        sku = str(plugin.get("SKU") or item.get("ProductSKU") or "")
        if not sku:
            continue
        name, url = _product_name(block)
        # The server renders the line total in the price cell; the quantity
        # and unit price live in the client context, filled in by the API.
        items.append({
            "sku": sku,
            "product_id": item.get("ProductID"),
            "name": name,
            "quantity": None,
            "unit_price": None,
            "line_total": _cart_price(block),
            "url": url,
        })
    return items


# ----------------------------------------------------------------------- orders

def parse_order_options(page: str) -> dict[str, Any]:
    m = ORDER_OPTIONS.search(page)
    if not m:
        return {}
    try:
        data = json.loads(html_mod.unescape(m.group(2)))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _order_blocks(page: str) -> list[str]:
    for pattern in (ORDER_HEADER, ORDER_SECTION):
        starts = [m.start() for m in pattern.finditer(page)]
        if starts:
            return [page[a:b] for a, b in zip(starts, starts[1:] + [len(page)])]
    return []


def _first_class_text(block: str, names: str) -> str:
    m = re.search(
        r"""<\w+\b[^>]*\bclass\s*=\s*["'][^"']*(?:%s)[^"']*["'][^>]*>(.*?)</""" % names,
        block, re.S | re.I,
    )
    return text(m.group(1)) if m else ""


def _order_number(block: str, body: str) -> Optional[str]:
    value = _first_class_text(block, r"order-number|orderNo|order-no")
    if value:
        m = re.search(r"([A-Z0-9][A-Z0-9-]{5,})", value, re.I)
        if m:
            return m.group(1)
    m = ORDER_NUMBER.search(body)
    if m:
        return m.group(1)
    m = ORDER_NUMBER_QS.search(block)
    if m:
        return m.group(1)
    return None


def _order_date(block: str, body: str) -> Optional[str]:
    value = _first_class_text(block, r"date-time|date")
    m = ORDER_DATE.search(value or body)
    return m.group(0) if m else None


def _order_total(block: str, body: str) -> Optional[str]:
    matches = list(ORDER_TOTAL.finditer(body))
    # The page also embeds JSON blobs with a bare "Total": prefer the labelled
    # order total ("Σύνολο Παραγγελίας") over any generic match.
    for m in matches:
        if "Παραγγελίας" in m.group(0):
            return m.group(1) + " €"
    if matches:
        return matches[-1].group(1) + " €"
    value = _first_class_text(block, r"\bprice\b")
    m = re.search(r"(\d+[.,]\d{2})\s*€", value)
    if m:
        return m.group(1) + " €"
    amounts = re.findall(r"(\d+[.,]\d{2})\s*€", body)
    return amounts[-1] + " €" if amounts else None


def _order_status(block: str, body: str) -> Optional[str]:
    value = _first_class_text(block, r"\bstatus\b")
    if value:
        return value
    m = KNOWN_STATUSES.search(body)
    return m.group(1) if m else None


def _order_items(block: str) -> list[str]:
    names: list[str] = []
    for pattern in (r"<h3\b[^>]*>(.*?)</h3>",
                    r"<h4\b[^>]*\bclass\s*=\s*[\"'][^\"']*product__title[^\"']*[\"'][^>]*>(.*?)</h4>"):
        for m in re.finditer(pattern, block, re.S | re.I):
            name = text(m.group(1))
            if name and name not in names:
                names.append(name)
    return names[:50]


def _absolute(href: Optional[str]) -> Optional[str]:
    if not href:
        return None
    if href.startswith("http://") or href.startswith("https://"):
        return href
    return "https://www.sklavenitis.gr" + href


def _cell_total(cell: str) -> Optional[str]:
    value = _first_class_text(cell, r"\bprice\b")
    if value:
        return value if "€" in value else value + " €"
    m = re.search(r"(\d+[.,]\d{2})\s*€", text(cell))
    return m.group(0) if m else None


# A discounted order line renders the old price first and the charged one
# second: ``priceContainer__price--init`` 5,68 € followed by 4,15 €. Only the
# charged price belongs in a line total — summing the ``--init`` values of one
# live order gives 89,30 € against a 101,41 € basket.
PRICE_VALUE = re.compile(
    r"""class\s*=\s*["'][^"']*priceContainer__price[^"']*["'][^>]*>\s*(\d+[.,]\d{2})""",
    re.I,
)


def _charged_price(cell: str) -> Optional[str]:
    """The price actually billed in a basket-table price cell."""
    values = [m.group(1) for m in PRICE_VALUE.finditer(cell)
              if "--init" not in m.group(0)]
    if values:
        return values[-1]
    m = PRICE_VALUE.search(cell)
    return m.group(1) if m else None


def _cell_status(cell: str) -> Optional[str]:
    m = re.search(r"<span\b[^>]*>(.*?)</span>", cell, re.S | re.I)
    if m:
        value = text(m.group(1))
        if value:
            return value
    value = text(cell)
    value = re.sub(r"^\s*Κατάσταση\s*", "", value)
    return value or None


def _order_table_rows(page: str) -> list[dict[str, Any]]:
    """The order-history list: a table with one row per order."""
    orders: list[dict[str, Any]] = []
    for table in ORDER_TABLE.finditer(page):
        for row in ORDER_TR.finditer(table.group(1)):
            cells = [m.group(1) for m in ORDER_TD.finditer(row.group(1))]
            if len(cells) < 5:
                continue
            href = None
            m = re.search(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",
                          cells[0], re.S | re.I)
            if m:
                href = _absolute(m.group(1))
                number = text(m.group(2))
            else:
                number = ""
            if not number:
                q = ORDER_NUMBER_QS.search(cells[0])
                if q:
                    number = q.group(1)
            if not number:
                m = re.search(r"([A-Z0-9][A-Z0-9-]{5,})", text(cells[0]), re.I)
                if m:
                    number = m.group(1)
            if not number:
                continue
            date = _first_class_text(cells[1], r"date-time|date")
            if not date:
                m = ORDER_DATE.search(text(cells[1]))
                date = m.group(0) if m else None
            orders.append({
                "number": number,
                "date": date,
                "date_iso": iso_date(date),
                "total": _cell_total(cells[3]),
                "status": _cell_status(cells[4]),
                "detail_url": href,
                "items": [],
            })
    return orders


def _recent_order_rows(page: str) -> list[dict[str, Any]]:
    """The current order-history table (``table.recentOrders``)."""
    orders: list[dict[str, Any]] = []
    for table in RECENT_ORDERS_TABLE.finditer(page):
        for row in ORDER_TR.finditer(table.group(1)):
            body = row.group(1)
            if re.search(r"<th\b", body, re.I):
                continue
            href = None
            link = VIEW_ORDER_LINK.search(body)
            if link:
                href = attr(link.group(0), "href")
            if not href:
                a = re.search(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>""",
                              body, re.S | re.I)
                if a:
                    href = a.group(1)
            number = None
            if href:
                m = ORDER_URL_ID.search(href) or ORDER_PATH_ID.search(href)
                if m and m.group(1).lower() not in ORDER_PATH_SEGMENTS:
                    number = m.group(1)
            if not number:
                for a in re.finditer(r"<a\b[^>]*>(.*?)</a>", body, re.S | re.I):
                    m = re.search(r"\b([A-Z0-9][A-Z0-9-]{7,})\b", text(a.group(1)))
                    if m:
                        number = m.group(1)
                        break
            if not number:
                continue
            body_text = text(body)
            m = ORDER_DATE.search(body_text)
            date = m.group(0) if m else None
            amounts = re.findall(r"(\d+[.,]\d{2})\s*€", body_text)
            total = amounts[-1] + " €" if amounts else None
            status = _first_class_text(body, r"recentOrders__status|\bstatus\b")
            if not status:
                m = KNOWN_STATUSES.search(body_text)
                status = m.group(1) if m else None
            orders.append({
                "number": number,
                "date": date,
                "date_iso": iso_date(date),
                "total": total,
                "status": status,
                "detail_url": _absolute(href),
                "items": [],
            })
    return orders


def _order_history_items(page: str) -> list[dict[str, Any]]:
    """Product rows on the current order-detail page."""
    items: list[dict[str, Any]] = []
    seen: set[tuple[Any, Any]] = set()
    for block in _product_blocks(page):
        name, url = _product_name(block)
        if not name:
            continue
        plugin = _json_attr(block, "data-plugin-cartbuttoncontainer")
        sku = str(plugin.get("SKU") or "")
        if not sku and url:
            m = re.search(r"(\d{5,})/?$", url)
            if m:
                sku = m.group(1)
        # The redesigned detail page renders each line twice (desktop table and
        # a mobile list), so the same tile appears in two consecutive blocks.
        key = (sku or name, name)
        if key in seen:
            continue
        seen.add(key)
        body = text(block)
        quantity = None
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:τεμ|τμχ|κιλ|γρ|kg|gr)\b", body, re.I)
        if m:
            quantity = greek_number(m.group(1))
        amounts = re.findall(r"(\d+[.,]\d{2})\s*€", body)
        price_txt = amounts[-1] + " €" if amounts else None
        unit_price = greek_number(amounts[-1]) if amounts else None
        if unit_price is None:
            unit_price = _cart_price(block)
        line_total = None
        if unit_price is not None:
            line_total = round(unit_price * quantity, 2) if quantity else unit_price
        items.append({
            "name": name,
            "sku": sku,
            "quantity": quantity,
            "price": price_txt,
            "line_total": line_total,
            "unit_price": unit_price,
        })
    return items


BASKET_ROW = re.compile(
    r"""<div\b[^>]*\bclass\s*=\s*"([^"]*\bbasketTable__row\b[^"]*)"[^>]*>""", re.I
)
BASKET_CELL = re.compile(
    r"""<div\b[^>]*\bclass\s*=\s*"([^"]*\bbasketTable__cell--([\w-]+)\b[^"]*)"[^>]*>""",
    re.I,
)


def _basket_cells(chunk: str) -> dict[str, str]:
    """Slice one ``basketTable__row`` into cells keyed by their cell suffix."""
    marks = list(BASKET_CELL.finditer(chunk))
    cells: dict[str, str] = {}
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(chunk)
        cells.setdefault(mark.group(2).lower(), chunk[mark.end():end])
    return cells


def _basket_table_items(page: str) -> list[dict[str, Any]]:
    """Order lines from the ``basketTable--orderHistory`` grid.

    Each cell is read on its own: scanning the whole row lets a product name
    like "Δίσκοι ... 100τεμ" become the quantity, and the last row runs to the
    end of the document where the order total sits.
    """
    starts = list(BASKET_ROW.finditer(page))
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, mark in enumerate(starts):
        if "row--head" in mark.group(1):
            continue
        end = starts[index + 1].start() if index + 1 < len(starts) else len(page)
        cells = _basket_cells(page[mark.end():end])
        product = cells.get("product") or ""
        name, url = _product_name(product)
        if not name:
            continue
        plugin = _json_attr(product, "data-plugin-cartbuttoncontainer")
        sku = str(plugin.get("SKU") or "")
        if not sku:
            m = re.search(r"(\d{5,})", _first_class_text(product, r"product__code"))
            if m:
                sku = m.group(1)
        if not sku and url:
            m = re.search(r"(\d{5,})/?$", url)
            if m:
                sku = m.group(1)
        # The page renders the same grid twice (desktop and mobile).
        key = sku or name
        if key in seen:
            continue
        seen.add(key)
        quantity_txt = _first_class_text(cells.get("quant") or "", r"quantity__value|quantinyNo")
        quantity = greek_number(quantity_txt) if quantity_txt else None
        # The "Αξία" cell holds the charged price of ONE unit (the second of
        # the two values when the line is discounted), so the line total is
        # unit × quantity, never the cell text on its own.
        price_txt = _charged_price(cells.get("price") or "")
        unit_price = greek_number(price_txt) if price_txt else None
        if unit_price is None:
            unit_price = _cart_price(product)
        line_total = None
        if unit_price is not None:
            line_total = round(unit_price * quantity, 2) if quantity else unit_price
        items.append({
            "name": name,
            "sku": sku,
            "quantity": quantity,
            "price": price_txt + " €" if price_txt else None,
            "line_total": line_total,
            "unit_price": unit_price if unit_price is not None else line_total,
        })
    return items


def parse_order_detail(page: str) -> dict[str, Any]:
    """One order page: the header plus its product rows."""
    header = parse_orders(page)
    order: dict[str, Any] = header[0] if header else {
        "number": None, "date": None, "total": None, "status": None,
    }
    items: list[dict[str, Any]] = _basket_table_items(page)
    # Older markup: one <tr class="product ..."> per line.
    for m in (ORDER_ITEM_ROW.finditer(page) if not items else ()):
        row = m.group(1)
        link = re.search(
            r"""<h4\b[^>]*\bclass\s*=\s*["'][^"']*horizontal-products__title[^"']*["'][^>]*>
                \s*<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",
            row, re.S | re.I | re.X,
        )
        if not link:
            link = re.search(
                r"""<h4\b[^>]*\bclass\s*=\s*["'][^"']*product__title[^"']*["'][^>]*>
                    \s*<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",
                row, re.S | re.I | re.X,
            )
        if not link:
            continue
        name = text(link.group(2))
        if not name:
            continue
        sku = None
        m = re.search(r"(\d{5,})/?$", link.group(1))
        if m:
            sku = m.group(1)
        quantity_txt = _first_class_text(row, r"quantTxt|quantityNumber")
        quantity = greek_number(quantity_txt) if quantity_txt else None
        price_txt = _cell_total(row)
        line_total = greek_number(price_txt) if price_txt else None
        items.append({
            "name": name,
            "sku": sku,
            "quantity": quantity,
            "price": price_txt,
            "line_total": line_total,
            "unit_price": round(line_total / quantity, 2)
            if line_total is not None and quantity else None,
        })
    if not items:
        items = _order_history_items(page)

    body = text(page)
    if not order.get("number"):
        m = ORDER_NUMBER.search(body)
        if not m:
            m = re.search(r"Παραγγελία\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{5,})", body, re.I)
        if m:
            order["number"] = m.group(1)
    if not order.get("date"):
        m = ORDER_DATE.search(body)
        if m:
            order["date"] = m.group(0)
    if not order.get("total"):
        matches = list(ORDER_TOTAL.finditer(body))
        labelled = next((x for x in matches if "Παραγγελίας" in x.group(0)), None)
        if labelled or matches:
            order["total"] = (labelled or matches[-1]).group(1) + " €"
        else:
            amounts = re.findall(r"(\d+[.,]\d{2})\s*€", body)
            if amounts:
                order["total"] = amounts[-1] + " €"
    if not order.get("status"):
        status = _first_class_text(page, r"orderStatus|\bstatus\b")
        if not status:
            m = KNOWN_STATUSES.search(body)
            status = m.group(1) if m else None
        order["status"] = status
    order["date_iso"] = iso_date(order.get("date"))
    order["items"] = items
    return order


def parse_orders(page: str, options: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    rows = _order_table_rows(page) or _recent_order_rows(page)
    if rows:
        return rows

    options = options or {}
    fallback = options.get("CurrentOrder")
    orders: list[dict[str, Any]] = []
    for index, block in enumerate(_order_blocks(page)):
        body = text(block)
        number = _order_number(block, body)
        if not number and index == 0 and fallback:
            number = str(fallback)
        date = _order_date(block, body)
        orders.append({
            "number": number,
            "date": date,
            "date_iso": iso_date(date),
            "total": _order_total(block, body),
            "status": _order_status(block, body),
            "items": _order_items(block),
        })

    if not orders and fallback:
        body = text(page)
        date = _order_date(page, body)
        orders.append({
            "number": str(fallback),
            "date": date,
            "date_iso": iso_date(date),
            "total": _order_total(page, body),
            "status": _order_status(page, body),
            "items": _order_items(page),
        })

    # A list page can repeat an order header; keep one entry per order number.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for order in orders:
        key = order.get("number")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        unique.append(order)
    return unique


# ------------------------------------------------------------------------ slots

TIMESLOT_INPUT = re.compile(
    r"""<input\b[^>]*\bname\s*=\s*["']TimeslotModel\.SlotKey["'][^>]*>""",
    re.S | re.I,
)
SLOT_KEY = re.compile(r"(\d{4})(\d{2})(\d{2})_(\d{2}:\d{2})_(\d{2}:\d{2})")


def parse_timeslots(page: str) -> list[dict[str, Any]]:
    """The delivery wizard's slot radios, in chronological order."""
    slots: list[dict[str, Any]] = []
    for m in TIMESLOT_INPUT.finditer(page):
        tag = m.group(0)
        value = attr(tag, "value") or ""
        key = SLOT_KEY.search(value)
        if not key:
            continue
        year, month, day, start_time, end_time = key.groups()
        display = attr(tag, "aria-label") or ""
        slots.append({
            "key": value,
            "start": f"{year}-{month}-{day} {start_time}:00",
            "end": f"{year}-{month}-{day} {end_time}:00",
            "date": f"{day}/{month}/{year}",
            "display": display,
            "day": display.split(",", 1)[0].strip(),
            "timespan": f"{start_time} - {end_time}",
        })
    slots.sort(key=lambda slot: (slot["start"], slot["end"]))
    return slots
