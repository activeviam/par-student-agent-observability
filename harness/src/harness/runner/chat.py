"""Envoyer un message à l'assistant et attendre la fin de sa réponse."""

import re
import time
from dataclasses import dataclass

from playwright.sync_api import Page

from .. import config

# "Answered in 22.5s · 358ms in tools"
ANSWERED_RE = re.compile(r"Answered in\s+([\d.]+)\s*s(?:\D+?(\d+)\s*ms in tools)?")


@dataclass
class ChatAnswer:
    text: str
    app_error: bool
    timed_out: bool
    duration_s: float
    reported_duration_s: float | None = None
    tools_ms: int | None = None


def send_and_wait(page: Page, prompt: str, timeout_s: int) -> ChatAnswer:
    """Tape le prompt, appuie sur Entrée, puis attend une nouvelle bulle terminée.

    Une réponse est terminée quand sa bulle contient "Answered in …" ou "An error occurred".
    """
    page.locator(config.AI_TAB).click()
    bubbles = page.locator(config.AI_BUBBLE)
    n_before = bubbles.count()

    box = page.get_by_placeholder(config.CHAT_PLACEHOLDER)
    box.fill(prompt)
    box.press("Enter")
    start = time.monotonic()

    while time.monotonic() - start < timeout_s:
        if bubbles.count() > n_before:
            last = bubbles.last
            bubble_text = last.inner_text()
            if config.ANSWERED_TEXT in bubble_text or config.ERROR_TEXT in bubble_text:
                return _parse_answer(last, bubble_text, time.monotonic() - start)
        page.wait_for_timeout(500)

    return ChatAnswer(text="", app_error=False, timed_out=True, duration_s=time.monotonic() - start)


def _parse_answer(bubble, bubble_text: str, duration_s: float) -> ChatAnswer:
    final_steps = bubble.locator(config.FINAL_STEP)
    text = final_steps.last.inner_text() if final_steps.count() else bubble_text

    match = ANSWERED_RE.search(bubble_text)
    return ChatAnswer(
        text=text.strip(),
        app_error=config.ERROR_TEXT in text,
        timed_out=False,
        duration_s=round(duration_s, 2),
        reported_duration_s=float(match.group(1)) if match else None,
        tools_ms=int(match.group(2)) if match and match.group(2) else None,
    )
