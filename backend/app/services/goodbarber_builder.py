from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx

from app.schemas.app_blueprint import AppBlueprint, GoodBarberOperation
from app.schemas.osint import GoodBarberHost, SeasonMode


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def fetch_app_identity(
    host: str, webzine_id: str | None, api_key: str
) -> tuple[str | None, str | None]:
    """Title and family ("classic"/"commerce") of the app the key manages, or (None, None)."""
    if not (webzine_id and api_key):
        return None, None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://{host}/myappapi/v1/apps",
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            )
        for app_info in resp.json().get("apps", []):
            if str(app_info.get("webzine_id")) == str(webzine_id):
                return app_info.get("title"), app_info.get("family")
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    return None, None


class GoodBarberBuilderClient:
    """
    Client for GoodBarber Builder API v1:
    - Base URL: https://{host}/myappapi/v1/apps/{webzine_id}
    - Auth: Authorization: Bearer <api_key>
    - follow_redirects=False (mandatory so Authorization header is never stripped)
    - App-level functions: POST .../app/functions/{functionId} (doc "post/app/functions/{functionId}")
    - Unique Idempotency-Key: uuid4() per POST
    - Body: {"options": {...}}
    - Captures journal_id for POST .../journal/{journal_id}/undo
    - Handles 429 (Retry-After) and 403 wrong_api_host
    - Full Dry-Run mode when keys are absent or dry_run=True
    """

    def __init__(
        self,
        host: GoodBarberHost = "classic.goodbarber.dev",
        webzine_id: str | None = None,
        api_key: str | None = None,
        dry_run: bool = True,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.host = host
        self.webzine_id = (webzine_id or "").strip() or None
        self.api_key = (api_key or "").strip() or None
        self.dry_run = dry_run or not (self.webzine_id and self.api_key)
        self._transport = transport

    @property
    def base_url(self) -> str:
        wid = self.webzine_id or "dryrun_webzine"
        return f"https://{self.host}/myappapi/v1/apps/{wid}"

    def _headers(self, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key or 'dry-run-token'}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    async def execute_function(
        self,
        function_id: str,
        label: str,
        options: dict[str, Any],
        max_retries: int = 1,
    ) -> GoodBarberOperation:
        op_id = f"op_{uuid4().hex[:10]}"
        idempotency_key = str(uuid4())
        now = _now_iso()

        if self.dry_run:
            return GoodBarberOperation(
                operation_id=op_id,
                function_id=function_id,
                label=label,
                status="completed",
                dry_run=True,
                journal_id=f"jrn_dry_{uuid4().hex[:8]}",
                idempotency_key=idempotency_key,
                timestamp=now,
                http_status=200,
                detail=f"[Dry-Run] POST {self.base_url}/app/functions/{function_id} simulé avec succès.",
            )

        # All functions used here are global (entity_kind "global"); POST .../functions/{id} returns 404 not_found.
        url = f"{self.base_url}/app/functions/{function_id}"
        payload = {"options": options}

        async with httpx.AsyncClient(
            follow_redirects=False,
            timeout=15.0,
            transport=self._transport,
        ) as client:
            for attempt in range(max_retries + 1):
                resp = await client.post(
                    url,
                    json=payload,
                    headers=self._headers(idempotency_key=idempotency_key),
                )

                if resp.status_code == 429 and attempt < max_retries:
                    retry_after = resp.headers.get("Retry-After", "0")
                    try:
                        delay = min(float(retry_after), 2.0)
                    except ValueError:
                        delay = 0.2
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue

                if resp.status_code == 403:
                    body_text = resp.text
                    is_wrong_host = "wrong_api_host" in body_text.lower()
                    detail = (
                        f"403 wrong_api_host sur {self.host} : basculez entre classic.goodbarber.dev et commerce.goodbarber.dev."
                        if is_wrong_host
                        else f"403 Forbidden sur {self.host} : vérifiez votre clé Bearer GoodBarber."
                    )
                    return GoodBarberOperation(
                        operation_id=op_id,
                        function_id=function_id,
                        label=label,
                        status="failed",
                        dry_run=False,
                        journal_id="",
                        idempotency_key=idempotency_key,
                        timestamp=now,
                        http_status=403,
                        detail=detail,
                    )

                if 200 <= resp.status_code < 300:
                    data = resp.json() if resp.content else {}
                    journal_id = str(
                        data.get("journal_id")
                        or data.get("journalId")
                        or data.get("step_id")
                        or (data.get("journal") or {}).get("id")
                        or (data.get("step") or {}).get("id")
                        or f"jrn_{uuid4().hex[:8]}"
                    )
                    return GoodBarberOperation(
                        operation_id=op_id,
                        function_id=function_id,
                        label=label,
                        status="completed",
                        dry_run=False,
                        journal_id=journal_id,
                        idempotency_key=idempotency_key,
                        timestamp=now,
                        http_status=resp.status_code,
                        detail=f"Exécuté sur {self.host} (journal_id={journal_id}).",
                    )

                return GoodBarberOperation(
                    operation_id=op_id,
                    function_id=function_id,
                    label=label,
                    status="failed",
                    dry_run=False,
                    journal_id="",
                    idempotency_key=idempotency_key,
                    timestamp=now,
                    http_status=resp.status_code,
                    detail=f"Erreur HTTP {resp.status_code}: {resp.text[:200]}",
                )

        return GoodBarberOperation(
            operation_id=op_id,
            function_id=function_id,
            label=label,
            status="failed",
            dry_run=False,
            journal_id="",
            idempotency_key=idempotency_key,
            timestamp=now,
            http_status=429,
            detail="429 Too Many Requests après nouvelle tentative.",
        )

    async def undo_journal(self, journal_id: str) -> GoodBarberOperation:
        op_id = f"undo_{uuid4().hex[:10]}"
        idempotency_key = str(uuid4())
        now = _now_iso()

        if self.dry_run:
            return GoodBarberOperation(
                operation_id=op_id,
                function_id="journal.undo",
                label=f"Annulation ({journal_id})",
                status="undone",
                dry_run=True,
                journal_id=journal_id,
                idempotency_key=idempotency_key,
                timestamp=now,
                http_status=200,
                detail=f"[Dry-Run] POST {self.base_url}/journal/{journal_id}/undo simulé.",
            )

        url = f"{self.base_url}/journal/{journal_id}/undo"
        async with httpx.AsyncClient(
            follow_redirects=False,
            timeout=15.0,
            transport=self._transport,
        ) as client:
            resp = await client.post(
                url,
                json={},
                headers=self._headers(idempotency_key=idempotency_key),
            )
            ok = 200 <= resp.status_code < 300
            return GoodBarberOperation(
                operation_id=op_id,
                function_id="journal.undo",
                label=f"Annulation ({journal_id})",
                status="undone" if ok else "failed",
                dry_run=False,
                journal_id=journal_id,
                idempotency_key=idempotency_key,
                timestamp=now,
                http_status=resp.status_code,
                detail="Opération annulée dans GoodBarber." if ok else f"Erreur undo HTTP {resp.status_code}: {resp.text[:200]}",
            )

    @staticmethod
    def map_section_type(goodbarber_type: str) -> str:
        mapping = {
            "articles": "GBModuleTypeArticle",
            "map": "GBModuleTypeMaps",
            "calendar": "GBModuleTypeAgenda",
            "contact": "GBModuleTypeContact",
            "photos": "GBModuleTypePhoto",
            "form": "GBModuleTypeForm",
        }
        # shortcut: loyalty/click&collect need a paid extension or a source, so they land as Article sections.
        return mapping.get(goodbarber_type, "GBModuleTypeArticle")

    async def deploy_blueprint(
        self,
        blueprint: AppBlueprint,
        palette_id: str | None = None,
        season: SeasonMode = "high",
    ) -> list[GoodBarberOperation]:
        chosen_palette = next(
            (p for p in blueprint.palettes if p.id == (palette_id or blueprint.selected_palette_id)),
            blueprint.palettes[0],
        )
        operations: list[GoodBarberOperation] = []

        # 1. Create and apply 6-color WCAG palette (colors.create_palette)
        op_theme = await self.execute_function(
            function_id="colors.create_palette",
            label=f"Application de la charte « {chosen_palette.name} » (WCAG {chosen_palette.wcag_level})",
            options={
                "palette.name": chosen_palette.name[:30],
                "palette.apply": True,
                "header.background_color": chosen_palette.primary,
                "header.title_color": "#FFFFFF",
                "main.color_1": chosen_palette.primary,
                "main.color_2": chosen_palette.primary_dark,
                "main.color_3": chosen_palette.accent,
                "main.color_4": chosen_palette.text_primary,
                "app.background_color": chosen_palette.background,
                "menu.background_color": chosen_palette.surface,
                "menu.enabled_color": chosen_palette.primary,
                "menu.disabled_color": "#59677E",
                "buttons.level1_background_color": chosen_palette.primary,
                "buttons.level1_text_color": "#FFFFFF",
                "buttons.level2_background_color": chosen_palette.primary_dark,
                "buttons.level2_text_color": "#FFFFFF",
            },
        )
        operations.append(op_theme)

        # 2. Create sections (content.add_section with GBModuleType*)
        for sec in blueprint.sections:
            gb_type = self.map_section_type(sec.goodbarber_type)
            op_sec = await self.execute_function(
                function_id="content.add_section",
                label=f"Création rubrique « {sec.title} » ({gb_type})",
                options={
                    "type": gb_type,
                    "title": sec.title[:32],
                    "published": True,
                },
            )
            operations.append(op_sec)

        # 3. Deploy Custom Code Section via content.add_section
        op_custom = await self.execute_function(
            function_id="content.add_section",
            label=f"Rubrique du module « {blueprint.custom_code_title} » (Article, code à coller dans le back-office)",
            options={
                "type": "GBModuleTypeArticle",
                "title": blueprint.custom_code_title[:32],
                "published": True,
            },
        )
        operations.append(op_custom)

        return operations
