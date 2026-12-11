"""Adresse, téléphone, horaires, avis : Google Places (si clé) sinon OpenStreetMap."""
import httpx
from llm import GOOGLE_PLACES_API_KEY, USER_AGENT

FIELDS = ",".join([
    "places.id", "places.displayName", "places.formattedAddress", "places.nationalPhoneNumber",
    "places.websiteUri", "places.googleMapsUri", "places.rating", "places.userRatingCount",
    "places.regularOpeningHours.weekdayDescriptions", "places.reviews", "places.location",
])


async def _google(query: str, lang: str = "fr", limit: int = 3) -> dict:
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.post(
            "https://places.googleapis.com/v1/places:searchText",
            headers={"X-Goog-Api-Key": GOOGLE_PLACES_API_KEY, "X-Goog-FieldMask": FIELDS,
                     "Content-Type": "application/json"},
            json={"textQuery": query, "languageCode": lang, "maxResultCount": max(1, min(int(limit), 20))},
        )
    r.raise_for_status()
    print("paid_call api=google_places_text_search_with_reviews", flush=True)  # basis of the measured cost per research run
    out = []
    for p in r.json().get("places", []):
        reviews = [{"author": (rv.get("authorAttribution") or {}).get("displayName"),
                    "rating": rv.get("rating"),
                    "text": ((rv.get("text") or {}).get("text") or "")[:400],
                    "source": "Google"} for rv in (p.get("reviews") or [])[:5]]
        out.append({
            "name": (p.get("displayName") or {}).get("text"), "address": p.get("formattedAddress"),
            "phone": p.get("nationalPhoneNumber"), "website": p.get("websiteUri"),
            "maps_url": p.get("googleMapsUri"), "rating": p.get("rating"),
            "rating_count": p.get("userRatingCount"),
            "opening_hours": (p.get("regularOpeningHours") or {}).get("weekdayDescriptions"),
            "reviews": reviews,
            "latitude": (p.get("location") or {}).get("latitude"),
            "longitude": (p.get("location") or {}).get("longitude"),
        })
    return {"source": "google_places", "places": out}


async def _osm(query: str, limit: int = 3) -> dict:
    async with httpx.AsyncClient(timeout=25, headers={"User-Agent": USER_AGENT}) as client:
        r = await client.get("https://nominatim.openstreetmap.org/search", params={
            "q": query, "format": "jsonv2", "addressdetails": 1, "extratags": 1, "limit": max(1, min(int(limit), 20))})
    r.raise_for_status()
    out = []
    for p in r.json():
        tags = p.get("extratags") or {}
        out.append({
            "name": p.get("name") or p.get("display_name", "").split(",")[0],
            "address": p.get("display_name"),
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "website": tags.get("website") or tags.get("contact:website"),
            "email": tags.get("email") or tags.get("contact:email"),
            "opening_hours": tags.get("opening_hours"),
            "maps_url": f"https://www.openstreetmap.org/{p.get('osm_type')}/{p.get('osm_id')}",
            "latitude": p.get("lat"), "longitude": p.get("lon"),
        })
    return {"source": "openstreetmap", "places": out}


async def places_lookup(query: str, language: str = "fr", limit: int = 3) -> dict:
    import re
    language = language if re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2})?", language or "") else "fr"
    try:
        if GOOGLE_PLACES_API_KEY:
            return await _google(query, language, limit)
        return await _osm(query, limit)
    except Exception as e:  # noqa: BLE001
        if GOOGLE_PLACES_API_KEY:
            try:
                return await _osm(query, limit)
            except Exception:  # noqa: BLE001
                pass
        return {"error": f"Recherche de lieu impossible : {str(e)[:200]}"}
