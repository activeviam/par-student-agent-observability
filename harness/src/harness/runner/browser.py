"""Ouvrir le navigateur et arriver sur un dashboard où le chat de l'assistant est disponible."""

from contextlib import contextmanager

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from .. import config


@contextmanager
def open_browser(headed: bool = False, slow_mo_ms: int = 0):
    """Lance Chromium. `headed=True` affiche la fenêtre (pratique pour une démo)."""
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=not headed,
            channel=config.BROWSER_CHANNEL,
            slow_mo=slow_mo_ms,
        )
        try:
            yield browser
        finally:
            browser.close()


def open_dashboard(browser: Browser, url: str) -> tuple[BrowserContext, Page]:
    """Ouvre Atoti UI dans un contexte neuf : nouveau dashboard, nouvelle conversation.

    Un contexte Playwright est comme une fenêtre de navigation privée : rien n'est partagé
    entre deux runs, ce qui garantit que chaque test part du même état.
    """
    context = browser.new_context(viewport=config.VIEWPORT)
    page = context.new_page()
    page.goto(url, timeout=config.PAGE_LOAD_TIMEOUT_S * 1000)

    ai_tab = page.locator(config.AI_TAB)
    try:
        ai_tab.wait_for(timeout=15_000)
    except PlaywrightTimeoutError:
        # La page d'accueil n'est pas un dashboard : on en crée un.
        page.get_by_text(config.NEW_DASHBOARD_TEXT, exact=True).first.click()
        ai_tab.wait_for(timeout=config.PAGE_LOAD_TIMEOUT_S * 1000)

    ai_tab.click()
    page.get_by_placeholder(config.CHAT_PLACEHOLDER).wait_for(timeout=15_000)
    return context, page
