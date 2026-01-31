from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Literal

Gender = Literal["unspecified", "female", "male", "nonbinary"]
AgeGroup = Literal["unspecified","10s","20s","30s","40s","50s","60s","70s","80s_plus"]
Nationality = str

HousingType = Literal["apartment","house"]
AreaType = Literal["urban","rural"]
PlacePreset = Literal["living_room","kitchen","entrance_inside","entrance_outside","parking_lot","other"]

EconomicBase = Literal["old","messy","modern","stylish","luxury"]
EconomicIntensity = Literal["light","normal","strong"]

@dataclass
class Character:
    id: str
    name: str
    include: bool = True
    is_main: bool = False  # Midjourney master target
    locked: bool = False
    gender: Gender = "unspecified"
    age_group: AgeGroup = "unspecified"
    nationality: Nationality = "Korean"
    notes: str = ""
    # optional consistency hints
    hair: str = ""
    outfit_style: str = ""
    body_type: str = ""
    fixed_props: List[str] = field(default_factory=list)
    version: int = 1

@dataclass
class BackgroundSettings:
    housing_type: HousingType = "apartment"
    area_type: AreaType = "urban"
    place_preset: PlacePreset = "living_room"
    place_custom: str = ""
    time_of_day: str = "late afternoon"
    season: str = "winter"
    weather: str = "clear"
    mood: List[str] = field(default_factory=lambda: ["dramatic"])
    signage_language: str = "Korean"

@dataclass
class EconomicStyle:
    base: EconomicBase = "modern"
    intensity: EconomicIntensity = "normal"
    modifiers: List[str] = field(default_factory=list)
    custom_modifier: str = ""

@dataclass
class Scene:
    scene_id: int
    title: str
    kind: Literal["thumbnail","video"]
    script_snippet: str
    cast_ids: List[str] = field(default_factory=list)
    image_prompt_en: str = ""
    image_prompt_ko: str = ""
    video_prompt_en: str = ""
    video_prompt_ko: str = ""

@dataclass
class Project:
    script: str = ""
    characters: List[Character] = field(default_factory=list)
    background: BackgroundSettings = field(default_factory=BackgroundSettings)
    economic: EconomicStyle = field(default_factory=EconomicStyle)
    scenes: List[Scene] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)
