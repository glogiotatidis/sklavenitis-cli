"""Offline tests for the cart mutations, delivery flow, and auth, with a scripted session."""
from __future__ import annotations

import json
from typing import Any, Optional

import pytest

from sklavenitis_cli import api, _http, store

TIMESLOT_HTML = """
<form data-role="form-step" data-section-name="TimeslotModel">
  <input aria-label="Σάββατο 28 Νοεμβρίου, 07:00 - 09:00"
         name="TimeslotModel.SlotKey" type="radio"
         value="Local_4_20261128_07:00_09:00" />
</form>
"""

ADDRESS = {
    "label": "TEST STREET 1, TEST CITY, Ελλάδα",
    "street": "TEST STREET",
    "number": "1",
    "location": "TEST CITY",
    "state": "Αττική",
    "country": "Ελλάδα",
    "zip": "10000",
    "latitude": 37.9755972,
    "longitude": 23.7335539,
}


class FakeSession:
    def __init__(self, responses: list[_http.Response]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str, Any, dict[str, Any]]] = []

    def _next(self) -> _http.Response:
        if not self.responses:
            raise AssertionError("FakeSession ran out of responses")
        return self.responses.pop(0)

    def get(self, url: str, **kwargs: Any) -> _http.Response:
        self.calls.append(("GET", url, None, kwargs))
        return self._next()

    def post(self, url: str, form: Optional[dict[str, Any]] = None,
             **kwargs: Any) -> _http.Response:
        self.calls.append(("POST", url, form, kwargs))
        return self._next()

    def cookie(self, name: str) -> Optional[str]:
        return None


def html(body: str, url: str = api.BASE + "/", headers: Optional[dict[str, str]] = None) -> _http.Response:
    return _http.Response(200, headers or {"content-type": "text/html; charset=utf-8"}, body, url)


def made(data: Any, url: str = api.BASE + "/") -> _http.Response:
    return _http.Response(200, {"content-type": "application/json; charset=utf-8"},
                          json.dumps(data), url)


def client_with(responses: list[_http.Response]) -> api.Api:
    client = api.Api()
    client.session = FakeSession(responses)  # type: ignore[assignment]
    return client


def delivery_context(valid: bool = True) -> dict[str, Any]:
    return {
        "Addresses": [{"Selected": True, "Text": "TEST STREET 1, TEST CITY, 10000",
                       "Value": "-1", "Lat": 37.9755972, "Lon": 23.7335539}],
        "TimeSlot": {
            "IsValid": valid,
            "Starts": "2026-11-28T07:00:00+02:00" if valid else None,
            "Ends": "2026-11-28T09:00:00+02:00" if valid else None,
        },
        "Hub": {"Name": "Πειραιά", "Label": "Κέντρο Διανομής Παραγγελιών Πειραιά"},
    }


def test_add_with_valid_delivery_posts_cart_add(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made(delivery_context()),
        made([{"SKU": "111111", "Quantity": 2}]),
        made({"Items": {"111111": {"Quantity": 3.0}}}),
    ])
    data = client.add("111111", 2, address=ADDRESS)
    assert data["quantity"] == 3.0
    calls = client.session.calls  # type: ignore[attr-defined]
    assert calls[0][1] == api.ADDRESS_CONTEXT_URL
    method, url, _form, kwargs = calls[1]
    assert method == "POST" and url == api.CART_ADD_URL
    payload = kwargs["json_body"]
    assert payload[0]["SKU"] == "111111"
    assert payload[0]["Quantity"] == 2
    assert calls[2][1] == api.CART_CONTEXT_URL


