from __future__ import annotations
import re
from typing import List, Dict, Tuple
from models import Character, BackgroundSettings, EconomicStyle, Scene

# --- 1) Character extraction (heuristic) ---
ROLE_TERMS = [
    "엄마","어머니","아빠","아버지","시어머니","시아버지","며느리","사위",
    "딸","아들","큰딸","둘째","막내","언니","오빠","누나","형","동생",
    "할머니","할아버지","이모","삼촌","고모","아줌마","아저씨",
    "사장","회장","팀장","과장","부장","경비","간호사","의사","선생님"
]

SPEAKER_PATTERNS = [
    r"^([가-힣A-Za-z0-9_]{1,8})\s*[:：]\s*",          # "엄마: ..."
    r"“([^”]{1,8})”\s*[:：]\s*",                      # “엄마”: ...
    r"\"([^\"]{1,8})\"\s*[:：]\s*",
]

def extract_characters(script: str, max_candidates: int = 50) -> List[str]:
    candidates = set()

    # role terms
    for term in ROLE_TERMS:
        if term in script:
            candidates.add(term)

    # speaker patterns
    for line in script.splitlines():
        line = line.strip()
        for pat in SPEAKER_PATTERNS:
            m = re.match(pat, line)
            if m:
                name = m.group(1).strip()
                if 1 <= len(name) <= 8:
                    candidates.add(name)

    # simple named entity hint: "OO가/OO는/OO에게"
    for m in re.finditer(r"([가-힣]{2,4})(?:가|이|는|을|를|에게|한테|와|과)\b", script):
        token = m.group(1)
        # avoid generic
        if token not in ["오늘","내일","그냥","진짜","정말","아무","사람","엄청","그때","지금","여기","저기"]:
            candidates.add(token)

    # tidy
    out = sorted(list(candidates), key=lambda x: (len(x), x))
    return out[:max_candidates]

