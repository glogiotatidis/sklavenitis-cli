"""Sklavenitis.gr endpoints and the add-to-cart state machine.

Everything here was verified against the live site. The important details:

* Cart mutations are JSON array posts to ``$component/CartAdd|Update|Remove``.
  ``CartAdd`` is additive; ``CartUpdate`` sets the absolute quantity.
* A delivery address and slot must be selected before the item lands in the
  cart. The site's ``DeliveryPickupFlow`` is a stateful form: method, address
  (geocode then confirm), timeslot. The CLI defaults to the nearest slot.
* Login posts the asynchronous component form; the site may challenge automated
  browsers, so the Playwright form login is the default and cookie import is the
  fallback.
"""
from __future__ import annotations

import html as html_mod
import json
import re
import urllib.parse
import urllib.request
from typing import Any, Optional

from . import _http, parse, store

BASE = _http.BASE

LOGIN_PAGE_URL = BASE + "/account/login/"
LOGIN_URL = BASE + "/$component/AccountLogin/"
LOGOUT_URL = BASE + "/account/logout/"
CART_ADD_URL = BASE + "/$component/CartAdd/"
CART_UPDATE_URL = BASE + "/$component/CartUpdate/"
CART_REMOVE_URL = BASE + "/$component/CartRemove/"
CART_CONTEXT_URL = BASE + "/$component/ClientContext/?type=Cart"
ADDRESS_CONTEXT_URL = BASE + "/$component/ClientContext/?type=AddressSelection"
CART_VIEW_URL = BASE + "/$component/CartSummary/?view=Full/Index"
ADDRESS_SEARCH_URL = BASE + "/api/Address/Search"
ADDRESS_DETAILS_URL = BASE + "/api/Address/Details"
ADDRESS_SELECT_URL = BASE + "/$component/AddressSelectionDelivery/"
ADDRESS_SELECT_DELIVERY_URL = BASE + "/$component/AddressSelectionSelectDeliveryAddress/"
DPF_SUBMIT_URL = BASE + "/$component/DeliveryPickupFlowSubmitSection/"
DPF_RENDER_URL = BASE + "/$component/DeliveryPickupFlowRenderSections/"
SEARCH_URL = BASE + "/apotelesmata-anazitisis/"
ORDERS_URL = BASE + "/account/my-orders/"
LANGUAGE_ID = 4

SORTS = {
    "relevance": "9",
    "cheapest": "6",
    "expensive": "7",
    "name": "15",
    "unit": "13",
}

SKU_RE = re.compile(r"(\d{5,})(?:[/?#]|$)")
AUTH_COOKIE = "nvsite"


class ApiError(RuntimeError):
    pass


class AuthError(ApiError):
    pass


class AddressRequired(ApiError):
    pass


def resolve_sku(target: str) -> str:
    """Accept a bare SKU, a product URL, or any string containing the SKU."""
    target = (target or "").strip()
    if target.isdigit():
        return target
    m = SKU_RE.search(target)
    if m:
        return m.group(1)
    raise ApiError(f"cannot find a Sklavenitis product id in {target!r}")


def greek_decimal(value: Any) -> str:
    """The address form posts Greek-locale decimals (comma)."""
    s = f"{float(value):.10f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