def test_guest_add_prepares_address_and_nearest_slot(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made({"Addresses": [], "TimeSlot": {"IsValid": False}}),
        made({"Success": True, "ActiveSection": "AddressModel"}),
        made({"Success": True, "ActiveSection": "AddressModel"}),
        made({"Success": True, "ActiveSection": "TimeslotModel"}),
        made({"TimeslotModel": TIMESLOT_HTML}),
        made({"Success": True, "IsComplete": True}),
        made(delivery_context()),
        made([{"SKU": "111111", "Quantity": 1}]),
        made({"Items": {"111111": {"Quantity": 1.0}}}),
    ])
    data = client.add("111111", 1, address=ADDRESS)
    assert data["quantity"] == 1.0
    calls = client.session.calls  # type: ignore[attr-defined]
    assert calls[1][2] == {"MethodModel.Method": "Deliver"}
    geocode = calls[2][2]
    assert geocode["AddressModel.Phase"] == "Geocode"
    assert geocode["AddressModel.Latitude"] == "37,9755972"
    assert geocode["AddressModel.Longitude"] == "23,7335539"
    confirm = calls[3][2]
    assert confirm["AddressModel.Phase"] == "Confirm"
    assert confirm["AddressModel.StreetWithNumber"] == "TEST STREET 1"
    assert calls[5][2] == {"TimeslotModel.SlotKey": "Local_4_20261128_07:00_09:00"}
    payload = calls[7][3]["json_body"]
    assert payload[0]["Quantity"] == 1
    assert store.get_delivery()["start"] == "2026-11-28 07:00:00"


SAVED_ADDRESS_SECTION = (
    '<div data-plugin-dpfaddresscrud="{&quot;ApplySavedAddressUrl&quot;:'
    '&quot;/$component/ApplySavedAddress/&quot;}"></div>'
)


def test_authenticated_add_applies_a_saved_address(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made({"Addresses": [{"Selected": True, "Value": "42", "Text": "TEST STREET 1, TEST CITY, 10000",
                             "Lat": 37.9755972, "Lon": 23.7335539}],
              "TimeSlot": {"IsValid": False}}),
        made({"Success": True, "ActiveSection": "SavedAddressModel"}),
        made({"Addresses": [{"Selected": True, "Value": "42",
                             "Text": "TEST STREET 1, TEST CITY, 10000"}],
              "TimeSlot": {"IsValid": False}}),
        made({"SavedAddressModel": SAVED_ADDRESS_SECTION}),
        made({"success": True, "activeSection": "TimeslotModel"}),
        made({"TimeslotModel": TIMESLOT_HTML}),
        made({"Success": True, "IsComplete": True}),
        made(delivery_context()),
        made([{"SKU": "111111", "Quantity": 1}]),
        made({"Items": {"111111": {"Quantity": 1.0}}}),
    ])
    data = client.add("111111", 1)
    assert data["quantity"] == 1.0
    calls = client.session.calls  # type: ignore[attr-defined]
    apply_url = calls[4][1]
    assert apply_url.startswith(api.BASE + "/$component/ApplySavedAddress/")
    assert "addressId=42" in apply_url
    assert calls[6][2] == {"TimeslotModel.SlotKey": "Local_4_20261128_07:00_09:00"}


def test_add_reuses_a_completed_address_step(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made({"Addresses": [], "TimeSlot": {"IsValid": False}}),
        made({"Success": True, "ActiveSection": "TimeslotModel"}),
        made({"TimeslotModel": TIMESLOT_HTML}),
        made({"Success": True, "IsComplete": True}),
        made(delivery_context()),
        made([{"SKU": "111111", "Quantity": 1}]),
        made({"Items": {"111111": {"Quantity": 1.0}}}),
    ])
    data = client.add("111111", 1, address=ADDRESS)
    assert data["quantity"] == 1.0
    calls = client.session.calls  # type: ignore[attr-defined]
    assert not any(
        isinstance(form, dict) and any("AddressModel" in key for key in form)
        for _method, _url, form, _kwargs in calls
    )
    assert calls[3][2] == {"TimeslotModel.SlotKey": "Local_4_20261128_07:00_09:00"}


