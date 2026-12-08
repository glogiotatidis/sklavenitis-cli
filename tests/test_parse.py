"""Parser tests on synthetic Sklavenitis fragments (no network, no site data)."""
from __future__ import annotations

from sklavenitis_cli import parse

SEARCH_PAGE = """
<div class="product extras-container">
  <div class="product__inner">
    <div class="wishlist"><button data-sku="111111"></button></div>
    <div class="product__detailsWrap">
      <div class="product__titleWrap">
        <a href="/p/test-one-111111/" class="product__title">TEST PRODUCT ONE</a>
      </div>
    </div>
    <p class="priceContainer__price offerPrice" data-price="1,89">1,89€</p>
    <div data-plugin-cartbuttoncontainer='{"Disabled":false,"RemainingStock":4.0,"Quantity":1.0,
         "SKU":"111111","MaxSellableQuantity":12.0,"Unit":"τεμ."}'></div>
  </div>
</div>
<div class="product extras-container">
  <div class="product__inner">
    <div class="wishlist"><button data-sku="222222"></button></div>
    <div class="product__detailsWrap">
      <div class="product__titleWrap">
        <a href="/p/test-two-222222/" class="product__title">TEST PRODUCT TWO</a>
      </div>
    </div>
    <p class="priceContainer__price" data-price="12,50">12,50€</p>
    <div data-plugin-cartbuttoncontainer='{"Disabled":true,"RemainingStock":0.0,"Quantity":0.5,
         "SKU":"222222","MaxSellableQuantity":9.0,"Unit":"κιλό"}'></div>
  </div>
</div>
<div class="loadMore next">
  <p class="loadMore__text"><span class="seen">24</span> από <span class="remain">120</span> προϊόντα</p>
</div>
"""

CART_PAGE = """
<div class="basketTable__row basketTable__row--columns" role="row">
  <div class="basketTable__cell" role="columnheader">Προϊόν</div>
</div>
<div class="basketTable__row" role="row">
  <div class="basketTable__cell basketTable__cell--product" role="cell">
    <div class="product extras-container">
      <div class="product__inner">
        <a href="/p/test-one-111111/" class="product__title">TEST PRODUCT ONE</a>
        <div data-plugin-cartbuttoncontainer='{"Disabled":false,"RemainingStock":4.0,
             "Quantity":1.0,"SKU":"111111"}'></div>
      </div>
    </div>
  </div>
  <div class="basketTable__cell basketTable__cell--price" role="cell">
    <div class="priceContainer">
      <div class="priceContainer__price--init">4,00€</div>
      <div class="priceContainer__price">3,78€</div>
    </div>
  </div>
</div>
<div class="basketTable__row" role="row">
  <div class="basketTable__cell basketTable__cell--product" role="cell">
    <div class="product extras-container">
      <div class="product__inner">
        <a href="/p/recommendation-999999/" class="product__title">RECOMMENDATION</a>
      </div>
    </div>
  </div>
</div>
"""

TIMESLOT_PAGE = """
<form data-role="form-step" data-section-name="TimeslotModel">
  <input aria-label="Σάββατο 28 Νοεμβρίου, 09:00 - 11:00"
         class="timeslotsTable__slotInput" name="TimeslotModel.SlotKey"
         type="radio" value="Local_4_20261128_09:00_11:00" />
  <input aria-label="Σάββατο 28 Νοεμβρίου, 07:00 - 09:00"
         class="timeslotsTable__slotInput" name="TimeslotModel.SlotKey"
         type="radio" value="Local_4_20261128_07:00_09:00" />
</form>
"""

