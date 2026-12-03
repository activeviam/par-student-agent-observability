"""Lire le widget sélectionné : son type et le contenu de son panneau Fields."""

from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from .. import config
from ..observation import WidgetState

# La ligne sélectionnée de la liste des widgets porte la clé du widget courant.
_JS_WIDGET_TYPE = """(selector) => {
  const row = document.querySelector(selector);
  return row ? row.getAttribute('data-key') : null;
}"""

# Pour chaque tuile remplie du panneau Fields, on remonte au bloc qui la contient
# (attribut tabindex="0") dont le premier enfant porte le titre de la section.
_JS_FIELDS = """(panelSelector) => {
  const panel = document.querySelector(panelSelector);
  if (!panel) return {};
  const fields = {};
  for (const tile of panel.querySelectorAll('.aui-tile:not(.placeholder)')) {
    const block = tile.closest('[tabindex="0"]');
    const section = block && block.firstElementChild ? block.firstElementChild.textContent.trim() : '?';
    const name = tile.textContent.trim();
    if (name) (fields[section] = fields[section] || []).push(name);
  }
  return fields;
}"""


def read_widget_state(page: Page) -> WidgetState:
    """Ouvre l'onglet Fields, lit les tuiles, puis revient sur l'onglet de l'assistant."""
    widget_type = page.evaluate(_JS_WIDGET_TYPE, config.SELECTED_WIDGET_TYPE)

    fields: dict[str, list[str]] = {}
    try:
        page.locator(config.FIELDS_TAB).click(timeout=5_000)
        page.locator(config.FIELDS_PANEL).wait_for(state="visible", timeout=5_000)
        fields = page.evaluate(_JS_FIELDS, config.FIELDS_PANEL)
    except PlaywrightTimeoutError:
        pass  # pas de widget sélectionné : fields reste vide
    finally:
        page.locator(config.AI_TAB).click(timeout=5_000)

    return WidgetState(widget_type=widget_type, fields=fields)
