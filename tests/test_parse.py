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
    assert item["unit_price"] == 1.89
    assert item["line_total"] == 3.78


def test_order_detail_items() -> None:
    order = parse.parse_order_detail(ORDER_DETAIL_PAGE)
    assert order["number"] == "ABCDEF123456"
    assert order["date"] == "17/11/2026"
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