ORDER_PAGE = """
<div data-plugin-orderhistory="{&quot;CurrentOrder&quot;:&quot;ABCDEF123456&quot;,
     &quot;PreviousOrder&quot;:&quot;AAAAAAAAAAAA&quot;,
     &quot;PreviousOrderUrl&quot;:&quot;/account/istoriko-paraggelion/?OrderNumber=AAAAAAAAAAAA&quot;}">
  <section class="order-list">
    <div class="order-header">
      <div class="order-header__left"><span class="date-time">26/11/2026 10:30</span></div>
      <div class="order-header__center"><span class="order-number">ABCDEF123456</span></div>
      <div class="order-header__right"><span class="price">45,20 €</span></div>
      <div class="status">Ολοκληρώθηκε</div>
    </div>
    <div class="table product"><h3>TEST PRODUCT ONE</h3></div>
    <div class="table product"><h3>TEST PRODUCT TWO</h3></div>
  </section>
</div>
"""

ORDER_TABLE_PAGE = """
<table class="table-order table-sticky-header">
  <thead><tr><th class="table-order__code"><div class="table__th">Κωδικός Παραγγελίας</div></th></tr></thead>
  <tbody>
    <tr>
      <td><div class="table-order__title">Κωδικός Παραγγελίας</div>
          <a href="/account/istoriko-paraggelion/?OrderNumber=ABCDEF123456">ABCDEF123456</a></td>
      <td><div class="table-order__title">Χρόνος Παράδοσης</div>
          <div class="date-time">17/11/2026</div></td>
      <td><div class="table-order__title">Διεύθυνση Παράδοσης</div>
          <address>TEST ADDRESS</address></td>
      <td><div class="table-order__title">Αξία</div>
          <div class="table-order__price price">45,20 €</div></td>
      <td class="table-order__centered"><div class="table-order__title">Κατάσταση</div>
          <span>Έχει παραδοθεί</span></td>
      <td class="table-order__centered"><span>repeat</span></td>
    </tr>
  </tbody>
</table>
"""

RECENT_ORDERS_PAGE = """
<table class="recentOrders">
  <thead><tr><th>Ημερομηνία</th><th>Παραγγελία</th><th>Κατάσταση</th><th>Αξία</th></tr></thead>
  <tbody>
    <tr class="recentOrders__row--delivered">
      <td><div class="date-time">17/11/2026</div></td>
      <td><a href="/account/my-orders/ABCDEF123456/" class="view-order">ABCDEF123456</a></td>
      <td><span class="recentOrders__status">Έχει παραδοθεί</span></td>
      <td><span class="price">45,20 €</span></td>
    </tr>
  </tbody>
</table>
"""

NEW_ORDER_DETAIL_PAGE = """
<div class="pageTitle">
  <h1>Παραγγελία ABCDEF123456</h1>
  <div class="orderStatus orderStatus--success">Έχει παραδοθεί</div>
</div>
<table class="basketTable basketTable--orderHistory"><tbody>
  <tr class="basketTable__row">
    <td>
      <div class="product extras-container">
        <div class="product__inner">
          <a href="/p/test-product-111111/" class="product__title">TEST PRODUCT ONE</a>
          <span class="quantity">2 τεμ.</span>
          <div class="priceContainer">
            <div class="priceContainer__price">3,78€</div>
          </div>
        </div>
      </div>
    </td>
  </tr>
</tbody></table>
<p class="orderSum">Σύνολο Παραγγελίας: 3,78 €</p>
"""

ORDER_DETAIL_PAGE = """
<div class="order-header">
  <div class="order-header__wrapper"><div class="order-header__content">
    <div class="order-header__left">
      <div class="order-header__title">Χρόνος Παράδοσης</div>
      <div class="date-time">17/11/2026</div>
    </div>
    <div class="order-header__center">
      <div class="order-header__title">Κωδικός Παραγγελίας</div>
      <div class="order-number">ABCDEF123456</div>
      <div class="status">Έχει παραδοθεί</div>
    </div>
    <div class="order-header__right">
      <div class="order-header__title">Αξία</div>
      <div class="price">45,20 €</div>
    </div>
  </div></div>
</div>
<section class="cart history">
  <table><tbody>
    <tr class="product horizontal-products__tr">
      <td class="product-td"><div class="horizontal-products__product"><article>
        <h4 class="horizontal-products__title"><a href="/p/test-product-111111/">TEST PRODUCT ONE</a></h4>
      </article></div></td>
      <td class="quant-td"><div class="quantTxt">2 τεμ.</div></td>
      <td class="priceWrp"><div class="price">3,78 €</div></td>
    </tr>
    <tr class="product horizontal-products__tr">
      <td class="product-td"><div class="horizontal-products__product"><article>
        <h4 class="horizontal-products__title"><a href="/p/test-product-222222/">TEST PRODUCT TWO</a></h4>
      </article></div></td>
      <td class="quant-td"><div class="quantTxt">1 τεμ.</div></td>
      <td class="priceWrp"><div class="price">1,89 €</div></td>
    </tr>
  </tbody></table>
</section>
"""