class Api:
    def __init__(self, timeout: int = 30, verbose: bool = False) -> None:
        self.session = _http.Session(timeout=timeout)
        self.session.verbose = verbose
        self.verbose = verbose
        self.config = store.load_config()

    # ------------------------------------------------------------------ headers
    @staticmethod
    def ajax(*, new: bool = False, modal: bool = False, noredirect: bool = False,
             referer: Optional[str] = None) -> dict[str, str]:
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "AnalyticsTracker-Enabled": "true",
            "Origin": BASE,
        }
        if new:
            headers["X-UserFlow-New"] = "true"
        if modal:
            headers["X-Modal"] = "true"
        if noredirect:
            headers["X-NoRedirect"] = "true"
        if referer:
            headers["Referer"] = referer
        return headers

    def _referer(self) -> str:
        return BASE + "/basket/"

    # -------------------------------------------------------------------- auth
    def authenticated_hint(self) -> bool:
        return bool(self.session.cookie(AUTH_COOKIE))

    def is_logged_in(self) -> bool:
        # The account area redirects to sign-in for guests; the order history
        # is protected and is the authority. It can answer the first request
        # with a 403 bot challenge; that response sets the cookie the retry needs.
        path = "/account/my-orders"
        r = self.session.get(BASE + path + "/", headers={"Referer": BASE + "/account/"})
        if r.status == 403:
            r = self.session.get(BASE + path + "/", headers={"Referer": BASE + "/account/"})
        if r.status != 200:
            return False
        return urllib.parse.urlsplit(r.url or "").path.rstrip("/") == path

    def login(self, email: str, password: str, *, remember: bool = True) -> dict[str, Any]:
        if not email or not password:
            raise AuthError("email and password are required")
        # The login form is posted asynchronously to a component endpoint.
        # Keep the page GET so the session starts with the site's cookies.
        self.session.get(LOGIN_PAGE_URL, headers={"Referer": BASE + "/"})
        form = {
            "Email": email,
            "Password": password,
            "RememberMe": "true" if remember else "false",
        }
        r = self.session.post(
            LOGIN_URL,
            form,
            headers=self.ajax(noredirect=True, referer=LOGIN_PAGE_URL),
        )
        redirect = ""
        if r.is_json:
            data = r.json()
            if isinstance(data, dict):
                redirect = str(data.get("RedirectUrl") or "")
        elif "login-error-page" in r.text:
            message = ""
            m = re.search(r'id="login-error-page"[^>]*>(.*?)</', r.text, re.S | re.I)
            if m:
                message = parse.text(m.group(1))
            raise AuthError(message or "the site rejected the email or password")
        if r.status >= 400:
            raise AuthError(f"login failed with HTTP {r.status}")
        if not self.is_logged_in():
            raise AuthError(
                "login failed: Sklavenitis did not confirm the session. "
                "Check the email/password, or log in in a browser and import "
                "the Cookie header with `sklavenitis auth import --cookie '...'`."
            )
        return {"authenticated": True, "email": email,
                **({"redirect": redirect} if redirect else {})}

    def logout(self) -> dict[str, Any]:
        self.session.post(
            LOGOUT_URL,
            {},
            headers=self.ajax(noredirect=True, referer=BASE + "/account/"),
        )
        self.session.clear()
        store.clear_delivery()
        return {"ok": True}

    def import_cookies(self, raw: str) -> dict[str, Any]:
        raw = raw.strip()
        if raw.lower().startswith("cookie:"):
            raw = raw.split(":", 1)[1].strip()
        cookies: list[dict[str, Any]] = []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
            except ValueError as exc:
                raise AuthError(f"cookie JSON is invalid: {exc}") from exc
            if not isinstance(parsed, list):
                raise AuthError("cookie JSON must be a list")
            cookies = [c for c in parsed if isinstance(c, dict) and c.get("name")]
        else:
            for part in raw.split(";"):
                if "=" not in part:
                    continue
                name, value = part.split("=", 1)
                name = name.strip()
                if not name:
                    continue
                cookies.append({
                    "name": name,
                    "value": value.strip(),
                    "domain": ".sklavenitis.gr",
                    "path": "/",
                    "secure": True,
                    "expires": None,
                })
        if not cookies:
            raise AuthError("no cookies found")

        # Validate before touching the live jar: a bad paste must not throw away
        # the guest cart (or a working login) that is already on disk.
        candidate = _http.Session(timeout=self.session.timeout)
        candidate.jar = _http.cookies_to_jar(cookies)
        candidate.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(candidate.jar))
        candidate.save_enabled = False
        original = self.session
        self.session = candidate
        try:
            authenticated = self.is_logged_in()
        except _http.TransportError as exc:
            raise AuthError(f"could not verify the imported cookies: {exc}") from exc
        finally:
            self.session = original

        if not authenticated:
            raise AuthError(
                "the imported cookies are not logged in; the existing session was preserved"
            )
        self.session.jar = candidate.jar
        self.session.opener = candidate.opener
        self.session.save()
        return {"imported": len(cookies), "authenticated": True}

    # ------------------------------------------------------------------ search
    def search(self, query: str, *, limit: int = 10, page: int = 1,
               sort: str = "relevance") -> dict[str, Any]:
        if not query.strip():
            raise ApiError("query is empty")
        sortby = SORTS.get(sort, SORTS["relevance"])
        results: list[dict[str, Any]] = []
        total = 0
        current = max(1, page)
        pages = 0
        while len(results) < limit and pages < 20:
            params = {"q": query, "srt": sortby, "pg": current}
            r = self.session.get(SEARCH_URL + "?" + urllib.parse.urlencode(params))
            if r.status != 200:
                raise ApiError(f"search returned HTTP {r.status}")
            parsed = parse.parse_search(r.text)
            if pages == 0:
                total = parsed.get("total") or 0
            products = parsed.get("products") or []
            if not products:
                break
            results.extend(products)
            pages += 1
            current += 1
        results = results[:limit]
        return {
            "query": query,
            "sort": sort,
            "page": page,
            "count": len(results),
            "total": total,
            "results": results,
        }

    # ------------------------------------------------------------------ orders
    @staticmethod
    def _require_account_page(r: _http.Response) -> None:
        final = r.url or ""
        if (r.status != 200 or "/account/" not in final
                or "/account/signin" in final or "/account/login" in final):
            raise AuthError("log in to see the order history: `sklavenitis auth login`")

    def _orders_page(self, page: int) -> str:
        url = ORDERS_URL if page == 1 else ORDERS_URL + "?" + urllib.parse.urlencode({"pg": page})
        r = self.session.get(url, headers={"Referer": BASE + "/account/"})
        self._require_account_page(r)
        return r.text

    def orders(self, limit: int = 10) -> dict[str, Any]:
        if limit < 1:
            raise ApiError("--limit must be at least 1")
        orders: list[dict[str, Any]] = []
        seen: set[str] = set()
        page = 1
        while len(orders) < limit and page <= 50:
            rows = parse.parse_orders(self._orders_page(page))
            if not rows:
                break
            fresh = 0
            for order in rows:
                number = order.get("number")
                key = str(number) if number else None
                if key and key in seen:
                    continue
                if key:
                    seen.add(key)
                orders.append(order)
                fresh += 1
                if len(orders) >= limit:
                    break
            if not fresh:
                break
            page += 1
        return {
            "count": len(orders[:limit]),
            "orders": orders[:limit],
            "has_more": len(orders) >= limit,
        }

    def order(self, target: str) -> dict[str, Any]:
        target = (target or "").strip()
        if not target:
            raise ApiError("an order number or detail URL is required")
        bare = "/" not in target and "?" not in target and not target.startswith("http")
        if target.startswith("http://") or target.startswith("https://"):
            url = target
        elif "?" in target or "/" in target:
            url = urllib.parse.urljoin(ORDERS_URL, target)
        else:
            url = ORDERS_URL + "?" + urllib.parse.urlencode({"OrderNumber": target})
        r = self.session.get(url, headers={"Referer": ORDERS_URL})
        self._require_account_page(r)
        final = r.url or ""
        order = parse.parse_order_detail(r.text)
        if bare and parse.RECENT_ORDERS_TABLE.search(r.text):
            # The query form landed on the list page; use the row's detail
            # link when it has one, otherwise return the list row itself.
            rows = parse.parse_orders(r.text)
            row = next((item for item in rows
                        if str(item.get("number")) == target), None)
            if row is None:
                row = next((item for item in self.orders(limit=50).get("orders", [])
                            if str(item.get("number")) == target), None)
            detail_url = str((row or {}).get("detail_url") or "")
            if (detail_url.startswith(("http://", "https://"))
                    and "/account/" in detail_url and not detail_url.endswith("#")):
                r = self.session.get(detail_url, headers={"Referer": ORDERS_URL})
                self._require_account_page(r)
                final = r.url or ""
                order = parse.parse_order_detail(r.text)
        if not order.get("number") and not order.get("items"):
            raise ApiError(f"no order found for {target!r}")
        if not order.get("number") and bare:
            order["number"] = target
        return {"order": order, "url": final}

    # -------------------------------------------------------------------- cart
    def _context(self, url: str, *, required: bool = True) -> dict[str, Any]:
        r = self.session.post(
            url,
            {},
            headers={**self.ajax(referer=self._referer()),
                     "Accept": "application/json, text/plain, */*"},
        )
        if not r.is_json:
            if required:
                raise ApiError(f"context returned HTTP {r.status}: {r.text[:160]}")
            return {}
        data = r.json()
        return data if isinstance(data, dict) else {}

    def cart_items(self, context: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
        r = self.session.get(CART_VIEW_URL, headers=self.ajax(referer=self._referer()))
        if r.status != 200:
            return []
        items = parse.parse_cart_items(r.text)
        if not items:
            return []
        context = context if context is not None else self._context(CART_CONTEXT_URL)
        entries = context.get("Items") or {}
        for item in items:
            entry = entries.get(str(item["sku"])) or {}
            try:
                quantity = float(entry.get("Quantity") or 0)
            except (TypeError, ValueError):
                continue
            item["quantity"] = quantity
            line_total = item.get("line_total")
            if line_total is not None and quantity:
                item["unit_price"] = round(line_total / quantity, 2)
        return items

    @staticmethod
    def _selected_address(context: dict[str, Any]) -> Optional[dict[str, Any]]:
        addresses = [item for item in context.get("Addresses") or []
                     if isinstance(item, dict)]
        for address in addresses:
            if address.get("Selected"):
                return address
        return addresses[0] if addresses else None

    @staticmethod
    def _current_slot(context: dict[str, Any]) -> dict[str, Any]:
        timeslot = context.get("TimeSlot") or {}
        hub = context.get("Hub") or {}
        starts = str(timeslot.get("Starts") or "")
        ends = str(timeslot.get("Ends") or "")
        info = ""
        day = ""
        if starts and ends:
            info = f"{starts[11:16]} - {ends[11:16]}"
            day = f"{starts[8:10]}/{starts[5:7]}/{starts[0:4]}"
        return {
            "info": info or None,
            "day": day or None,
            "with_day": f"{day}, {info}" if day and info else (info or None),
            "date": starts or None,
            "end": ends or None,
            "hub": hub.get("Label") or hub.get("Name"),
            "is_valid": bool(timeslot.get("IsValid")),
        }

    def cart(self) -> dict[str, Any]:
        address_context = self._context(ADDRESS_CONTEXT_URL)
        cart_context = self._context(CART_CONTEXT_URL)
        selected = self._selected_address(address_context)
        items = self.cart_items(cart_context)
        return {
            "authenticated": self.authenticated_hint(),
            "address": selected.get("Text") if selected else None,
            "slot": self._current_slot(address_context),
            "summary": {
                "items": cart_context.get("Count"),
                "total": cart_context.get("ItemsTotal"),
                "can_checkout": None,
                "minimum_order_reached": None,
            },
            "items": items,
        }

    # ------------------------------------------------------- cart mutations
    @staticmethod
    def _mutation_error(data: Any) -> str:
        if isinstance(data, dict):
            for key in ("SelectionState", "Errors"):
                value = data.get(key)
                parts: list[str] = []
                if isinstance(value, list):
                    for item in value:
                        if isinstance(item, dict):
                            parts.extend(str(v) for v in item.values() if v)
                        else:
                            parts.append(str(item))
                elif isinstance(value, dict):
                    parts.extend(str(v) for v in value.values() if v)
                if parts:
                    return "; ".join(parts)
            for key in ("Message", "Error"):
                if data.get(key):
                    return str(data[key])
        return str(data)[:200]

    def _cart_mutation(self, url: str, payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
        r = self.session.post(
            url,
            json_body=payload,
            headers={**self.ajax(referer=self._referer()),
                     "Accept": "application/json, text/plain, */*"},
        )
        if r.status == 401:
            raise AuthError("this cart mutation needs a logged-in session; run `sklavenitis auth login`")
        if not r.is_json:
            if "login-panel__form" in r.text or "login-error-page" in r.text:
                raise AuthError(
                    "the site asked for a login before changing the cart; "
                    "run `sklavenitis auth login` or import a browser session"
                )
            raise ApiError(f"cart update returned HTTP {r.status}: {r.text[:160]}")
        data = r.json()
        if isinstance(data, list):
            return data
        message = self._mutation_error(data)
        if r.status >= 400:
            raise ApiError(f"the site rejected the cart change: {message}")
        raise ApiError(f"cart update failed: {message}")

    def _sku_quantity(self, sku: str) -> float:
        context = self._context(CART_CONTEXT_URL)
        entry = (context.get("Items") or {}).get(str(sku)) or {}
        try:
            return float(entry.get("Quantity") or 0)
        except (TypeError, ValueError):
            return 0.0

    def set_quantity(self, sku: str, quantity: float) -> dict[str, Any]:
        if quantity <= 0:
            return self.remove(sku)
        self._cart_mutation(CART_UPDATE_URL, [{"SKU": sku, "Quantity": quantity}])
        return {"ok": True, "sku": sku, "quantity": self._sku_quantity(sku)}

    def remove(self, sku: str) -> dict[str, Any]:
        self._cart_mutation(CART_REMOVE_URL, [{"SKU": sku}])
        return {"ok": True, "sku": sku, "quantity": 0}

    def clear_cart(self) -> dict[str, Any]:
        removed = []
        for item in self.cart_items():
            self.remove(str(item["sku"]))
            removed.append(str(item["sku"]))
        return {"removed": removed, "count": len(removed)}

    # --------------------------------------------------------- delivery flow
    def _dpf_submit(self, section: str, fields: dict[str, Any]) -> dict[str, Any]:
        url = DPF_SUBMIT_URL + "?" + urllib.parse.urlencode(
            {"sectionName": section, "renderingMode": "ActiveSectionOnly"})
        r = self.session.post(
            url,
            fields,
            headers={**self.ajax(noredirect=True, referer=self._referer()),
                     "X-NoRedirect": "true",
                     "Accept": "application/json, text/plain, */*"},
        )
        if not r.is_json:
            raise ApiError(f"delivery step {section} returned HTTP {r.status}: {r.text[:160]}")
        data = r.json()
        if not isinstance(data, dict):
            raise ApiError(f"delivery step {section} returned {data!r}")
        if data.get("Errors"):
            raise ApiError(
                f"the site rejected the delivery {section}: {self._mutation_error(data)}")
        return data

    def _dpf_section(self, name: str) -> str:
        url = DPF_RENDER_URL + "?" + urllib.parse.urlencode([
            ("renderingMode", "ActiveSectionOnly"),
            ("sectionNames", name),
        ])
        r = self.session.get(
            url,
            headers={**self.ajax(referer=self._referer()),
                     "Accept": "application/json, text/plain, */*"},
        )
        if r.status != 200:
            raise ApiError(f"delivery section {name} returned HTTP {r.status}")
        if r.is_json:
            data = r.json()
            return str(data.get(name) or "") if isinstance(data, dict) else ""
        return r.text

    def _address_fields(self, address: dict[str, Any], phase: str,
                        *, confirm: bool = False) -> dict[str, str]:
        def decimal(value: Any) -> str:
            return greek_decimal(value) if value is not None else ""

        fields = {
            "AddressModel.AddressString": str(address.get("label") or ""),
            "AddressModel.Street": str(address.get("street") or ""),
            "AddressModel.Number": str(address.get("number") or ""),
            "AddressModel.ZipCode": str(address.get("zip") or ""),
            "AddressModel.City": str(address.get("location") or ""),
            "AddressModel.State": str(address.get("state") or ""),
            "AddressModel.Latitude": decimal(address.get("latitude")),
            "AddressModel.Longitude": decimal(address.get("longitude")),
            "AddressModel.IsNotServed": "False",
            "AddressModel.PromptAdditionalNotes": "False",
            "AddressModel.Phase": phase,
        }
        if confirm:
            fields.update({
                "AddressModel.StreetWithNumber": (
                    f"{address.get('street') or ''} {address.get('number') or ''}".strip()),
                "AddressModel.FloorNumber": "",
                "AddressModel.Comments": "",
                "AddressModel.AddressId": "",
            })
        return fields

    def _saved_address_fields(self, selected: dict[str, Any]) -> dict[str, str]:
        text = str(selected.get("Text") or "")
        head, _, tail = text.partition(",")
        city = tail.strip().partition(",")[0].strip()
        m = re.search(r"(\d{5})\s*$", text)
        zip_code = m.group(1) if m else ""
        lat = selected.get("Lat")
        lon = selected.get("Lon")
        return {
            "AddressModel.AddressString": text,
            "AddressModel.StreetWithNumber": head.strip(),
            "AddressModel.Street": head.strip(),
            "AddressModel.Number": "",
            "AddressModel.City": city,
            "AddressModel.ZipCode": zip_code,
            "AddressModel.State": "",
            "AddressModel.Latitude": greek_decimal(lat) if lat is not None else "",
            "AddressModel.Longitude": greek_decimal(lon) if lon is not None else "",
            "AddressModel.IsNotServed": "False",
            "AddressModel.PromptAdditionalNotes": "False",
            "AddressModel.FloorNumber": "",
            "AddressModel.Comments": "",
            "AddressModel.AddressId": str(selected.get("Value") or ""),
            "AddressModel.Phase": "Confirm",
        }

    def _select_saved_address(self, selected: dict[str, Any]) -> None:
        address_id = selected.get("Value")
        if address_id in (None, ""):
            raise ApiError("the account has no selectable delivery address")
        url = ADDRESS_SELECT_DELIVERY_URL + "?" + urllib.parse.urlencode(
            {"addressId": address_id})
        r = self.session.post(url, {}, headers=self.ajax(modal=True, referer=self._referer()))
        if r.status >= 400:
            raise ApiError(f"the site rejected the saved address (HTTP {r.status})")

    @staticmethod
    def _apply_saved_address_url(section: str) -> Optional[str]:
        m = re.search(
            r"""ApplySavedAddressUrl(?:&quot;|["'])\s*:\s*(?:&quot;|["'])([^"'&]+)""",
            section)
        return html_mod.unescape(m.group(1)) if m else None

    @staticmethod
    def _saved_address_form_fields(section: str,
                                   context: dict[str, Any]) -> dict[str, str]:
        selected = Api._selected_address(context) or {}
        chosen_value = str(selected.get("Value") or "")
        fields: dict[str, str] = {}
        radios: dict[str, list[tuple[str, bool]]] = {}
        for m in re.finditer(r"<input\b[^>]*>", section, re.S | re.I):
            tag = m.group(0)
            name = parse.attr(tag, "name")
            if not name:
                continue
            kind = (parse.attr(tag, "type") or "").lower()
            value = parse.attr(tag, "value") or ""
            if kind == "radio":
                radios.setdefault(name, []).append((value, "checked" in tag.lower()))
            elif kind not in ("submit", "button"):
                fields[name] = value
        groups = {name: options for name, options in radios.items()
                  if "address" in name.lower()}
        if not groups:
            groups = {name: options for name, options in radios.items()
                      if len(options) > 1}
        for name, options in groups.items():
            values = [value for value, _checked in options]
            pick = chosen_value if chosen_value in values else None
            if pick is None:
                pick = next((value for value, checked in options if checked), values[0])
            fields[name] = pick
        return fields

    def _advance_saved_address(self, context: dict[str, Any]) -> dict[str, Any]:
        section = self._dpf_section("SavedAddressModel")
        url = self._apply_saved_address_url(section)
        selected = self._selected_address(context)
        if url and selected:
            url = urllib.parse.urljoin(BASE + "/", url)
            r = self.session.post(
                url + "?" + urllib.parse.urlencode(
                    {"addressId": str(selected.get("Value") or "")}),
                {},
                headers=self.ajax(referer=self._referer()),
            )
            if r.is_json:
                data = r.json()
                if isinstance(data, dict) and data.get("success") and data.get("activeSection"):
                    return {"Success": True, "IsComplete": False,
                            "ActiveSection": data["activeSection"]}
        fields = self._saved_address_form_fields(section, context)
        if not fields:
            raise ApiError("the site did not expose a saved delivery address")
        return self._dpf_submit("SavedAddressModel", fields)

    def _prepare_delivery(self, address: Optional[dict[str, Any]],
                          selected: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
        method = self._dpf_submit("MethodModel", {"MethodModel.Method": "Deliver"})
        if method.get("IsComplete") or method.get("ActiveSection") == "TimeslotModel":
            # A previous delivery command already completed the address step.
            result = method
        elif method.get("ActiveSection") == "SavedAddressModel":
            context = self._context(ADDRESS_CONTEXT_URL)
            result = self._advance_saved_address(context)
        elif address:
            self._dpf_submit("AddressModel", self._address_fields(address, "Geocode"))
            result = self._dpf_submit(
                "AddressModel", self._address_fields(address, "Confirm", confirm=True))
        elif selected:
            try:
                self._select_saved_address(selected)
            except (ApiError, _http.TransportError):
                pass
            fields = self._saved_address_fields(selected)
            result = self._dpf_submit("AddressModel", fields)
            if not result.get("IsComplete") and result.get("ActiveSection") == "AddressModel":
                # The saved address shows a confirmation view first.
                result = self._dpf_submit("AddressModel", fields)
        else:
            raise AddressRequired(
                "a delivery address is required before the first add; "
                "run `sklavenitis address set '<street, city or postal code>'`"
            )
        if not result.get("IsComplete") and result.get("ActiveSection") != "TimeslotModel":
            raise ApiError(
                "the site did not accept the delivery address "
                f"({self._mutation_error(result.get('Errors') or result)})")
        slots = parse.parse_timeslots(self._dpf_section("TimeslotModel"))
        if not slots:
            raise ApiError("the site returned no available delivery slots for this address")
        return slots

    def _select_slot(self, slot: dict[str, Any]) -> dict[str, Any]:
        self._dpf_submit("TimeslotModel", {"TimeslotModel.SlotKey": slot["key"]})
        context = self._context(ADDRESS_CONTEXT_URL)
        if not (context.get("TimeSlot") or {}).get("IsValid"):
            raise ApiError("the delivery slot was rejected; retry with `sklavenitis delivery set <n>`")
        saved = {key: slot.get(key) for key in
                 ("key", "start", "end", "date", "display", "day", "timespan")}
        self.config = store.set_delivery(saved)
        return slot

    def _ensure_delivery(self, address: Optional[dict[str, Any]],
                         slot_index: int) -> dict[str, Any]:
        context = self._context(ADDRESS_CONTEXT_URL)
        selected = self._selected_address(context)
        timeslot = context.get("TimeSlot") or {}
        if selected and timeslot.get("IsValid") and slot_index == 0:
            return self._current_slot(context)
        slots = self._prepare_delivery(address, selected)
        index = max(slot_index, 0)
        if index >= len(slots):
            raise ApiError(
                f"delivery slot {index + 1} is out of range; "
                f"{len(slots)} slots are available (run `sklavenitis delivery`)")
        return self._select_slot(slots[index])

    def add(self, sku: str, quantity: float = 1, *,
            address: Optional[dict[str, Any]] = None,
            slot_index: int = 0) -> dict[str, Any]:
        """Add one SKU, selecting the delivery address and slot first.

        ``slot_index`` is zero-based into the enabled slots, which are in
        chronological order; 0 is the nearest delivery date.
        """
        if quantity <= 0:
            raise ApiError("quantity must be greater than zero")
        if self.authenticated_hint() and not self.is_logged_in():
            # Do not let a stale account cookie turn an account mutation into
            # a silent guest-cart write.
            raise AuthError(
                "an account session is stored but the site does not accept it; "
                "run `sklavenitis auth status`, re-login if needed, or "
                "`sklavenitis auth logout` to use a guest cart"
            )
        address = address or store.get_address(self.config)
        self._ensure_delivery(address, slot_index)
        result = self._cart_mutation(CART_ADD_URL, [{
            "id": None,
            "SKU": sku,
            "Quantity": quantity,
            "Comments": "",
            "List": json.dumps({"id": "search-results", "name": "search-results"}),
        }])
        final = self._sku_quantity(sku)
        return {"ok": True, "sku": sku, "quantity": final,
                "added_quantity": quantity, "items": result}

    # ----------------------------------------------------------------- address
    def address_search(self, term: str) -> list[dict[str, Any]]:
        if len(term.strip()) < 3:
            raise ApiError("address search needs at least 3 characters")
        r = self.session.get(
            ADDRESS_SEARCH_URL + "?" + urllib.parse.urlencode(
                {"term": term, "languageId": LANGUAGE_ID}),
            headers=self.ajax(referer=BASE + "/"),
        )
        if not r.is_json:
            raise ApiError(f"address search returned HTTP {r.status}: {r.text[:160]}")
        data = r.json()
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict) and data.get("Success"):
            return [item for item in data.get("Response") or [] if isinstance(item, dict)]
        message = self._mutation_error(data) if isinstance(data, dict) else str(data)[:160]
        raise ApiError(message or "address search failed")

    def address_details(self, place_id: str, description: str) -> dict[str, Any]:
        r = self.session.get(
            ADDRESS_DETAILS_URL + "?" + urllib.parse.urlencode(
                {"id": place_id, "text": description, "languageId": LANGUAGE_ID}),
            headers=self.ajax(referer=BASE + "/"),
        )
        if not r.is_json:
            raise ApiError(f"address details returned HTTP {r.status}: {r.text[:160]}")
        data = r.json()
        if isinstance(data, dict) and "Address" in data:
            return data
        if isinstance(data, dict) and data.get("Success"):
            return data.get("Response") or {}
        raise ApiError("address details failed")

    def _select_address(self, address: dict[str, Any]) -> None:
        def decimal(value: Any) -> str:
            return greek_decimal(value) if value is not None else ""

        form = {
            "AddressString": str(address.get("label") or ""),
            "Street": str(address.get("street") or ""),
            "Number": str(address.get("number") or ""),
            "City": str(address.get("location") or ""),
            "ZipCode": str(address.get("zip") or ""),
            "State": str(address.get("state") or ""),
            "Latitude": decimal(address.get("latitude")),
            "Longitude": decimal(address.get("longitude")),
        }
        r = self.session.post(
            ADDRESS_SELECT_URL + "?step=Geocode",
            form,
            headers=self.ajax(modal=True, referer=self._referer()),
        )
        if r.status != 200 or "confirm-address-form" not in r.text:
            raise ApiError("the site did not recognize the address")
        r = self.session.post(
            ADDRESS_SELECT_URL + "?step=ConfirmAddress",
            {key: form[key] for key in
             ("Street", "Number", "City", "ZipCode", "Latitude", "Longitude")},
            headers=self.ajax(modal=True, referer=self._referer()),
        )
        if r.status != 200:
            raise ApiError(f"the site rejected the address (HTTP {r.status})")
        if (r.headers.get("X-FlowComplete") or "") == "AddressSelection":
            return
        context = self._context(ADDRESS_CONTEXT_URL, required=False)
        if not self._selected_address(context):
            raise ApiError("the site did not confirm the address")

    def set_address(self, query: str, *, pick: int = 1) -> dict[str, Any]:
        candidates = self.address_search(query)
        if not candidates:
            raise ApiError(f"no address matches {query!r}")
        if pick < 1 or pick > len(candidates):
            raise ApiError(f"pick must be between 1 and {len(candidates)}")
        candidate = candidates[pick - 1]
        details = self.address_details(str(candidate["ID"]), str(candidate["Description"]))
        if not details.get("ZipCodeServed"):
            raise ApiError(f"Sklavenitis does not deliver to {candidate['Description']}")
        raw = details.get("Address") or {}
        if not raw.get("ZipCode"):
            raise ApiError("the address lookup returned no postal code")
        address = {
            "label": raw.get("AutocompleteFormattedAddress") or candidate["Description"],
            "street": raw.get("Street") or "",
            "number": raw.get("Number") or "",
            "location": raw.get("City") or "",
            "state": raw.get("State") or "",
            "country": raw.get("Country") or "Ελλάδα",
            "zip": str(raw.get("ZipCode")),
            "latitude": raw.get("Latitude"),
            "longitude": raw.get("Longitude"),
            "place_id": candidate["ID"],
        }
        self.config = store.set_address(address)
        zone_error = None
        try:
            self._select_address(address)
        except (ApiError, _http.TransportError) as exc:
            zone_error = str(exc)
        return {"address": address, "candidates": candidates, "zone_error": zone_error}

    # ----------------------------------------------------------------- delivery
    def _delivery_slots(self) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        context = self._context(ADDRESS_CONTEXT_URL)
        selected = self._selected_address(context)
        slots = parse.parse_timeslots(self._dpf_section("TimeslotModel"))
        if not slots:
            address = store.get_address(self.config)
            slots = self._prepare_delivery(address, selected)
            context = self._context(ADDRESS_CONTEXT_URL)
        return slots, context

    def delivery(self) -> dict[str, Any]:
        slots, context = self._delivery_slots()
        selected = self._selected_address(context)
        return {
            "current": self._current_slot(context),
            "saved": store.get_delivery(self.config),
            "address": selected.get("Text") if selected else None,
            "nearest": slots[0] if slots else None,
            "slots": slots,
        }

    def set_delivery(self, *, index: Optional[int] = None,
                     start: Optional[str] = None) -> dict[str, Any]:
        slots, _context = self._delivery_slots()
        if not slots:
            raise ApiError("no available delivery slots for this address")
        chosen = None
        if start:
            for slot in slots:
                if start in (slot.get("key"), slot.get("start"), slot.get("display"),
                             slot.get("timespan")):
                    chosen = slot
                    break
            if chosen is None:
                raise ApiError(f"no slot matching {start!r}")
        else:
            i = (index or 1) - 1
            if i < 0 or i >= len(slots):
                raise ApiError(f"slot number must be between 1 and {len(slots)}")
            chosen = slots[i]
        self._select_slot(chosen)
        return {"selected": chosen, "slots": slots}
