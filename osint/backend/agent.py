"""Boucle d'agent : l'IA décide, ton programme exécute les outils, jusqu'à la fiche finale."""
import asyncio, json
from openai import RateLimitError
from pydantic import ValidationError
from llm import agent_client, AGENT_MODEL
from schema import BrandKit, SourceImage, reset_server_fields
from branding import enrich_branding
from inspiration import build_inspiration
from news_search import enrich_news
from client_research import research_client
from tools.registry import TOOLS, run_tool, to_text

MAX_STEPS = 22

SYSTEM_PROMPT = """Tu es un agent qui collecte les informations PUBLIQUES et MARKETING d'une entreprise ou d'un professionnel,
pour préparer un site vitrine ou des supports de communication. Pas d'infos administratives (SIRET, bilans, DNS...).

Méthode :
1. Analyse la demande (texte libre et/ou informations lues sur une image) : nom, ville, URL, @pseudo, personne ou entreprise ?
2. Si une URL est connue -> scrape_page. Sinon search_web ("nom ville site officiel"), puis scrape_page sur le site officiel
   (accueil, puis pages « à propos », « services », « contact » si elles existent dans les liens).
3. places_lookup (nom + ville) pour adresse, téléphone, horaires, avis.
4. Cherche les réseaux sociaux (liens trouvés sur le site + search_web). Pour les vidéos YouTube trouvées -> video_info.
5. Quelques photos pertinentes (site, og_image) -> describe_photos (max 6).
5b. Avis : places_lookup donne au plus 5 avis ; cherche aussi « avis <nom> <ville> » (search_web) et lis les pages d'avis ou de témoignages
   publiques (site officiel, annuaires d'avis, réseaux) pour reprendre un maximum d'avis RÉELS, VERBATIM (reviews : author, rating, text, source, date, url).
5c. Complète, toujours avec des sources : audience (cibles, zone d'intervention, langues), offers (offres et tarifs PUBLICS tels qu'écrits),
   portfolio (réalisations, produits phares, projets, événements, menus, programmes... selon l'activité : pâtisserie, mairie, association, artisan...),
   news (search_web category "news" et recherche web dans la presse LOCALE ; l'application complète ensuite : ARTICLES qui parlent réellement de l'entreprise, avec titre, url, source, date ; saisonnalité et
   événements UNIQUEMENT s'ils sont écrits dans une source), visual_style (style des photos et ambiance, d'après les photos décrites et le site).
6. Recoupe les sources ; en cas de contradiction (téléphone, adresse...), note-la dans meta.conflicts.
7. Termine OBLIGATOIREMENT par submit_brandkit.

Règles strictes :
- N'invente rien. Si une information est introuvable : null ou liste vide.
- Les informations lues sur une image sont des INDICES à vérifier (une lecture peut contenir une erreur) :
  confirme téléphone, e-mail et site avec au moins une source web avant de les considérer comme sûrs.
- Si plusieurs entreprises peuvent correspondre, choisis celle qui recoupe le plus d'indices et explique-le dans meta.notes.
- Pour une personne physique, reste sur ses informations professionnelles publiques.
- branding.logo_url : uniquement une vraie image de LOGO trouvée en ligne (ni photo, ni bannière, ni favicon : le favicon va dans favicon_url).
  Si tu n'en trouves pas, laisse null : le logo de la photo sera nettoyé et vectorisé automatiquement.
- contact.website : le site OFFICIEL de l'entreprise (pas Facebook, Instagram, annuaire...), sinon null.
- La charte graphique (couleurs, polices) est calculée automatiquement après ta réponse : ne cherche pas les couleurs.
- Remplis meta.sources avec les URLs réellement utilisées, et meta.confidence entre 0 et 1.
- identity.aliases : note les autres noms de l'entreprise (enseigne, groupe, ancien nom) : ils servent à retrouver articles et profils.
- Adapte la langue de recherche (paramètre language des outils) et le contexte au PAYS de l'entreprise : elle n'est pas forcément française.
- Réponds en français. Sois économe : pas d'appels d'outils inutiles ni répétés."""