def test_search_products_and_total() -> None:
    data = parse.parse_search(SEARCH_PAGE)
    assert data["count"] == 2
    assert data["total"] == 120
    first = data["products"][0]
    assert first["sku"] == "111111"
    assert first["name"] == "TEST PRODUCT ONE"
    assert first["price"] == 1.89
    assert first["available"] == 4.0
    assert first["unit"] == "τεμ."
    assert first["max_quantity"] == 12.0
    assert first["url"] == "https://www.sklavenitis.gr/p/test-one-111111/"
    second = data["products"][1]
    assert second["step"] == 0.5
    assert second["available"] == 0.0
    assert second["not_buyable"] is True


def test_cart_counts_only_rows_with_a_cart_button() -> None:
    items = parse.parse_cart_items(CART_PAGE)
    assert len(items) == 1
    assert items[0]["sku"] == "111111"
    assert items[0]["line_total"] == 3.78
    assert items[0]["quantity"] is None


def test_timeslots_are_chronological() -> None:
    slots = parse.parse_timeslots(TIMESLOT_PAGE)
    assert [s["start"] for s in slots] == [
        "2026-11-28 07:00:00", "2026-11-28 09:00:00"]
    assert slots[0]["key"] == "Local_4_20261128_07:00_09:00"
    assert slots[0]["timespan"] == "07:00 - 09:00"
    assert slots[0]["day"] == "Σάββατο 28 Νοεμβρίου"


def test_order_options_and_order_fields() -> None:
    options = parse.parse_order_options(ORDER_PAGE)
    assert options["CurrentOrder"] == "ABCDEF123456"
    assert options["PreviousOrderUrl"].endswith("OrderNumber=AAAAAAAAAAAA")
    orders = parse.parse_orders(ORDER_PAGE, options)
    assert len(orders) == 1
    order = orders[0]
    assert order["number"] == "ABCDEF123456"
    assert order["date"] == "26/11/2026 10:30"
    assert order["total"] == "45,20 €"
    assert order["status"] == "Ολοκληρώθηκε"
    assert order["items"] == ["TEST PRODUCT ONE", "TEST PRODUCT TWO"]


def test_order_table_rows() -> None:
    orders = parse.parse_orders(ORDER_TABLE_PAGE)
    assert len(orders) == 1
    order = orders[0]
    assert order["number"] == "ABCDEF123456"
    assert order["date"] == "17/11/2026"
    assert order["date_iso"] == "2026-11-17"
    assert order["total"] == "45,20 €"
    assert order["status"] == "Έχει παραδοθεί"
    assert order["detail_url"].endswith("OrderNumber=ABCDEF123456")
    assert order["items"] == []


def test_recent_orders_table() -> None:
    orders = parse.parse_orders(RECENT_ORDERS_PAGE)
    assert len(orders) == 1
    order = orders[0]
    assert order["number"] == "ABCDEF123456"
    assert order["date"] == "17/11/2026"
    assert order["date_iso"] == "2026-11-17"
    assert order["total"] == "45,20 €"
    assert order["status"] == "Έχει παραδοθεί"
    assert order["detail_url"].endswith("/account/my-orders/ABCDEF123456/")


