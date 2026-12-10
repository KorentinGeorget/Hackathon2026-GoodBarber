"""GoodBarber MCP v2 client (https://mcp.goodbarber.dev/v2/{webzine_id}/mcp).

The server only accepts OAuth 2.1 tokens (authorization code + PKCE, dynamic client
registration). The one-time browser sign-in is done by `scripts/gb_mcp_login.py`; the
client info and tokens are kept in backend/.mcp/goodbarber_mcp.json (git-ignored).

Why we handle refresh proactively here:
- The `mcp` Python SDK's `OAuthClientProvider._initialize()` reloads tokens from disk
  without restoring `token_expiry_time`, so `is_token_valid()` falsely returns True on an
  expired 1h access token, skips `_refresh_token()`, hits HTTP 401, and jumps directly
  into the browser authorization code flow (raising `OAuthFlowError: No callback handler`).
- Furthermore, GoodBarber's app-scoped token endpoint is
  `https://mcp.goodbarber.dev/v2/{webzine_id}/token` (not `/token` at root).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.auth import AuthorizationCodeResult, OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken

try:
    from mcp.client.auth.exceptions import OAuthFlowError
except Exception:  # pragma: no cover - fallback if SDK path changes
    OAuthFlowError = RuntimeError  # type: ignore[misc,assignment]

logger = logging.getLogger("atelier.goodbarber_mcp")

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
LEGACY_TOKEN_FILE = _BACKEND_ROOT / ".goodbarber_mcp.json"
TOKEN_FILE = Path(
    os.environ.get("GOODBARBER_MCP_TOKEN_FILE")
    or str(_BACKEND_ROOT / ".mcp" / "goodbarber_mcp.json")
)
REDIRECT_URI = "http://127.0.0.1:8765/callback"
_REFRESH_LOCK = asyncio.Lock()


class McpNotConnectedError(RuntimeError):
    """Raised when no stored GoodBarber sign-in exists or refresh token is invalid."""


def mcp_url(webzine_id: str) -> str:
    return f"https://mcp.goodbarber.dev/v2/{webzine_id}/mcp"


def _active_token_path() -> Path | None:
    for path in (TOKEN_FILE, LEGACY_TOKEN_FILE):
        if path.is_file():
            return path
    return None


def _read_token_file() -> dict:
    for path in (TOKEN_FILE, LEGACY_TOKEN_FILE):
        try:
            if path.is_file():
                data = json.loads(path.read_text())
                if isinstance(data, dict) and data:
                    return data
        except (OSError, ValueError):
            continue
    return {}


def _write_token_data(data: dict) -> None:
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOKEN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.chmod(0o600)
    os.replace(tmp, TOKEN_FILE)


def is_connected() -> bool:
    return bool(_read_token_file().get("tokens"))


class FileTokenStorage(TokenStorage):
    def _read(self) -> dict:
        return _read_token_file()

    def _write(self, key: str, value: dict, *, extra: dict | None = None) -> None:
        data = self._read()
        data[key] = value
        if extra:
            data.update(extra)
        _write_token_data(data)

    async def get_tokens(self) -> OAuthToken | None:
        raw = self._read().get("tokens")
        return OAuthToken.model_validate(raw) if raw else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._write(
            "tokens",
            tokens.model_dump(mode="json", exclude_none=True),
            extra={"token_obtained_at": time.time()},
        )

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        raw = self._read().get("client_info")
        return OAuthClientInformationFull.model_validate(raw) if raw else None

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self._write("client_info", client_info.model_dump(mode="json", exclude_none=True))


def _unwrap_oauth_flow_error(exc: BaseException) -> bool:
    if isinstance(exc, BaseExceptionGroup):
        return any(_unwrap_oauth_flow_error(sub) for sub in exc.exceptions)
    if isinstance(exc, OAuthFlowError):
        return True
    name = type(exc).__name__
    msg = str(exc)
    return "OAuthFlowError" in name or "No callback handler provided" in msg


async def _resolve_token_endpoint(webzine_id: str, client_info: dict) -> str:
    issuer = str(client_info.get("issuer") or "").strip().rstrip("/")
    default_endpoint = f"{issuer}/token" if issuer else f"https://mcp.goodbarber.dev/v2/{webzine_id}/token"
    meta_url = f"https://mcp.goodbarber.dev/v2/{webzine_id}/.well-known/oauth-authorization-server"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(meta_url)
            if resp.status_code == 200:
                payload = resp.json()
                ep = str(payload.get("token_endpoint") or "").strip()
                if ep:
                    return ep
    except Exception:
        pass
    return default_endpoint


async def ensure_fresh_tokens(webzine_id: str, force: bool = False) -> bool:
    """Proactively refresh the stored GoodBarber OAuth access token when expired or expiring."""
    async with _REFRESH_LOCK:
        data = _read_token_file()
        tokens = data.get("tokens") if isinstance(data.get("tokens"), dict) else None
        client_info = data.get("client_info") if isinstance(data.get("client_info"), dict) else None
        if not tokens or not client_info:
            return False

        refresh_token = str(tokens.get("refresh_token") or "").strip()
        client_id = str(client_info.get("client_id") or "").strip()
        if not refresh_token or not client_id:
            return False

        obtained_at = data.get("token_obtained_at")
        if not isinstance(obtained_at, (int, float)):
            active = _active_token_path()
            obtained_at = active.stat().st_mtime if active else 0.0

        expires_in = int(tokens.get("expires_in") or 3600)
        safe_window = max(60, expires_in - 180)
        if not force and time.time() < float(obtained_at) + safe_window:
            return True

        token_endpoint = await _resolve_token_endpoint(webzine_id, client_info)
        form = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "resource": mcp_url(webzine_id),
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    token_endpoint,
                    data=form,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
        except Exception as exc:
            logger.warning("GoodBarber MCP token refresh network error: %s", type(exc).__name__)
            return False

        if resp.status_code != 200:
            logger.warning("GoodBarber MCP token refresh failed with HTTP %s", resp.status_code)
            return False

        try:
            new_data = resp.json()
        except ValueError:
            return False

        if not isinstance(new_data, dict) or not new_data.get("access_token"):
            return False

        merged = dict(new_data)
        merged["refresh_token"] = new_data.get("refresh_token") or refresh_token
        if not merged.get("scope") and tokens.get("scope"):
            merged["scope"] = tokens["scope"]
        if not merged.get("token_type"):
            merged["token_type"] = tokens.get("token_type") or "Bearer"

        await FileTokenStorage().set_tokens(OAuthToken.model_validate(merged))
        logger.info("GoodBarber MCP access token refreshed silently")
        return True


async def _no_interaction(_url: str) -> None:
    raise McpNotConnectedError(
        "Connexion GoodBarber MCP absente ou expirée : lancez "
        "`docker compose run --rm -p 8765:8765 backend uv run python scripts/gb_mcp_login.py` "
        "(ou `cd backend && uv run python scripts/gb_mcp_login.py`)."
    )


def _build_auth(
    webzine_id: str,
    redirect_handler: Callable[[str], Awaitable[None]] | None,
    callback_handler: Callable[[], Awaitable[AuthorizationCodeResult]] | None,
) -> OAuthClientProvider:
    return OAuthClientProvider(
        server_url=mcp_url(webzine_id),
        client_metadata=OAuthClientMetadata(
            client_name="Studio GoodBarber (hackathon)",
            redirect_uris=[REDIRECT_URI],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            token_endpoint_auth_method="none",
            scope="myapp:read myapp:write",
        ),
        storage=FileTokenStorage(),
        redirect_handler=redirect_handler or _no_interaction,
        callback_handler=callback_handler,
    )


@asynccontextmanager
async def open_mcp_session(
    webzine_id: str,
    redirect_handler: Callable[[str], Awaitable[None]] | None = None,
    callback_handler: Callable[[], Awaitable[AuthorizationCodeResult]] | None = None,
) -> AsyncIterator[ClientSession]:
    """Initialized MCP session with automatic silent token refresh in server mode."""
    if callback_handler is not None:
        auth = _build_auth(webzine_id, redirect_handler, callback_handler)
        async with create_mcp_http_client(auth=auth) as http_client:
            async with streamable_http_client(mcp_url(webzine_id), http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
        return

    if not is_connected():
        await _no_interaction("")

    await ensure_fresh_tokens(webzine_id, force=False)

    async def _connect_with_stack() -> tuple[AsyncExitStack, ClientSession]:
        stack = AsyncExitStack()
        try:
            auth = _build_auth(webzine_id, redirect_handler, None)
            http_client = await stack.enter_async_context(create_mcp_http_client(auth=auth))
            read, write = await stack.enter_async_context(
                streamable_http_client(mcp_url(webzine_id), http_client=http_client)
            )
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            return stack, session
        except BaseException:
            await stack.aclose()
            raise

    try:
        stack, session = await _connect_with_stack()
    except BaseException as exc:
        if not _unwrap_oauth_flow_error(exc):
            raise
        refreshed = await ensure_fresh_tokens(webzine_id, force=True)
        if not refreshed:
            raise McpNotConnectedError(
                "Session GoodBarber MCP expirée (le jeton de renouvellement n'est plus accepté). "
                "Reconnectez GoodBarber avec : "
                "`docker compose run --rm -p 8765:8765 backend uv run python scripts/gb_mcp_login.py`."
            ) from exc
        stack, session = await _connect_with_stack()

    try:
        yield session
    finally:
        await stack.aclose()
