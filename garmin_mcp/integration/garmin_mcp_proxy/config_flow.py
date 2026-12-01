"""Config flow: one click, settings come from the Garmin MCP add-on."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN, SETTINGS_FILE


def _settings_present() -> bool:
    path = Path(__file__).parent / SETTINGS_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(data.get("webhook_id") and data.get("upstream"))


class GarminMcpProxyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        if not await self.hass.async_add_executor_job(_settings_present):
            return self.async_abort(reason="addon_not_running")
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Garmin MCP Proxy", data={})