def test_new_order_detail_page() -> None:
    order = parse.parse_order_detail(NEW_ORDER_DETAIL_PAGE)
    assert order["number"] == "ABCDEF123456"
    assert order["total"] == "3,78 €"
    assert order["status"] == "Έχει παραδοθεί"
    assert len(order["items"]) == 1
    item = order["items"][0]
    assert item["name"] == "TEST PRODUCT ONE"
    assert item["sku"] == "111111"
    assert item["quantity"] == 2
    # The tile shows the unit price; the line is unit × quantity.
    assert item["unit_price"] == 3.78
    assert item["line_total"] == 7.56


def test_order_detail_items() -> None:
    order = parse.parse_order_detail(ORDER_DETAIL_PAGE)
    assert order["number"] == "ABCDEF123456"
    assert order["date"] == "17/11/2026"
    assert order["date_iso"] == "2026-11-17"
    assert order["total"] == "45,20 €"
    assert order["status"] == "Έχει παραδοθεί"
    assert len(order["items"]) == 2
    first = order["items"][0]
    assert first["name"] == "TEST PRODUCT ONE"
    assert first["sku"] == "111111"
    assert first["quantity"] == 2
    assert first["price"] == "3,78 €"
    assert first["line_total"] == 3.78
    assert first["unit_price"] == 1.89


def test_order_fallback_uses_options_without_header() -> None:
    page = '<div data-plugin-orderhistory=\'{"CurrentOrder":"ABCDEF123456"}\'>' \
           '<span class="status">Σε εξέλιξη</span><span class="price">3,50 €</span></div>'
    options = parse.parse_order_options(page)
    orders = parse.parse_orders(page, options)
    assert len(orders) == 1
    assert orders[0]["number"] == "ABCDEF123456"
    assert orders[0]["total"] == "3,50 €"


def test_greek_number() -> None:
    assert parse.greek_number("1.234,56 €") == 1234.56
    assert parse.greek_number("1,89") == 1.89
    assert parse.greek_number("—") is None


def test_iso_date_accepts_every_format_the_pages_use() -> None:
    # History table, detail header, JSON timestamp, already-ISO.
    assert parse.iso_date("17/11/26, 14:00-16:00") == "2026-11-17"
    assert parse.iso_date("17/11/2026") == "2026-11-17"
    assert parse.iso_date("9 Δεκεμβρίου 2026") == "2026-12-09"
    assert parse.iso_date("17 Νοεμβρίου 2026") == "2026-11-17"
    assert parse.iso_date("2026-12-09 19:00:00") == "2026-12-09"
    assert parse.iso_date("") is None
    assert parse.iso_date("Σε αναμονή") is None


# Markup copied from the 2026 eDelivery site: the list links to
# ``order-details/?orderNumber=`` with a two-digit year, and the detail page
# carries an orderSum header, a JSON blob with a bare "Total" and the same
# basket grid twice.
LIVE_RECENT_ORDERS_PAGE = """
<table class="recentOrders" aria-label="Πρόσφατες παραγγελίες">
  <thead><tr><th>Κωδ. παραγγελίας</th><th>Κατάσταση</th><th>Αξία</th>
    <th>Υπηρεσία</th><th>Διεύθυνση</th><th>Χρόνος</th><th>Επιλογές</th></tr></thead>
  <tbody>
    <tr class="recentOrders__row recentOrders__row--delivered" data-ordernumber="CBFE4FA4B02B">
      <td><a href="/account/my-orders/order-details/?orderNumber=CBFE4FA4B02B" class="link link--md">CBFE4FA4B02B</a></td>
      <td><span class="recentOrders__status">Παραδόθηκε</span></td>
      <td><strong>114,00€</strong></td>
      <td><strong>Παράδοση</strong></td>
      <td>Σύμης 4, Μελίσσια</td>
      <td>17/11/26, 14:00-16:00</td>
      <td><a href="#" class="button repeatOrder">Επανάληψη</a></td>
    </tr>
  </tbody>
</table>
"""

