"""Garmin MCP Proxy.

Registers one Home Assistant webhook with a long random id and forwards it to
the Garmin MCP add-on. The webhook is reachable through Nabu Casa remote UI, so
Claude can use it as a custom connector. The add-on only accepts requests that
carry the internal token, which only this proxy knows.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from aiohttp import ClientError, ClientTimeout, web

from homeassistant.components import persistent_notification, webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, NOTIFICATION_ID, SETTINGS_FILE

_LOGGER = logging.getLogger(__name__)

# Headers passed from Claude to the add-on, and back.
REQUEST_HEADERS = {
    "accept",
    "content-type",
    "mcp-protocol-version",
    "mcp-session-id",
    "last-event-id",
}
RESPONSE_HEADERS = {
    "content-type",
    "mcp-session-id",
    "mcp-protocol-version",
    "cache-control",
}
TIMEOUT = ClientTimeout(total=None, connect=10, sock_read=300)


def _load_settings() -> dict:
    path = Path(__file__).parent / SETTINGS_FILE
    return json.loads(path.read_text(encoding="utf-8"))


def _remote_url(hass: HomeAssistant) -> str | None:
    try:
        from homeassistant.components import cloud

        return cloud.async_remote_ui_url(hass)
    except Exception:  # noqa: BLE001 - cloud missing, not logged in, remote off
        return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        settings = await hass.async_add_executor_job(_load_settings)
    except (OSError, ValueError) as err:
        raise ConfigEntryNotReady(f"Garmin MCP add-on settings not found: {err}") from err

    webhook_id: str = settings["webhook_id"]
    upstream: str = settings["upstream"]
    token: str = settings["internal_token"]
    session = async_get_clientsession(hass)

    async def handle(hass: HomeAssistant, _webhook_id: str, request: web.Request):
        headers = {k: v for k, v in request.headers.items() if k.lower() in REQUEST_HEADERS}
        headers["Authorization"] = f"Bearer {token}"
        body = await request.read()
        resp: web.StreamResponse | None = None
        try:
            async with session.request(
                request.method,
                upstream,
                data=body or None,
                headers=headers,
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as upstream_resp:
                resp = web.StreamResponse(status=upstream_resp.status)
                for key, value in upstream_resp.headers.items():
                    if key.lower() in RESPONSE_HEADERS:
                        resp.headers[key] = value
                await resp.prepare(request)
                async for chunk in upstream_resp.content.iter_any():
                    await resp.write(chunk)
                await resp.write_eof()
                return resp
        except (ClientError, TimeoutError, ConnectionResetError) as err:
            if resp is not None and resp.prepared:
                _LOGGER.debug("Garmin MCP stream ended early: %s", err)
                return resp
            _LOGGER.warning("Garmin MCP add-on not reachable: %s", err)
            return web.json_response({"error": "garmin_mcp_addon_unreachable"}, status=502)

    # POST only: the server is stateless and never pushes messages, so a GET
    # stream is not needed (Home Assistant answers GET with 405, which the MCP
    # spec allows).
    webhook.async_register(
        hass,
        DOMAIN,
        "Garmin MCP",
        webhook_id,
        handle,
        local_only=False,
        allowed_methods=["POST"],
    )
    entry.async_on_unload(lambda: webhook.async_unregister(hass, webhook_id))

    path = webhook.async_generate_path(webhook_id)
    remote = _remote_url(hass)
    if remote:
        message = (
            "Add this address in Claude as a custom connector "
            "(Settings > Connectors > Add custom connector):\n\n"
            f"`{remote}{path}`\n\n"
            "Treat it like a password: anyone with it can use your Garmin account."
        )
    else:
        message = (
            "Nabu Casa remote access is not active, so no internet address is "
            f"available. Local path: `{path}`"
        )
    persistent_notification.async_create(
        hass, message, title="Garmin MCP connector", notification_id=NOTIFICATION_ID
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True
