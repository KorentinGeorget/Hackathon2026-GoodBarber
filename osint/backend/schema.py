"""Le « formulaire » que l'IA doit remplir (le JSON final)."""
from typing import Optional
from pydantic import BaseModel, Field


class Identity(BaseModel):
    name: Optional[str] = None            # nom de l'entreprise ou de la personne
    type: Optional[str] = None            # "company" ou "person"
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    job_title: Optional[str] = None
    company: Optional[str] = None
    founder: Optional[str] = None
    tagline: Optional[str] = None
    description: Optional[str] = None


class Branding(BaseModel):
    logo_url: Optional[str] = None            # logo trouvé EN LIGNE (image de logo, pas une photo ni un favicon)
    favicon_url: Optional[str] = None
    # --- champs calculés par l'application après l'agent (l'IA ne les remplit jamais)
    logo_source: Optional[str] = None         # "web" | "photo_vectorized" | "photo_cleaned" (sans SVG) | "photo_crop" | null
    logo_svg_url: Optional[str] = None        # SVG propre (logo de la photo), servi par l'application
    logo_svg: Optional[str] = None            # le même SVG, en texte (JSON autonome)
    logo_png_url: Optional[str] = None        # PNG propre, fond transparent
    logo_background_hex: Optional[str] = None  # couleur du support photographié (carte...) retirée du logo


class Contact(BaseModel):
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    maps_url: Optional[str] = None


class Hour(BaseModel):
    day: str
    open: Optional[str] = None
    close: Optional[str] = None


class Service(BaseModel):
    title: str
    description: Optional[str] = None


class Review(BaseModel):
    author: Optional[str] = None
    rating: Optional[float] = None
    text: Optional[str] = None
    source: Optional[str] = None
    date: Optional[str] = None
    url: Optional[str] = None


class Photo(BaseModel):
    url: str
    description: Optional[str] = None
    kind: Optional[str] = None
    source_url: Optional[str] = None


class Video(BaseModel):
    url: str
    title: Optional[str] = None
    thumbnail: Optional[str] = None
    description: Optional[str] = None


class Media(BaseModel):
    photos: list[Photo] = Field(default_factory=list)
    videos: list[Video] = Field(default_factory=list)


class Social(BaseModel):
    network: str
    url: Optional[str] = None
    handle: Optional[str] = None


class GuidelineColor(BaseModel):
    hex: str
    share: float                              # part d'usage parmi les couleurs retenues (somme = 1)
    role: str                                 # primary | secondary | accent | neutral


class BrandGuidelines(BaseModel):
    """Charte graphique. Calculée par mesure (pas par l'IA) : site si trouvé, sinon logo."""
    source: str                               # "website" | "logo"
    source_url: Optional[str] = None
    method: Optional[str] = None              # rendered_page | css_static | logo_image
    colors: list[GuidelineColor] = Field(default_factory=list)   # de la plus à la moins utilisée
    fonts: list[str] = Field(default_factory=list)


class Audience(BaseModel):
    target: list[str] = Field(default_factory=list)        # à qui s'adresse l'entreprise (particuliers, entreprises, familles, administrés...)
    service_area: list[str] = Field(default_factory=list)  # zone d'intervention / de chalandise (communes, régions, pays, en ligne)
    languages: list[str] = Field(default_factory=list)
    notes: Optional[str] = None


class Offer(BaseModel):
    title: str
    price: Optional[str] = None                            # prix ou fourchette PUBLICS, tels qu'écrits
    details: Optional[str] = None
    source_url: Optional[str] = None


class PortfolioItem(BaseModel):
    """Réalisation, produit phare, projet, événement, plat, programme... : ce qui se montre selon l'activité."""
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None


class Article(BaseModel):
    title: str
    url: str
    source: Optional[str] = None                           # journal / site
    date: Optional[str] = None
    summary: Optional[str] = None


class News(BaseModel):
    articles: list[Article] = Field(default_factory=list)  # articles de presse qui parlent réellement de l'entreprise
    seasonality: list[str] = Field(default_factory=list)   # périodes fortes / saisonnalité, si une source l'indique
    events: list[str] = Field(default_factory=list)        # événements, ouvertures, projets annoncés
    notes: Optional[str] = None


class VisualStyle(BaseModel):
    photo_style: Optional[str] = None                      # style des photos (lumineux, ambiance, cadrage, sujets, retouche...)
    mood: Optional[str] = None
    graphic_elements: list[str] = Field(default_factory=list)   # formes, pictos, textures, illustrations récurrentes
    typography_notes: Optional[str] = None                 # style typographique observé (les polices exactes sont mesurées dans brand_guidelines)


class ReviewAnalysis(BaseModel):
    """Calculé après coup à partir des avis réellement collectés."""
    merits: list[str] = Field(default_factory=list)        # mérites à mettre en avant (avec le vocabulaire des clients)
    weaknesses: list[str] = Field(default_factory=list)
    themes: list[str] = Field(default_factory=list)
    best_quotes: list[Review] = Field(default_factory=list)     # citations VERBATIM réutilisables
    expected_features: list[str] = Field(default_factory=list)  # ce que les clients demandent ou apprécient
    notes: Optional[str] = None