LIVE_ORDER_DETAIL_PAGE = """
<table class="orderSum" aria-label="Στοιχεία παραγγελίας"><tbody>
  <tr class="orderSum__row"><th class="orderSum__label">Κωδ. παραγγελίας</th>
    <td><span class="">CBFE4FA4B02B</span>
        <span class="orderStatus orderStatus--success">Παραδόθηκε</span></td></tr>
  <tr class="orderSum__row"><th class="orderSum__label">Χρόνος Παράδοσης</th>
    <td>Τρίτη 17 Νοεμβρίου 2026 14:00</td></tr>
</tbody></table>
<script>var cart = {"Total":"0,00€"};</script>
<div class="basketTable basketTable--orderHistory" role="table">
  <div class="basketTable__row basketTable__row--head" role="rowheader">
    <div class="basketTable__cell basketTable__cell--product" role="columnheader">ΠΡΟΪΟΝ (2)</div>
    <div class="basketTable__cell basketTable__cell--price" role="columnheader">Αξία</div>
    <div class="basketTable__cell basketTable__cell--quant" role="columnheader">ΠΟΣΟΤΗΤΑ</div>
  </div>
  <div class="basketTable__body" role="rowgroup">
    <div class="basketTable__row" role="row">
      <div class="basketTable__cell basketTable__cell--product" role="cell">
        <div class="product extras-container">
          <div class="product__code">1646284</div>
          <a href="/p/pom-pon-1646284/" class="product__title">POM PON Δίσκοι Ντεμακιγιάζ 100τεμ</a>
          <div data-plugin-cartbuttoncontainer='{"Disabled":false,"SKU":"1646284"}'></div>
        </div>
      </div>
      <div class="basketTable__cell basketTable__cell--price" role="cell">
        <div class="priceContainer"><div class="priceContainer__price">1,23<span class="currency">€</span></div></div>
      </div>
      <div class="basketTable__cell basketTable__cell--quant" role="cell">
        <div class="quantity"><span class="quantity__value">1</span><span class="quantity__unit">τεμ.</span></div>
      </div>
    </div>
    <div class="basketTable__row" role="row">
      <div class="basketTable__cell basketTable__cell--product" role="cell">
        <div class="product extras-container">
          <div class="product__code">1274076</div>
          <a href="/p/elite-1274076/" class="product__title">ELITE Φρυγανιά Σίτου 180g</a>
          <div data-plugin-cartbuttoncontainer='{"Disabled":false,"SKU":"1274076"}'></div>
        </div>
      </div>
      <div class="basketTable__cell basketTable__cell--price" role="cell">
        <div class="priceContainer"><div class="priceContainer__price">1,05<span class="currency">€</span></div></div>
      </div>
      <div class="basketTable__cell basketTable__cell--quant" role="cell">
        <div class="quantity"><span class="quantity__value">2</span><span class="quantity__unit">τεμ.</span></div>
      </div>
    </div>
  </div>
</div>
<div class="basketTable basketTable--orderHistory" role="table">
  <div class="basketTable__body" role="rowgroup">
    <div class="basketTable__row" role="row">
      <div class="basketTable__cell basketTable__cell--product" role="cell">
        <div class="product extras-container">
          <div class="product__code">1646284</div>
          <a href="/p/pom-pon-1646284/" class="product__title">POM PON Δίσκοι Ντεμακιγιάζ 100τεμ</a>
          <div data-plugin-cartbuttoncontainer='{"Disabled":false,"SKU":"1646284"}'></div>
        </div>
      </div>
      <div class="basketTable__cell basketTable__cell--price" role="cell">
        <div class="priceContainer"><div class="priceContainer__price">1,23<span class="currency">€</span></div></div>
      </div>
      <div class="basketTable__cell basketTable__cell--quant" role="cell">
        <div class="quantity"><span class="quantity__value">1</span><span class="quantity__unit">τεμ.</span></div>
      </div>
    </div>
    <div class="basketTable__row" role="row">
      <div class="basketTable__cell basketTable__cell--product" role="cell">
        <div class="product extras-container">
          <div class="product__code">1274076</div>
          <a href="/p/elite-1274076/" class="product__title">ELITE Φρυγανιά Σίτου 180g</a>
          <div data-plugin-cartbuttoncontainer='{"Disabled":false,"SKU":"1274076"}'></div>
        </div>
      </div>
      <div class="basketTable__cell basketTable__cell--price" role="cell">
        <div class="priceContainer"><div class="priceContainer__price">1,05<span class="currency">€</span></div></div>
      </div>
      <div class="basketTable__cell basketTable__cell--quant" role="cell">
        <div class="quantity"><span class="quantity__value">2</span><span class="quantity__unit">τεμ.</span></div>
      </div>
    </div>
  </div>
</div>
<table class="orderSum orderSum--totals"><tbody>
  <tr><td>Χρέωση Διαλογής &amp; Αποστολής</td><td>1,00 €</td></tr>
  <tr><td>Σύνολο Παραγγελίας</td><td>114,00<span class="currency">€</span></td></tr>
</tbody></table>
"""


