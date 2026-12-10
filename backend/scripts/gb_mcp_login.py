"""One-time GoodBarber MCP sign-in.

    cd backend && uv run python scripts/gb_mcp_login.py

Opens the GoodBarber sign-in page in your browser, catches the redirect on
127.0.0.1:8765, stores the tokens in backend/.goodbarber_mcp.json (git-ignored),
then lists the MCP tools into backend/.goodbarber_mcp_tools.json.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp.client.auth import AuthorizationCodeResult  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.services.goodbarber_mcp import TOKEN_FILE, open_mcp_session  # noqa: E402

TOOLS_FILE = TOKEN_FILE.with_name(".goodbarber_mcp_tools.json")


def main() -> None:
    webzine_id = get_settings().goodbarber_webzine_id
    if not webzine_id:
        sys.exit("GOODBARBER_WEBZINE_ID manquant dans .env")

    loop = asyncio.new_event_loop()
    result: asyncio.Future[AuthorizationCodeResult] = loop.create_future()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            q = parse_qs(urlparse(self.path).query)
            if "code" in q:
                loop.call_soon_threadsafe(
                    result.set_result,
                    AuthorizationCodeResult(
                        code=q["code"][0],
                        state=q.get("state", [None])[0],
                        iss=q.get("iss", [None])[0],
                    ),
                )
                body = "Connexion GoodBarber réussie. Vous pouvez fermer cet onglet."
            else:
                body = f"Échec de la connexion : {q.get('error', ['inconnu'])[0]}"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_args: object) -> None:
            pass

    server = HTTPServer(("0.0.0.0", 8765), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    async def redirect(url: str) -> None:
        print(f"\nOuvrez ce lien dans votre navigateur pour vous connecter à GoodBarber :\n{url}\n", flush=True)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    async def callback() -> AuthorizationCodeResult:
        return await result

    async def run() -> None:
        async with open_mcp_session(webzine_id, redirect, callback) as session:
            tools = (await session.list_tools()).tools
            TOOLS_FILE.parent.mkdir(parents=True, exist_ok=True)
            TOOLS_FILE.write_text(
                json.dumps([t.model_dump(mode="json", exclude_none=True) for t in tools], indent=2, ensure_ascii=False)
            )
            print(f"Connecté. {len(tools)} outils MCP : {', '.join(t.name for t in tools)}")

    try:
        loop.run_until_complete(run())
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
