"""Start-up script for the Garmin MCP Home Assistant add-on.

1. Creates (once) a secret webhook id and an internal bearer token.
2. Installs/updates the small `garmin_mcp_proxy` integration into
   /config/custom_components so Home Assistant can forward the webhook
   (reachable through Nabu Casa) to this add-on.
3. Signs in to Garmin Connect once (MFA code via the add-on's stdin) and keeps
   the tokens in /data, which is private to this add-on.
4. Runs garmin_mcp over streamable HTTP on port 8000 (internal network only).
"""

import filecmp
import json
import os
import secrets
import shutil
import socket
import sys
import time

DATA = "/data"
OPTIONS_FILE = f"{DATA}/options.json"
SECRETS_FILE = f"{DATA}/secrets.json"
TOKEN_DIR = f"{DATA}/garminconnect"
TOKEN_B64 = f"{DATA}/garminconnect_base64"
INTEGRATION_SRC = "/opt/integration/garmin_mcp_proxy"
HA_CONFIG = "/homeassistant"
INTEGRATION_DST = f"{HA_CONFIG}/custom_components/garmin_mcp_proxy"
PORT = 8000


def log(msg: str) -> None:
    print(f"[garmin-mcp] {msg}", flush=True)


def wait_forever(reason: str) -> None:
    """Stop here without crash-looping (repeated Garmin logins get rate-limited)."""
    log(reason)
    log("Fix the problem, then restart the add-on.")
    while True:
        time.sleep(3600)


def load_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_private_json(path: str, data) -> None:
    tmp = f"{path}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def ensure_secrets() -> dict:
    data = load_json(SECRETS_FILE, {})
    changed = False
    if not data.get("webhook_id"):
        data["webhook_id"] = "garmin_mcp_" + secrets.token_hex(32)
        changed = True
    if not data.get("internal_token"):
        data["internal_token"] = secrets.token_urlsafe(32)
        changed = True
    if changed:
        write_private_json(SECRETS_FILE, data)
        log("Generated a new secret webhook address and internal token.")
    return data


def install_integration(sec: dict) -> None:
    if not os.path.isdir(HA_CONFIG):
        wait_forever("Home Assistant config folder is not mapped into the add-on.")

    needs_restart = not os.path.isdir(INTEGRATION_DST)
    os.makedirs(INTEGRATION_DST, exist_ok=True)
    for root, _dirs, files in os.walk(INTEGRATION_SRC):
        rel = os.path.relpath(root, INTEGRATION_SRC)
        dst_dir = os.path.normpath(os.path.join(INTEGRATION_DST, rel))
        os.makedirs(dst_dir, exist_ok=True)
        for name in files:
            src = os.path.join(root, name)
            dst = os.path.join(dst_dir, name)
            if not os.path.exists(dst) or not filecmp.cmp(src, dst, shallow=False):
                shutil.copy2(src, dst)
                needs_restart = True

    settings_path = os.path.join(INTEGRATION_DST, "settings.json")
    settings = {
        "webhook_id": sec["webhook_id"],
        "internal_token": sec["internal_token"],
        "upstream": f"http://{socket.gethostname()}:{PORT}/mcp",
    }
    if load_json(settings_path, None) != settings:
        write_private_json(settings_path, settings)
        needs_restart = True

    if needs_restart:
        log("=" * 60)
        log("The 'Garmin MCP Proxy' integration was installed or updated.")
        log("RESTART Home Assistant (Settings > System > Restart) and then add")
        log("the integration: Settings > Devices & services > Add integration >")
        log("'Garmin MCP Proxy'. The connector URL appears as a notification.")
        log("=" * 60)
    else:
        log("Garmin MCP Proxy integration is up to date.")


def read_mfa_code() -> str:
    log("=" * 60)
    log("Garmin asks for a verification (MFA) code. Check your e-mail/phone.")
    log("Send it to this add-on: Developer tools > Actions > 'hassio.addon_stdin'")
    log("with data:  addon: <this add-on's slug>   input: \"123456\"")
    log("(The slug is shown in this add-on's URL, it ends with _garmin_mcp.)")
    log("=" * 60)
    while True:
        line = sys.stdin.readline()
        if line == "":  # stdin not attached yet / EOF
            time.sleep(2)
            continue
        code = line.strip().strip('"').strip("'")
        if code:
            log("MFA code received, finishing sign-in...")
            return code


def sign_in(opts: dict) -> None:
    from garmin_mcp import auth_cli
    from garmin_mcp.token_utils import token_exists, validate_tokens

    is_cn = bool(opts.get("garmin_china"))
    if token_exists(TOKEN_DIR):
        ok, err = validate_tokens(TOKEN_DIR, is_cn=is_cn)
        if ok:
            log("Saved Garmin tokens are valid.")
            return
        log(f"Saved Garmin tokens are no longer valid ({err}); signing in again.")

    log("Signing in to Garmin Connect...")
    auth_cli.get_mfa = read_mfa_code  # MFA comes from the add-on's stdin
    if not auth_cli.authenticate(TOKEN_DIR, TOKEN_B64, force_reauth=True, is_cn=is_cn):
        wait_forever("Garmin sign-in failed (check e-mail/password in the add-on settings).")
    log("Garmin sign-in OK, tokens saved (valid for about 6 months).")


def main() -> None:
    opts = load_json(OPTIONS_FILE, {})
    sec = ensure_secrets()
    install_integration(sec)

    email = (opts.get("garmin_email") or "").strip()
    password = opts.get("garmin_password") or ""
    if not email or not password:
        wait_forever("Fill in 'Garmin e-mail' and 'Garmin password' on the add-on's Configuration tab.")

    os.environ.update(
        {
            "GARMIN_EMAIL": email,
            "GARMIN_PASSWORD": password,
            "GARMIN_IS_CN": "true" if opts.get("garmin_china") else "false",
            "GARMINTOKENS": TOKEN_DIR,
            "GARMINTOKENS_BASE64": TOKEN_B64,
        }
    )
    sign_in(opts)

    os.environ.update(
        {
            "GARMIN_MCP_TRANSPORT": "streamable-http",
            "GARMIN_MCP_HOST": "0.0.0.0",
            "GARMIN_MCP_PORT": str(PORT),
            "GARMIN_MCP_HTTP_TOKEN": sec["internal_token"],
            "GARMIN_MCP_STATELESS_HTTP": "true",
            "GARMIN_TOOL_PROFILE": opts.get("tool_profile") or "all",
        }
    )
    log(f"Starting Garmin MCP server (tool set: {os.environ['GARMIN_TOOL_PROFILE']}).")
    os.execvp("garmin-mcp", ["garmin-mcp"])


if __name__ == "__main__":
    main()