def test_authenticated_add_refuses_a_stale_session(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    login = html("<html>login</html>",
                 url="https://www.sklavenitis.gr/account/login/")
    client = client_with([login])
    client.session.cookie = (  # type: ignore[method-assign]
        lambda name: "session" if name == api.AUTH_COOKIE else None)
    with pytest.raises(api.AuthError, match="account session"):
        client.add("111111", 1, address=ADDRESS)
    calls = client.session.calls  # type: ignore[attr-defined]
    assert [call[0] for call in calls] == ["GET"]


def test_set_quantity_posts_cart_update(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made([{"SKU": "111111", "Quantity": 2}]),
        made({"Items": {"111111": {"Quantity": 2.0}}}),
    ])
    data = client.set_quantity("111111", 2)
    assert data["quantity"] == 2.0
    method, url, _form, kwargs = client.session.calls[0]  # type: ignore[attr-defined]
    assert method == "POST" and url == api.CART_UPDATE_URL
    assert kwargs["json_body"] == [{"SKU": "111111", "Quantity": 2}]


def test_remove_posts_cart_remove(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([made([])])
    data = client.remove("111111")
    assert data["quantity"] == 0
    method, url, _form, kwargs = client.session.calls[0]  # type: ignore[attr-defined]
    assert method == "POST" and url == api.CART_REMOVE_URL
    assert kwargs["json_body"] == [{"SKU": "111111"}]


def test_set_quantity_zero_delegates_to_remove(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([made([])])
    client.set_quantity("111111", 0)
    assert client.session.calls[0][1] == api.CART_REMOVE_URL  # type: ignore[attr-defined]


def test_address_search_uses_language_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([
        made([{"ID": "place", "Description": "TEST STREET 1, TEST CITY, Ελλάδα"}]),
        made({"Address": {"Street": "TEST STREET", "Number": "1", "ZipCode": "10000",
                          "City": "TEST CITY", "Latitude": 37.9755972,
                          "Longitude": 23.7335539},
              "ZipCodeServed": True}),
        html('<form id="ConfirmAddressForm" class="confirm-address-form"></form>'),
        _http.Response(200, {"content-type": "text/html", "X-FlowComplete": "AddressSelection"},
                       "", api.ADDRESS_SELECT_URL),
    ])
    data = client.set_address("TEST STREET 1")
    assert data["zone_error"] is None
    search_url = client.session.calls[0][1]  # type: ignore[attr-defined]
    assert "languageId=4" in search_url
    detail_url = client.session.calls[1][1]  # type: ignore[attr-defined]
    assert "languageId=4" in detail_url
    assert client.session.calls[2][2]["Latitude"] == "37,9755972"  # type: ignore[attr-defined]
    assert store.get_address()["zip"] == "10000"


def test_login_posts_the_component_form(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    orders = html("<html>orders</html>", url=api.ORDERS_URL)
    client = client_with([
        html("<html>login page</html>", url=api.LOGIN_PAGE_URL),
        made({"RedirectUrl": "/account/my-orders/"}),
        orders,
    ])
    data = client.login("user@example.invalid", "secret")
    assert data["authenticated"] is True
    form = client.session.calls[1][2]  # type: ignore[attr-defined]
    assert form == {"Email": "user@example.invalid", "Password": "secret",
                    "RememberMe": "true"}


def test_login_reports_the_site_error(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    page = '<div id="login-error-page">Το email ή ο κωδικός δεν είναι σωστά</div>'
    client = client_with([
        html("<html>login page</html>", url=api.LOGIN_PAGE_URL),
        html(page, url=api.LOGIN_URL),
    ])
    with pytest.raises(api.AuthError, match="κωδικός"):
        client.login("user@example.invalid", "wrong")


ORDER_TABLE_ONE = """
<table class="recentOrders"><tbody>
  <tr class="recentOrders__row--delivered">
    <td><div class="date-time">26/11/2026</div></td>
    <td><a href="/account/my-orders/AAAAAAAAAAAA/" class="view-order">AAAAAAAAAAAA</a></td>
    <td><span class="recentOrders__status">Ολοκληρώθηκε</span></td>
    <td><span class="price">10,00 €</span></td>
  </tr>
</tbody></table>
"""

ORDER_TABLE_TWO = """
<table class="recentOrders"><tbody>
  <tr class="recentOrders__row--delivered">
    <td><div class="date-time">20/11/2026</div></td>
    <td><a href="/account/my-orders/BBBBBBBBBBBB/" class="view-order">BBBBBBBBBBBB</a></td>
    <td><span class="recentOrders__status">Ολοκληρώθηκε</span></td>
    <td><span class="price">5,00 €</span></td>
  </tr>
</tbody></table>
"""

ORDER_DETAIL = """
<div class="pageTitle"><h1>Παραγγελία AAAAAAAAAAAA</h1>
  <div class="orderStatus">Ολοκληρώθηκε</div></div>
<table class="basketTable basketTable--orderHistory"><tbody>
  <tr class="basketTable__row"><td>
    <div class="product extras-container"><div class="product__inner">
      <a href="/p/test-111111/" class="product__title">TEST ONE</a>
      <span class="quantity">1 τεμ.</span>
      <div class="priceContainer"><div class="priceContainer__price">1,89€</div></div>
    </div></div>
  </td></tr>
</tbody></table>
<p class="orderSum">Σύνολο Παραγγελίας: 1,89 €</p>
"""


def test_orders_paginates(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    first = html(ORDER_TABLE_ONE, url=api.ORDERS_URL)
    second = html(ORDER_TABLE_TWO, url=api.ORDERS_URL + "?pg=2")
    client = client_with([first, second])
    data = client.orders(limit=2)
    assert [o["number"] for o in data["orders"]] == ["AAAAAAAAAAAA", "BBBBBBBBBBBB"]
    assert client.session.calls[0][1] == api.ORDERS_URL  # type: ignore[attr-defined]
    assert "pg=2" in client.session.calls[1][1]  # type: ignore[attr-defined]


def test_order_detail_uses_the_list_detail_link(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    listing = html(ORDER_TABLE_ONE,
                   url=api.ORDERS_URL + "?OrderNumber=AAAAAAAAAAAA")
    detail = html(ORDER_DETAIL,
                  url="https://www.sklavenitis.gr/account/my-orders/AAAAAAAAAAAA/")
    client = client_with([listing, detail])
    data = client.order("AAAAAAAAAAAA")
    assert data["order"]["number"] == "AAAAAAAAAAAA"
    assert data["order"]["items"][0]["name"] == "TEST ONE"
    assert data["order"]["items"][0]["line_total"] == 1.89
    assert data["order"]["items"][0]["unit_price"] == 1.89
    calls = client.session.calls  # type: ignore[attr-defined]
    assert "OrderNumber=AAAAAAAAAAAA" in calls[0][1]
    assert calls[1][1].endswith("/account/my-orders/AAAAAAAAAAAA/")


def test_order_detail_direct_url(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    detail = html(ORDER_DETAIL, url=api.ORDERS_URL + "?OrderNumber=AAAAAAAAAAAA")
    client = client_with([detail])
    data = client.order("AAAAAAAAAAAA")
    assert data["order"]["number"] == "AAAAAAAAAAAA"
    assert "OrderNumber=AAAAAAAAAAAA" in client.session.calls[0][1]  # type: ignore[attr-defined]


def test_orders_requires_login(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    login = html("<html>login</html>", url=api.LOGIN_PAGE_URL)
    client = client_with([login])
    with pytest.raises(api.AuthError):
        client.orders()


def test_auth_status_uses_the_protected_order_page(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([html("<html>orders</html>", url=api.ORDERS_URL)])
    assert client.is_logged_in() is True
    assert client.session.calls[0][1] == api.ORDERS_URL  # type: ignore[attr-defined]


def test_auth_status_rejects_the_signin_page(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([html("<html>signin</html>", url=api.LOGIN_PAGE_URL)])
    assert client.is_logged_in() is False


def test_auth_status_rejects_the_home_redirect(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKLAVENITIS_CONFIG_DIR", str(tmp_path))
    client = client_with([html("<html>home</html>", url=api.BASE + "/")])
    assert client.is_logged_in() is False


def test_resolve_sku() -> None:
    assert api.resolve_sku("123456") == "123456"
    assert api.resolve_sku("https://www.sklavenitis.gr/p/name-1709870/") == "1709870"
    assert api.resolve_sku("1709870/") == "1709870"
