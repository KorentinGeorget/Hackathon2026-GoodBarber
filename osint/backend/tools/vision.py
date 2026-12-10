"""Outils d'image : lecture d'une carte de visite / logo, et description rapide de photos."""
import base64, io, json, re, uuid
import httpx
from PIL import Image, ImageOps
from llm import vision_client, VISION_MODEL, UPLOAD_DIR, USER_AGENT
from .logo_locate import auto_locate_logo, crop_box, parse_box
from .logo_vector import prepare

CARD_PROMPT = """Tu analyses une image (carte de visite, flyer, enseigne, logo...).
Réponds UNIQUEMENT avec un objet JSON, sans texte autour, avec ces clés (null ou [] si absent, n'invente RIEN) :
{
 "raw_text": "tout le texte lisible, ligne par ligne",
 "first_name": null, "last_name": null, "job_title": null, "company": null,
 "phones": [], "emails": [], "websites": [], "address": null,
 "social": [{"network": "", "handle_or_url": ""}],
 "logo_description": "description courte du logo (formes, couleurs, texte) ou null s'il n'y a pas de logo",
 "logo_box_2d": null,
 "image_type": "business_card|flyer|storefront|logo|other"
}
logo_box_2d = zone qui entoure le logo (le symbole de la marque, sans le texte de contact) sous la forme
[ymin, xmin, ymax, xmax] avec des coordonnées normalisées de 0 à 1000 (0,0 = coin haut gauche ; 1000,1000 = coin bas droit),
ou null s'il n'y a pas de logo."""

LOCATE_PROMPT = """Localise le LOGO (le symbole ou emblème de la marque, pas les coordonnées ni le texte de contact) dans cette image.{hint}
Réponds UNIQUEMENT en JSON : {{"box_2d": [ymin, xmin, ymax, xmax]}} avec des coordonnées normalisées de 0 à 1000
(0,0 = coin haut gauche ; 1000,1000 = coin bas droit). Si tu ne vois aucun logo : {{"box_2d": null}}."""


def _parse_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


async def _vision_call(content: list, system: str):
    kwargs = dict(model=VISION_MODEL, temperature=0,
                  messages=[{"role": "system", "content": system}, {"role": "user", "content": content}])
    try:
        resp = await vision_client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
    except Exception:  # certains fournisseurs n'acceptent pas response_format
        resp = await vision_client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


def _data_url(img_bytes: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(img_bytes).decode()}"


def _jpeg_for_model(img: Image.Image) -> bytes:
    small = img.copy()
    small.thumbnail((1600, 1600))
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=88)
    return buf.getvalue()


async def _locate_with_ai(img: Image.Image, description: str | None):
    hint = f" Description du logo : {description}." if description else ""
    content = [{"type": "text", "text": "Où est le logo ?"},
               {"type": "image_url", "image_url": {"url": _data_url(_jpeg_for_model(img), "image/jpeg")}}]
    out = _parse_json(await _vision_call(content, LOCATE_PROMPT.format(hint=hint)))
    return parse_box(out.get("box_2d"), "yxyx")


def _logo_crop_ok(crop: Image.Image) -> bool:
    """Le recadrage contient-il bien une forme distincte de son fond (donc vectorisable) ?"""
    try:
        prepare(crop)
        return True
    except Exception:  # noqa: BLE001
        return False


async def analyze_image(image_bytes: bytes, mime: str = "image/jpeg") -> dict:
    # Photo remise à l'endroit (les photos de téléphone portent une rotation cachée), puis réduite pour l'IA
    full = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
    content = [{"type": "text", "text": "Analyse cette image."},
               {"type": "image_url", "image_url": {"url": _data_url(_jpeg_for_model(full), "image/jpeg")}}]
    data = _parse_json(await _vision_call(content, CARD_PROMPT))

    data["logo_local_path"], data["logo_locate"] = None, None
    description = (data.get("logo_description") or "").strip() if isinstance(data.get("logo_description"), str) else ""
    image_type = data.get("image_type")
    if not description and image_type != "logo":
        return data  # l'IA ne voit pas de logo : on n'en invente pas

    def attempt(label: str, box) -> bool:
        if not box:
            return False
        try:
            area = (box[2] - box[0]) * (box[3] - box[1])
            if area > 0.85 and image_type != "logo":  # toute la carte : ce n'est pas le logo
                return False
            crop = None
            for margin in (0.06, 0.15, 0.30):  # on élargit tant que le logo touche le bord (donc coupé)
                c = crop_box(full, box, margin)
                if min(c.size) < 30:
                    return False
                try:
                    touches = prepare(c).get("touches_border", False)
                except Exception:  # noqa: BLE001
                    continue
                if crop is None:
                    crop = c
                if not touches:
                    crop = c
                    break
            if crop is None:
                return False
            name = f"logo_{uuid.uuid4().hex[:8]}.png"
            crop.save(UPLOAD_DIR / name)
            data["logo_local_path"], data["logo_locate"] = f"/uploads/{name}", label
            return True
        except Exception:  # noqa: BLE001 - le recadrage est « au mieux »
            return False

    box = parse_box(data.get("logo_box_2d"), "yxyx") or parse_box(data.get("logo_bbox"), "xyxy")
    if attempt("ia", box):
        return data
    try:  # 2e essai : question dédiée à la localisation
        if attempt("ia_2e_essai", await _locate_with_ai(full, description)):
            return data
    except Exception:  # noqa: BLE001
        pass
    try:  # sans IA
        if attempt("detection_auto", auto_locate_logo(full)):
            return data
    except Exception:  # noqa: BLE001
        pass
    if image_type == "logo":  # la photo est celle d'un logo seul : on s'en sert en entier
        attempt("image_entiere", (0.0, 0.0, 1.0, 1.0))
    return data


DESCRIBE_PROMPT = """Tu reçois plusieurs photos numérotées dans l'ordre (0, 1, 2...).
Réponds UNIQUEMENT en JSON : {"photos": [{"index": 0, "description": "10 mots maximum", "kind": "produit|équipe|local|logo|plat|autre"}]}"""


async def describe_photos(urls: list[str], max_photos: int = 6) -> dict:
    urls = [u for u in urls if isinstance(u, str) and u.startswith("http")][: min(int(max_photos), 6)]
    content, kept = [{"type": "text", "text": "Décris ces photos."}], []
    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        for u in urls:
            try:
                r = await client.get(u)
                r.raise_for_status()
                im = Image.open(io.BytesIO(r.content)).convert("RGB")
                im.thumbnail((512, 512))
                b = io.BytesIO()
                im.save(b, "JPEG", quality=80)
                content.append({"type": "text", "text": f"Photo {len(kept)} :"})
                content.append({"type": "image_url", "image_url": {"url": _data_url(b.getvalue(), "image/jpeg")}})
                kept.append(u)
            except Exception:  # noqa: BLE001 - on ignore les images illisibles
                continue
    if not kept:
        return {"error": "Aucune image téléchargeable"}
    try:
        parsed = _parse_json(await _vision_call(content, DESCRIBE_PROMPT))
    except Exception as e:  # noqa: BLE001
        return {"error": f"Description impossible : {str(e)[:150]}"}
    out = []
    for item in parsed.get("photos", []):
        i = item.get("index")
        if isinstance(i, int) and 0 <= i < len(kept):
            out.append({"url": kept[i], "description": item.get("description"), "kind": item.get("kind")})
    return {"photos": out}
