"""Temporary CI diagnostic for the Sklavenitis sign-in form.

Prints booleans, statuses, and redacted validation messages only. Never prints
the email, password, cookies, or full page content.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "https://www.sklavenitis.gr/"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36")
AUTH = ".AspNet.ApplicationCookie_Frontend4"


def redact(value: str, email: str) -> str:
    return value.replace(email, "<EMAIL>")[:300]


def main() -> int:
    email = os.environ["SKLAVENITIS_EMAIL"]
    password = os.environ["SKLAVENITIS_PASSWORD"]
    print("email_has_outer_whitespace=" + str(email != email.strip()))
    print("email_has_inner_whitespace=" + str(any(ch.isspace() for ch in email.strip())))
    print("password_has_outer_whitespace=" + str(password != password.strip()))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(user_agent=UA, locale="el-GR")
        page = context.new_page()
        page.goto(BASE + "account/signin-register/", wait_until="domcontentloaded",
                  timeout=60_000)
        page.wait_for_selector("#login_form", state="visible", timeout=30_000)
        auth_before = next(
            (c["value"] for c in context.cookies() if c["name"] == AUTH), None
        )
        page.fill("#Email", email)
        page.fill("#Password", password)

        response = None
        try:
            with page.expect_response(
                lambda r: "LoginUserFlow" in r.url, timeout=30_000
            ) as info:
                page.evaluate("document.querySelector('#Login').requestSubmit()")
            response = info.value
        except PlaywrightTimeoutError:
            pass

        if response is not None:
            try:
                body = response.text()
            except Exception:
                body = ""
            print("login_status=" + str(response.status))
            print("login_content_type=" + str(response.headers.get("content-type", "")))
            print("login_body_len=" + str(len(body)))
            lower = body.lower()
            for key in ("captcha", "recaptcha", "επαληθευση", "verification", "otp",
                        "μιας χρησης", "λαθος", "invalid", "ανεπιτυχ", "δεν βρεθηκε",
                        "υπερβηκατε"):
                print("body_has_" + key.replace(" ", "_") + "=" + str(key in lower))
        page.wait_for_timeout(1000)

        messages = page.locator(
            ".field-validation-error, .validation-summary-errors, .ErrorMsg"
        ).all_inner_texts()
        print("validation_messages=" + str([redact(m, email) for m in messages if m.strip()]))
        print("login_form_present_after=" + str(page.locator("#login_form").count() > 0))
        print("page_path_after=" + urlsplit(page.url).path)
        page_html = page.content().lower()
        print("page_has_logout=" + str(
            "αποσύνδεση" in page_html or "αποσυνδεση" in page_html
            or "/account/logout" in page_html
        ))
        print("page_has_account_link=" + str("/account/istoriko-paraggelion" in page_html))

        try:
            account_page = page.goto(BASE + "account/", wait_until="domcontentloaded",
                                     timeout=30_000)
            print("browser_account_status=" + str(account_page.status if account_page else ""))
            print("browser_account_path=" + urlsplit(page.url).path)
            print("browser_account_login_form=" + str(page.locator("#login_form").count() > 0))
        except PlaywrightTimeoutError:
            print("browser_account_timeout=True")

        try:
            orders_page = page.goto(BASE + "account/istoriko-paraggelion/",
                                    wait_until="domcontentloaded", timeout=30_000)
            print("browser_orders_status=" + str(orders_page.status if orders_page else ""))
            print("browser_orders_path=" + urlsplit(page.url).path)
            print("browser_orders_table=" + str(page.locator("table.table-order").count() > 0))
        except PlaywrightTimeoutError:
            print("browser_orders_timeout=True")

        auth_after = next(
            (c["value"] for c in context.cookies() if c["name"] == AUTH), None
        )
        print("auth_cookie_present_before=" + str(bool(auth_before)))
        print("auth_cookie_present_after=" + str(bool(auth_after)))
        print("auth_cookie_changed=" + str(bool(auth_after) and auth_after != auth_before))

        try:
            account = context.request.get(
                BASE + "account/", max_redirects=0, timeout=45_000
            )
            print("account_status=" + str(account.status))
            print("account_location_path=" + urlsplit(
                account.headers.get("location", "")
            ).path)
        except Exception as exc:
            print("account_request_error=" + type(exc).__name__)
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
