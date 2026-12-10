# CLAUDE.md — Atelier GoodBarber (Hackathon GoodBarber 2026)

Ce projet est développé en collaboration entre **Claude Code** et **Gemini (Antigravity)**.

## Règles obligatoires à chaque session
1. **Lis [`PROJECT_SYNC.md`](./PROJECT_SYNC.md) en premier** avant toute modification : il contient l'architecture active, les décisions UX/produit, les contraintes API live (Gemini & GoodBarber Builder API v1), les fichiers V1 obsolètes à ne pas éditer, et les prochaines priorités.
2. **Ne jamais écrire ni committer de clés API** dans le code ou les fichiers `.md` (elles sont uniquement dans `.env`, exclu par `.gitignore`).
3. **Garde les types JSON/SSE strictement alignés en `snake_case`** entre `backend/app/schemas/` + `backend/app/main.py` et `frontend/src/types/studio.ts` + `frontend/src/lib/api.ts`.
4. **Mets à jour `PROJECT_SYNC.md` en fin de session** (cases `[x]`/`[ ]` + une ligne datée dans le Journal de bord) et vérifie `cd backend && uv run pytest -v` / `cd frontend && npm run lint && npm run build`.
