# Garmin MCP for Home Assistant

Home Assistant add-on that runs [Taxuspt/garmin_mcp](https://github.com/Taxuspt/garmin_mcp)
and exposes it to Claude (claude.ai web and mobile) as a custom MCP connector through
Nabu Casa remote access, without Cloudflare or your own domain.

- **Add-on `garmin_mcp`**: runs the MCP server (streamable HTTP, stateless) on an
  internal port, protected by an internal bearer token. Garmin credentials live only
  in the add-on options; tokens in the add-on's private `/data`.
- **Integration `garmin_mcp_proxy`**: installed into `/config/custom_components` by the
  add-on. Registers one Home Assistant webhook with a random 64-hex id and forwards
  POST requests to the add-on. Connector URL:
  `https://<your-id>.ui.nabu.casa/api/webhook/garmin_mcp_<secret>`.

Install: add this repository URL in **Settings → Add-ons → Add-on Store → ⋮ → Repositories**.
Full step-by-step guide (Slovak): [garmin_mcp/DOCS.md](garmin_mcp/DOCS.md).

Garmin access is unofficial (python-garminconnect). No secrets are stored in this repository.
