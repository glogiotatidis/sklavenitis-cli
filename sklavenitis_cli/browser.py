"""Optional browser login for the site's asynchronous sign-in form.

Playwright is imported lazily: the core CLI still has no runtime dependencies.
The flow submits the real sign-in form, verifies the protected order-history
page, and writes the cookies into the normal config directory. The direct
`auth login` remains available for token/cookie import workflows.
"""
from __future__ import annotations

from urllib.parse import urlsplit

from . import store
from ._http import BASE, UA
from .api import AuthError


def browser_login(email: str, password: str, *, headless: bool = False) -> dict:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AuthError(
            "browser login needs Playwright: "
            "pip install playwright && python -m playwright install --with-deps chromium "
            "(or run `sklavenitis auth login --direct`)"
        ) from exc

    cookies: list[dict] = []
    ok = False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=headless,
                args=["--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(user_agent=UA, locale="el-GR")
            page = context.new_page()
            page.goto(BASE + "/account/login/",
                      wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_selector("form.login-panel__form", state="visible", timeout=30_000)
            page.fill("#Email", email)
            page.fill("#Password", password)
            submitted = False
            try:
                with page.expect_response(
                    lambda response: "AccountLogin" in response.url, timeout=30_000
                ):
                    page.evaluate(
                        "document.querySelector('form.login-panel__form').requestSubmit()")
                submitted = True
            except PlaywrightTimeoutError:
                pass
            if submitted:
                try:
                    page.wait_for_load_state("networkidle", timeout=10_000)
                except PlaywrightTimeoutError:
                    pass
                # `/account/` redirects to sign-in even for a logged-in
                # session. The protected order-history page is the authority.
                page.goto(BASE + "/account/my-orders/",
                          wait_until="domcontentloaded", timeout=30_000)
                final_path = urlsplit(page.url).path.rstrip("/")
                ok = (final_path == "/account/my-orders"
                      and page.locator("form.login-panel__form").count() == 0)
                cookies = context.cookies()
            browser.close()
    except AuthError:
        raise
    except Exception as exc:
        hint = "" if not headless else " Try a headed browser under Xvfb."
        raise AuthError(f"browser login failed: {exc}{hint}") from exc

    if not ok:
        raise AuthError(
            "browser login did not reach the order history page. "
            "Check the email/password and account status."
        )

    exported = []
    for cookie in cookies:
        if not cookie["domain"].endswith("sklavenitis.gr"):
            continue
        expires = cookie.get("expires")
        if expires is not None and expires < 0:
            expires = None
        exported.append({
            "name": cookie["name"],
            "value": cookie["value"],
            "domain": cookie["domain"],
            "path": cookie.get("path") or "/",
            "secure": bool(cookie.get("secure")),
            "expires": expires,
        })
    store.save_cookies(exported)
    return {
        "authenticated": True,
        "browser": True,
        "cookies": str(store.cookie_path()),
    }