class Seo(BaseModel):
    primary_keywords: list[str] = Field(default_factory=list)
    local_keywords: list[str] = Field(default_factory=list)     # métier/service + lieu
    long_tail: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)          # questions que se posent les clients (FAQ)
    competitor_keywords: list[str] = Field(default_factory=list)
    suggested_title: Optional[str] = None
    suggested_meta_description: Optional[str] = None
    notes: Optional[str] = None                                 # ex. : pas de volumes de recherche disponibles


class Advantage(BaseModel):
    topic: str
    evidence: Optional[str] = None
    sources: list[str] = Field(default_factory=list)


class Advantages(BaseModel):
    unique_services: list[str] = Field(default_factory=list)     # que le client propose et pas (ou peu) les autres
    better_than_competitors: list[Advantage] = Field(default_factory=list)   # que le client fait mieux, d'après les avis
    competitors_stronger: list[Advantage] = Field(default_factory=list)      # où d'autres font mieux (à combler)
    to_highlight: list[str] = Field(default_factory=list)


class ExpectedFeature(BaseModel):
    feature: str
    why: Optional[str] = None
    evidence: list[str] = Field(default_factory=list)       # « avis du client », « avis des concurrents », « site de X »...
    priority: Optional[str] = None                          # essentiel | utile | bonus


class Synthesis(BaseModel):
    """Remis par l'IA en fin de phase inspiration."""
    review_analysis: ReviewAnalysis = Field(default_factory=ReviewAnalysis)
    advantages: Advantages = Field(default_factory=Advantages)
    expected_features: list[ExpectedFeature] = Field(default_factory=list)
    seo: Seo = Field(default_factory=Seo)


class Competitor(BaseModel):
    """Concurrent ou entreprise de référence. Les champs « mesurés » sont remplis par l'application, pas par l'IA."""
    name: str
    website: Optional[str] = None
    address: Optional[str] = None
    match: Optional[str] = None               # direct (mêmes services) | similar (services proches)
    services: list[str] = Field(default_factory=list)          # services proposés, libellés courts et normalisés
    positioning: Optional[str] = None         # promesse / positionnement / cible
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    price_level: Optional[str] = None         # €, €€, €€€ ou « non communiqué »
    tone: Optional[str] = None                # ton éditorial (chaleureux, expert, premium...)
    site_features: list[str] = Field(default_factory=list)     # rubriques / fonctions du site (devis en ligne, galerie, prise de RDV...)
    standout: list[str] = Field(default_factory=list)          # ce qui est réutilisable chez cette entreprise (références uniquement)
    target_audience: Optional[str] = None
    service_area: Optional[str] = None
    offers: list[Offer] = Field(default_factory=list)          # offres / tarifs PUBLICS
    portfolio_examples: list[str] = Field(default_factory=list)  # réalisations / produits / projets mis en avant
    photo_style: Optional[str] = None
    typography_notes: Optional[str] = None
    page_title: Optional[str] = None
    meta_description: Optional[str] = None
    keywords_seen: list[str] = Field(default_factory=list)     # mots-clés visibles (titre, description, intertitres)
    social: list[Social] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    # --- mesuré par l'application
    reviews: list[Review] = Field(default_factory=list)       # avis publics récupérés (verbatim)
    rank: Optional[int] = None
    distance_km: Optional[float] = None
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    popularity_score: Optional[float] = None  # 0..1
    proximity_score: Optional[float] = None   # 0..1
    rank_score: Optional[float] = None        # 0..1
    maps_url: Optional[str] = None
    colors: list[GuidelineColor] = Field(default_factory=list)
    fonts: list[str] = Field(default_factory=list)


class SectorInsights(BaseModel):
    """Synthèse : ce qu'il faut retenir pour le projet du client."""
    summary: Optional[str] = None
    common_services: list[str] = Field(default_factory=list)
    services_missing_for_client: list[str] = Field(default_factory=list)
    typical_site_sections: list[str] = Field(default_factory=list)
    tone_of_voice: Optional[str] = None
    price_positioning: Optional[str] = None
    design_trends: list[str] = Field(default_factory=list)
    photo_style_trends: list[str] = Field(default_factory=list)
    differentiators: list[str] = Field(default_factory=list)   # ce qui pourrait distinguer le client
    gaps_opportunities: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)   # idées concrètes à reprendre pour le site / les supports
    # --- mesuré par l'application
    color_trends: list[dict] = Field(default_factory=list)     # familles de couleurs dominantes
    font_trends: list[str] = Field(default_factory=list)
    client_color_position: Optional[str] = None


class Competition(BaseModel):
    area: Optional[str] = None
    criteria: Optional[str] = None
    competitors: list[Competitor] = Field(default_factory=list)
    insights: SectorInsights = Field(default_factory=SectorInsights)