def test_recent_orders_detail_link_resolves_to_the_order_number() -> None:
    orders = parse.parse_orders(LIVE_RECENT_ORDERS_PAGE)
    assert len(orders) == 1
    order = orders[0]
    assert order["number"] == "CBFE4FA4B02B"
    assert order["date"] == "17/11/26, 14:00-16:00"
    assert order["date_iso"] == "2026-11-17"
    assert order["total"] == "114,00 €"
    assert order["status"] == "Παραδόθηκε"
    assert order["detail_url"].endswith("orderNumber=CBFE4FA4B02B")


def test_order_detail_header_ignores_embedded_totals() -> None:
    order = parse.parse_order_detail(LIVE_ORDER_DETAIL_PAGE)
    assert order["number"] == "CBFE4FA4B02B"
    assert order["date"] == "17 Νοεμβρίου 2026"
    assert order["date_iso"] == "2026-11-17"
    assert order["total"] == "114,00 €"
    assert order["status"] == "Παραδόθηκε"


def test_order_detail_items_come_from_their_own_cells() -> None:
    order = parse.parse_order_detail(LIVE_ORDER_DETAIL_PAGE)
    assert [item["sku"] for item in order["items"]] == ["1646284", "1274076"]
    first, second = order["items"]
    # "100τεμ" in the name is not the quantity.
    assert first["quantity"] == 1
    assert first["line_total"] == 1.23
    assert second["quantity"] == 2
    # The last row must not swallow the order total that follows the grid.
    assert second["unit_price"] == 1.05
    assert second["line_total"] == 2.10


# Discounted lines render the pre-discount price first (``--init``) and the
# charged one second; only the second is billed.
DISCOUNTED_ORDER_DETAIL = """
<table class="basketTable basketTable--orderHistory"><tbody>
  <div class="basketTable__row" role="row">
    <div class="basketTable__cell basketTable__cell--product" role="cell">
      <div class="product extras-container">
        <div class="product__code">1624767</div>
        <a href="/p/trata-1624767/" class="product__title">TRATA Τόνος σε Νερό 3x56g</a>
      </div>
    </div>
    <div class="basketTable__cell basketTable__cell--price" role="cell">
      <div class="priceContainer"><div class="priceContainer__price priceContainer__price priceContainer__price--init">5,68<span class="currency">€</span></div><div class="priceContainer__price">4,15<span class="currency">€</span></div></div>
    </div>
    <div class="basketTable__cell basketTable__cell--quant" role="cell">
      <div class="quantinyNo">2 τεμ.</div>
    </div>
  </div>
</tbody></table>
"""


def test_discounted_line_uses_the_charged_price_not_the_old_one() -> None:
    order = parse.parse_order_detail(DISCOUNTED_ORDER_DETAIL)
    item = order["items"][0]
    assert item["price"] == "4,15 €"
    assert item["unit_price"] == 4.15
    assert item["line_total"] == 8.30