# --- 2) Scene splitting (11 scenes: 0 thumbnail + 10 video) ---
def split_into_scenes(script: str, n_video_scenes: int = 10) -> List[str]:
    script = re.sub(r"\s+", " ", script).strip()
    if not script:
        return [""] * n_video_scenes
    target_len = max(1, len(script) // n_video_scenes)
    chunks = []
    start = 0
    for i in range(n_video_scenes - 1):
        end = min(len(script), start + target_len)
        # try split on punctuation near end
        cut = end
        for j in range(end, min(len(script), end + 40)):
            if script[j:j+1] in [".","!","?","。","！","？","…",".",",","，"," "]:
                cut = j+1
                break
        chunks.append(script[start:cut].strip())
        start = cut
    chunks.append(script[start:].strip())
    # ensure size
    while len(chunks) < n_video_scenes:
        chunks.append("")
    return chunks[:n_video_scenes]

# --- 3) Prompt blocks ---
def background_block(bg: BackgroundSettings) -> str:
    housing = "Korean high-rise apartment" if bg.housing_type == "apartment" else "Korean detached house"
    area = "dense city neighborhood, urban streetscape" if bg.area_type == "urban" else "quiet countryside village, rural surroundings"

    place_map = {
        "living_room": "living room, sofa, TV, warm indoor lighting",
        "kitchen": "kitchen, countertop, sink, cooking utensils",
        "entrance_inside": "inside entryway/foyer, shoe cabinet, indoor slippers",
        "entrance_outside": "front door area outside, apartment corridor or house gate",
        "parking_lot": "parking lot, parked cars, painted lane markings",
        "other": bg.place_custom.strip() or "specific location"
    }
    place = place_map[bg.place_preset]
    mood = ", ".join(bg.mood) if bg.mood else "dramatic"
    return f"{housing}, {area}, {place}, {bg.time_of_day}, {bg.season}, {bg.weather}, mood: {mood}, signage language: {bg.signage_language}"

def economic_block(e: EconomicStyle) -> str:
    base_map = {
        "old": "aged interior, worn furniture, faded textures, lived-in atmosphere",
        "messy": "cluttered space, scattered items, unorganized room, cramped feeling",
        "modern": "modern interior design, clean lines, contemporary appliances, organized space",
        "stylish": "tastefully styled interior, curated decor, balanced aesthetic, soft indirect lighting",
        "luxury": "luxury interior, high-end materials, marble surfaces, premium furniture, hotel-like elegance"
    }
    intensity_map = {"light":"(subtle)", "normal":"", "strong":"(very strong)"}
    mods = []
    mod_map = {
        "cramped":"cramped space, low ceiling feeling",
        "empty":"spacious but empty space, quiet loneliness",
        "minimal":"minimal furniture, clean negative space",
        "overdecorated":"over-decorated, excessive ornaments",
        "cold_mood":"cold color temperature, emotionally distant atmosphere",
        "warm_mood":"warm ambient lighting, emotionally comforting atmosphere",
        "saving_traces":"visible frugal living traces, practical furniture",
        "overspending_traces":"visible overspending traces, flashy items"
    }
    for m in e.modifiers:
        mods.append(mod_map.get(m, m))
    if e.custom_modifier.strip():
        mods.append(e.custom_modifier.strip())

    mods_txt = ", ".join(mods)
    base = base_map[e.base]
    inten = intensity_map[e.intensity]
    return f"{base} {inten}" + (f", {mods_txt}" if mods_txt else "")

def character_block(c: Character) -> str:
    # Keep concise for per-scene prompts
    parts = []
    if c.nationality:
        parts.append(c.nationality)
    if c.gender != "unspecified":
        parts.append("woman" if c.gender == "female" else "man" if c.gender == "male" else "person")
    if c.age_group != "unspecified":
        parts.append(f"in their {c.age_group.replace('s','s')}")
    if c.body_type:
        parts.append(c.body_type)
    if c.hair:
        parts.append(c.hair)
    if c.outfit_style:
        parts.append(c.outfit_style)
    if c.fixed_props:
        parts.append("wearing/holding: " + ", ".join(c.fixed_props))
    # identity constraint
    parts.append("same person across all scenes (consistent face and proportions)")
    return ", ".join([p for p in parts if p])

# --- 4) EN->KO light translation (template-ish) ---
# For production, replace with LLM translation.
EN_KO = {
    "Photorealistic Korean drama still":"한국 드라마 스틸컷 같은 실사 이미지",
    "realistic cinematic drama video":"현실적인 영화 드라마 스타일의 영상",
    "live-action style":"실사 연기 느낌",
    "same characters as the reference image":"기준 이미지와 동일한 인물들",
    "natural human movement only":"자연스러운 인간의 움직임만 표현",
    "subtle facial expressions and body motion":"표정과 몸짓의 미세한 움직임",
    "steady camera":"안정적인 카메라",
    "Korean TV drama mood":"한국 드라마 특유의 분위기",
    "Scene description":"장면 설명",
    "Character action":"인물 행동",
    "Camera movement":"카메라 움직임",
    "Atmosphere":"분위기",
    "Duration":"길이",
}

def translate_text(en: str) -> str:
    # Lightweight phrase replacement (not perfect)
    ko = en
    for k, v in EN_KO.items():
        ko = ko.replace(k, v)
    return ko

# --- 5) Prompt generation ---
IMAGE_BASE = (
    "Photorealistic Korean drama still, "
    "realistic live-action look, "
    "natural skin texture, real-world lighting, "
    "no stylization, no plastic skin"
)

VIDEO_BASE = (
    "realistic cinematic drama video,\n"
    "live-action style,\n"
    "same characters as the reference image,\n"
    "natural human movement only,\n"
    "subtle facial expressions and body motion,\n"
    "no exaggerated action, no fantasy,\n"
    "steady camera, real-world physics,\n"
    "Korean TV drama mood"
)

def make_mj_master_prompt(c: Character) -> str:
    # Midjourney master portrait prompt (EN)
    gender = "woman" if c.gender == "female" else "man" if c.gender == "male" else "person"
    age = {"10s":"teen","20s":"in their 20s","30s":"in their 30s","40s":"in their 40s","50s":"in their 50s",
           "60s":"in their 60s","70s":"in their 70s","80s_plus":"in their 80s+"}.get(c.age_group, "")
    bits = [c.nationality, gender, age, c.hair, c.outfit_style, c.body_type]
    bits = [b for b in bits if b]
    desc = ", ".join(bits) if bits else "person"
    return (
        f"{desc},\n"
        "photorealistic portrait,\n"
        "neutral background,\n"
        "cinematic soft lighting,\n"
        "high detail face and skin texture,\n"
        "documentary realism,\n"
        "no beauty filter, no stylization"
    ).strip()

def make_scene_image_prompt(scene: Scene, cast: List[Character], bg: BackgroundSettings, eco: EconomicStyle) -> str:
    cast_txt = " | ".join([f"{c.name}: {character_block(c)}" for c in cast]) if cast else "no visible people"
    bg_txt = background_block(bg)
    eco_txt = economic_block(eco)
    return (
        f"{IMAGE_BASE}\n\n"
        f"Background:\n{bg_txt}\n\n"
        f"Economic atmosphere:\n{eco_txt}\n\n"
        f"Characters (must stay consistent):\n{cast_txt}\n\n"
        f"Scene:\n{scene.title}. {scene.script_snippet}\n\n"
        f"Camera:\neye-level, cinematic framing, natural indoor/outdoor lighting"
    ).strip()

def make_scene_video_prompt(scene: Scene, cast: List[Character]) -> str:
    # Keep video prompt short and stable
    if cast:
        cast_hint = ", ".join([c.name for c in cast])
    else:
        cast_hint = "no dialogue-focused characters"
    duration = 6 if scene.scene_id in [7,8] else 5
    if scene.scene_id in [1,2]: duration = 4
    if scene.scene_id in [9,10]: duration = 5

    return (
        f"{VIDEO_BASE}\n\n"
        f"Scene description:\n{scene.title}. {scene.script_snippet}\n\n"
        f"Character action:\nSubtle natural movement and micro-expressions from {cast_hint}. No exaggerated gestures.\n\n"
        f"Camera movement:\nVery slow push-in or a steady hold at eye level. No fast motion.\n\n"
        f"Atmosphere:\nQuiet tension, realistic drama pacing.\n\n"
        f"Duration:\n{duration} seconds"
    ).strip()

def build_scenes(script: str) -> List[Scene]:
    chunks = split_into_scenes(script, 10)
    scenes: List[Scene] = []
    scenes.append(Scene(scene_id=0, title="Thumbnail hook moment", kind="thumbnail", script_snippet=(chunks[0][:80] if chunks else "")))
    for i, ch in enumerate(chunks, start=1):
        title = f"Scene {i}: story beat"
        scenes.append(Scene(scene_id=i, title=title, kind="video", script_snippet=ch[:220]))
    return scenes

def generate_all_prompts(scenes: List[Scene], characters: List[Character], bg: BackgroundSettings, eco: EconomicStyle) -> List[Scene]:
    char_map = {c.id: c for c in characters if c.include}
    for sc in scenes:
        cast = [char_map[cid] for cid in sc.cast_ids if cid in char_map]
        sc.image_prompt_en = make_scene_image_prompt(sc, cast, bg, eco)
        sc.image_prompt_ko = translate_text(sc.image_prompt_en)

        if sc.kind == "video" and sc.scene_id != 0:
            sc.video_prompt_en = make_scene_video_prompt(sc, cast)
            sc.video_prompt_ko = translate_text(sc.video_prompt_en)
    return scenes
