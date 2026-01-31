import streamlit as st
import pandas as pd
import json
import uuid
from models import Project, Character, BackgroundSettings, EconomicStyle
from prompt_engine import extract_characters, build_scenes, generate_all_prompts, make_mj_master_prompt, translate_text

st.set_page_config(page_title="Script → Image/Video Prompts (MVP)", layout="wide")

def new_char(name: str) -> Character:
    return Character(id="C_"+uuid.uuid4().hex[:8], name=name)

def init_state():
    if "proj" not in st.session_state:
        st.session_state.proj = Project()
init_state()
proj: Project = st.session_state.proj

st.title("🎬 Script → Character → Scene Image/Video Prompt Generator (MVP)")
st.caption("Midjourney(캐릭터 마스터) → 나노바나나(씬 이미지) → Kling/Grok(영상) 워크플로용. EN + KR 출력.")

# --- Step 1: Script ---
st.header("1) Paste script (400–450 Korean chars recommended for 1-min Shorts)")
proj.script = st.text_area("Script", value=proj.script, height=160, placeholder="여기에 대본을 붙여넣으세요 (약 400~450자 권장)")

colA, colB = st.columns([1,1])
with colA:
    if st.button("🔎 Auto-extract characters from script"):
        names = extract_characters(proj.script)
        # merge into existing by name
        existing_names = {c.name for c in proj.characters}
        for n in names:
            if n not in existing_names:
                proj.characters.append(new_char(n))
        st.success(f"Extracted/added {len(names)} candidates (you can edit/remove).")

with colB:
    if st.button("🧹 Reset project"):
        st.session_state.proj = Project()
        st.rerun()

# --- Step 2: Characters ---
st.header("2) Characters (unlimited) — include checkbox + editable fields + lock")
st.write("✅ 체크박스로 포함/제외, 주요인물(Main) 설정, 잠금(Lock) 후 장면 프롬프트에 고정 반영")

if not proj.characters:
    st.info("먼저 'Auto-extract characters'를 누르거나 아래에서 직접 인물을 추가하세요.")

add_name = st.text_input("Add character manually (name/role)", value="")
if st.button("➕ Add character") and add_name.strip():
    proj.characters.append(new_char(add_name.strip()))
    st.rerun()

# Editable table-like UI
for idx, c in enumerate(proj.characters):
    with st.expander(f"{idx+1}. {c.name} ({c.id})", expanded=(idx < 3)):
        cols = st.columns([0.9,0.9,0.9,0.9,1.2,1.2])
        c.include = cols[0].checkbox("Include", value=c.include, key=f"inc_{c.id}")
        c.is_main = cols[1].checkbox("Main (MJ master)", value=c.is_main, key=f"main_{c.id}")
        c.locked = cols[2].checkbox("Lock", value=c.locked, key=f"lock_{c.id}")
        c.name = cols[3].text_input("Name/Role", value=c.name, disabled=c.locked, key=f"name_{c.id}")
        c.gender = cols[4].selectbox("Gender", ["unspecified","female","male","nonbinary"], index=["unspecified","female","male","nonbinary"].index(c.gender), disabled=c.locked, key=f"g_{c.id}")
        c.age_group = cols[5].selectbox("Age group", ["unspecified","10s","20s","30s","40s","50s","60s","70s","80s_plus"], index=["unspecified","10s","20s","30s","40s","50s","60s","70s","80s_plus"].index(c.age_group), disabled=c.locked, key=f"a_{c.id}")

        cols2 = st.columns([1,1,1,1])
        c.nationality = cols2[0].text_input("Nationality", value=c.nationality, disabled=c.locked, key=f"nat_{c.id}")
        c.hair = cols2[1].text_input("Hair (optional)", value=c.hair, disabled=c.locked, key=f"hair_{c.id}")
        c.outfit_style = cols2[2].text_input("Outfit style (optional)", value=c.outfit_style, disabled=c.locked, key=f"out_{c.id}")
        c.body_type = cols2[3].text_input("Body type (optional)", value=c.body_type, disabled=c.locked, key=f"body_{c.id}")

        c.notes = st.text_area("Notes (optional)", value=c.notes, height=60, disabled=c.locked, key=f"notes_{c.id}")

        if st.button("🗑 Remove this character", key=f"rm_{c.id}"):
            proj.characters = [x for x in proj.characters if x.id != c.id]
            st.rerun()

# --- Step 3: Background & Economic ---
st.header("3) Background & Economic atmosphere")
bg = proj.background
eco = proj.economic

b1, b2, b3 = st.columns([1,1,1])
bg.housing_type = b1.selectbox("Housing type", ["apartment","house"], index=["apartment","house"].index(bg.housing_type))
bg.area_type = b2.selectbox("Area type", ["urban","rural"], index=["urban","rural"].index(bg.area_type))
place_labels = {
    "living_room":"Living room (거실)",
    "kitchen":"Kitchen (부엌)",
    "entrance_inside":"Entrance inside (현관 안)",
    "entrance_outside":"Outside front door (현관문 앞)",
    "parking_lot":"Parking lot (주차장)",
    "other":"Other (기타 직접 입력)"
}
bg.place_preset = b3.selectbox("Common place", list(place_labels.keys()), format_func=lambda k: place_labels[k], index=list(place_labels.keys()).index(bg.place_preset))