def build_user_message(text: str, image_facts: dict | None) -> str:
    parts = []
    if text.strip():
        parts.append(f"Demande de l'utilisateur :\n{text.strip()}")
    if image_facts:
        compact = {k: v for k, v in image_facts.items() if v not in (None, [], "") and k != "logo_bbox"}
        parts.append("Informations lues sur l'image envoyée (à vérifier) :\n" + json.dumps(compact, ensure_ascii=False))
    return "\n\n".join(parts) or "Aucune information fournie."


def _finalize(args: dict, image_facts: dict | None) -> BrandKit:
    kit = BrandKit.model_validate(args)
    reset_server_fields(kit)  # logo vectorisé et charte graphique : calculés par l'application, jamais par l'IA
    if image_facts:  # on injecte ce que l'outil d'image a réellement lu (pas ce que l'IA en a retenu)
        kit.source_image = SourceImage(
            raw_text=image_facts.get("raw_text"),
            logo_local_path=image_facts.get("logo_local_path"),
            logo_description=image_facts.get("logo_description"))
    return kit


async def _chat(messages, force_submit=False):
    kwargs = dict(model=AGENT_MODEL, messages=messages, tools=TOOLS, temperature=0.2)
    kwargs["tool_choice"] = ({"type": "function", "function": {"name": "submit_brandkit"}}
                             if force_submit else "auto")
    return await agent_client.chat.completions.create(**kwargs)


async def run_agent(user_text: str, image_facts: dict | None, emit) -> BrandKit | None:
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_message(user_text, image_facts)}]
    repairs, nudges, force = 0, 0, False
    for step in range(MAX_STEPS + 1):
        force = step >= MAX_STEPS
        if force:
            await emit({"type": "info", "msg": "Limite d'étapes atteinte : je finalise avec ce que j'ai trouvé."})
        try:
            resp = await _chat(messages, force_submit=force)
        except RateLimitError:
            await emit({"type": "info", "msg": "Quota de l'IA atteint : nouvelle tentative dans 25 s…"})
            await asyncio.sleep(25)
            continue
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if msg.content and msg.content.strip():
            await emit({"type": "thinking", "text": msg.content.strip()[:400]})

        if not msg.tool_calls:
            nudges += 1
            if nudges > 3:
                break
            messages.append({"role": "user", "content": "Continue avec les outils, ou appelle submit_brandkit si tu as terminé."})
            continue

        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if name == "submit_brandkit":
                try:
                    kit = _finalize(args, image_facts)
                    try:
                        await enrich_branding(kit, image_facts, emit)
                    except Exception as e:  # noqa: BLE001 - jamais bloquant : on livre la fiche quoi qu'il arrive
                        await emit({"type": "info", "msg": f"Logo / charte graphique non calculés : {type(e).__name__}: {str(e)[:150]}"})
                    try:
                        await build_inspiration(kit, emit)
                    except Exception as e:  # noqa: BLE001 - section facultative
                        await emit({"type": "info", "msg": f"Inspiration non calculée : {type(e).__name__}: {str(e)[:300]}"})
                    await research_client(kit, emit)
                    await enrich_news(kit, emit)
                    await emit({"type": "final", "data": kit.model_dump()})
                    return kit
                except ValidationError as e:
                    repairs += 1
                    if repairs > 2:
                        await emit({"type": "error", "msg": "L'IA n'a pas produit un JSON valide après plusieurs essais."})
                        return None
                    result_text = f"JSON invalide, corrige et renvoie submit_brandkit : {e.errors()[:5]}"
            else:
                await emit({"type": "tool_call", "tool": name, "args": args})
                result = await run_tool(name, args)
                result_text = to_text(result)
                await emit({"type": "tool_result", "tool": name,
                            "summary": ("Erreur : " + str(result["error"])[:160]) if "error" in result
                            else f"{len(result_text)} caractères reçus"})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result_text})
    await emit({"type": "error", "msg": "L'agent n'a pas pu finaliser la fiche."})
    return None