class BestInSector(BaseModel):
    criteria: Optional[str] = None
    companies: list[Competitor] = Field(default_factory=list)
    insights: SectorInsights = Field(default_factory=SectorInsights)


class Inspiration(BaseModel):
    country: Optional[str] = None
    competition: Optional[Competition] = None
    best_in_sector: Optional[BestInSector] = None
    advantages: Optional[Advantages] = None                   # calculé en fin de phase
    expected_features: list[ExpectedFeature] = Field(default_factory=list)
    notes: Optional[str] = None


class SourceImage(BaseModel):
    raw_text: Optional[str] = None
    logo_local_path: Optional[str] = None
    logo_description: Optional[str] = None


class Meta(BaseModel):
    confidence: Optional[float] = None    # 0 à 1
    conflicts: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    notes: Optional[str] = None


class BrandKit(BaseModel):
    identity: Identity = Field(default_factory=Identity)
    branding: Branding = Field(default_factory=Branding)
    contact: Contact = Field(default_factory=Contact)
    hours: list[Hour] = Field(default_factory=list)
    services: list[Service] = Field(default_factory=list)
    reviews: list[Review] = Field(default_factory=list)
    media: Media = Field(default_factory=Media)
    social: list[Social] = Field(default_factory=list)
    source_image: Optional[SourceImage] = None
    brand_guidelines: Optional[BrandGuidelines] = None   # null si ni site, ni logo exploitable
    audience: Optional[Audience] = None
    offers: list[Offer] = Field(default_factory=list)
    portfolio: list[PortfolioItem] = Field(default_factory=list)
    news: Optional[News] = None
    visual_style: Optional[VisualStyle] = None
    review_analysis: Optional[ReviewAnalysis] = None      # calculé après l'agent (phase inspiration)
    seo: Optional[Seo] = None                             # calculé après l'agent (phase inspiration)
    inspiration: Optional[Inspiration] = None             # concurrence + meilleurs du secteur (calculé après l'agent)
    meta: Meta = Field(default_factory=Meta)


SERVER_BRANDING_FIELDS = ("logo_source", "logo_svg_url", "logo_svg", "logo_png_url", "logo_background_hex")


def reset_server_fields(kit: "BrandKit") -> None:
    """Efface ce que l'IA aurait pu écrire dans les champs calculés par l'application."""
    kit.brand_guidelines = None
    kit.inspiration = None
    kit.review_analysis = None
    kit.seo = None
    for f in SERVER_BRANDING_FIELDS:
        setattr(kit.branding, f, None)


SERVER_COMPETITOR_FIELDS = ("reviews", "rank", "distance_km", "rating", "rating_count", "popularity_score", "proximity_score",
                            "rank_score", "maps_url", "colors", "fonts")
SERVER_INSIGHT_FIELDS = ("color_trends", "font_trends", "client_color_position")


def inspiration_draft_schema() -> dict:
    """Schéma que l'IA remplit pour la phase « inspiration » (sans les champs mesurés par l'application)."""
    schema = Inspiration.model_json_schema()
    defs = schema.get("$defs", {})
    for f in SERVER_COMPETITOR_FIELDS:
        defs["Competitor"]["properties"].pop(f, None)
    for f in SERVER_INSIGHT_FIELDS:
        defs["SectorInsights"]["properties"].pop(f, None)
    for k in ("advantages", "expected_features", "country"):
        schema["properties"].pop(k, None)
    return _flatten(schema, defs)


def synthesis_schema() -> dict:
    schema = Synthesis.model_json_schema()
    return _flatten(schema, schema.get("$defs", {}))


def simplified_json_schema() -> dict:
    """Schéma JSON « à plat » (sans $ref ni default) : accepté par plus de fournisseurs."""
    schema = BrandKit.model_json_schema()
    defs = schema.get("$defs", {})
    # champs calculés par l'application : on ne les montre pas à l'IA
    schema["properties"].pop("brand_guidelines", None)
    schema["properties"].pop("source_image", None)
    for k in ("inspiration", "review_analysis", "seo"):
        schema["properties"].pop(k, None)
    for f in SERVER_BRANDING_FIELDS:
        defs["Branding"]["properties"].pop(f, None)

    return _flatten(schema, defs)


def _flatten(schema: dict, defs: dict) -> dict:
    def clean(node):
        if isinstance(node, list):
            return [clean(x) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return clean(defs[node["$ref"].split("/")[-1]])
        if "anyOf" in node:  # Optional[X] -> X
            options = [o for o in node["anyOf"] if o.get("type") != "null"]
            if len(options) == 1:
                return clean(options[0])
        out = {}
        for k, v in node.items():
            if k in ("$defs", "title", "default", "anyOf", "additionalProperties"):
                continue
            if k == "properties":  # ne pas filtrer les NOMS de champs (ex: un champ « title »)
                out[k] = {pk: clean(pv) for pk, pv in v.items()}
            else:
                out[k] = clean(v)
        return out

    return clean(schema)