if bg.place_preset == "other":
    bg.place_custom = st.text_input("Custom place (기타)", value=bg.place_custom)

c1, c2, c3 = st.columns([1,1,1])
bg.time_of_day = c1.text_input("Time of day", value=bg.time_of_day)
bg.season = c2.text_input("Season", value=bg.season)
bg.weather = c3.text_input("Weather", value=bg.weather)

bg.mood = st.multiselect("Mood tags", ["dramatic","warm","cold","comedic","melancholic","tense","cozy","luxury"], default=bg.mood)

st.subheader("Economic / lifestyle look")
eco.base = st.radio("Base (single choice)", ["old","messy","modern","stylish","luxury"], horizontal=True, index=["old","messy","modern","stylish","luxury"].index(eco.base))
eco.intensity = st.radio("Intensity", ["light","normal","strong"], horizontal=True, index=["light","normal","strong"].index(eco.intensity))
eco.modifiers = st.multiselect(
    "Optional modifiers (multi)",
    ["cramped","empty","minimal","overdecorated","cold_mood","warm_mood","saving_traces","overspending_traces"],
    default=eco.modifiers
)
eco.custom_modifier = st.text_input("Custom modifier (optional)", value=eco.custom_modifier)

# --- Step 4: Build scenes ---
st.header("4) Build 11 scenes (thumbnail 1 + video 10) & assign cast via checkboxes")

if st.button("🧱 Build/Refresh scenes from script"):
    proj.scenes = build_scenes(proj.script)
    # default casting: include first 2 main characters for early scenes
    mains = [c.id for c in proj.characters if c.include and c.is_main]
    all_included = [c.id for c in proj.characters if c.include]
    default_cast = mains[:2] if mains else all_included[:2]
    for sc in proj.scenes:
        sc.cast_ids = default_cast.copy()
    st.success("Scenes built. Now adjust cast per scene using checkboxes below.")

if not proj.scenes:
    st.info("Click 'Build/Refresh scenes from script' to create 11 scenes.")
else:
    char_choices = [(c.id, c.name) for c in proj.characters if c.include]
    id_to_name = {cid: nm for cid, nm in char_choices}

    for sc in proj.scenes:
        with st.expander(f"{'🖼' if sc.kind=='thumbnail' else '🎥'} Scene {sc.scene_id} — {sc.title}", expanded=(sc.scene_id in [0,1,2])):
            st.write(sc.script_snippet if sc.script_snippet else "(empty snippet)")
            # cast selection
            selected = []
            cols = st.columns(4)
            for i, (cid, nm) in enumerate(char_choices):
                col = cols[i % 4]
                checked = cid in sc.cast_ids
                if col.checkbox(nm, value=checked, key=f"{sc.scene_id}_{cid}"):
                    selected.append(cid)
            sc.cast_ids = selected
            sc.title = st.text_input("Scene title (EN)", value=sc.title, key=f"title_{sc.scene_id}")
            sc.script_snippet = st.text_area("Scene description/snippet (EN, used in prompts)", value=sc.script_snippet, height=80, key=f"snip_{sc.scene_id}")

# --- Step 5: Generate prompts ---
st.header("5) Generate prompts (EN + KR)")

if proj.scenes and st.button("⚙️ Generate all prompts"):
    proj.scenes = generate_all_prompts(proj.scenes, proj.characters, proj.background, proj.economic)
    st.success("Prompts generated. Scroll down to review & export.")

# --- Output ---
if proj.scenes and any(sc.image_prompt_en for sc in proj.scenes):
    st.subheader("A) Midjourney master prompts for Main characters")
    mains = [c for c in proj.characters if c.include and c.is_main]
    if not mains:
        st.info("No Main characters selected. 체크: 'Main (MJ master)'")
    for c in mains:
        en = make_mj_master_prompt(c)
        ko = translate_text(en)
        st.markdown(f"**{c.name} — MJ Master (EN)**")
        st.code(en, language="text")
        st.markdown(f"**{c.name} — MJ Master (KR)**")
        st.code(ko, language="text")

    st.subheader("B) Scene prompts (image + video)")
    for sc in proj.scenes:
        st.markdown(f"### Scene {sc.scene_id} — {sc.title} ({sc.kind})")
        st.markdown("**Image Prompt (EN)**")
        st.code(sc.image_prompt_en, language="text")
        st.markdown("**Image Prompt (KR)**")
        st.code(sc.image_prompt_ko, language="text")

        if sc.kind == "video" and sc.scene_id != 0:
            st.markdown("**Video Prompt (EN)**")
            st.code(sc.video_prompt_en, language="text")
            st.markdown("**Video Prompt (KR)**")
            st.code(sc.video_prompt_ko, language="text")

    st.subheader("C) Export JSON")
    data = proj.to_dict()
    st.download_button(
        "⬇️ Download project JSON",
        data=json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name="prompt_project.json",
        mime="application/json"
    )
