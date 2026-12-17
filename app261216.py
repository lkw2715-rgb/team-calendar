import streamlit as st
import calendar
from datetime import datetime, date
import holidays
import base64
import os
import io
import re
from PIL import Image, ImageDraw

st.set_page_config(page_title="경영지원팀 치이카와 일정표", layout="wide", initial_sidebar_state="expanded")

IMAGE_DIR = "images"
LT = chr(60)
GT = chr(62)

def tag(name, attrs="", content=""):
    a = f" {attrs}" if attrs else ""
    return f"{LT}{name}{a}{GT}{content}{LT}/{name}{GT}"

def clean_holiday_name(raw_name):
    if not raw_name:
        return ""
    if "설날" in raw_name:
        return "설날"
    if "추석" in raw_name:
        return "추석"
    if "대체" in raw_name:
        return "대체휴일"
    name = raw_name.replace("기독탄신일", "성탄절").replace("어린이날", "어린이날")
    return name

def load_images():
    bg_files = list()
    ym_map = dict()
    capture_file = None
    asset_files = list()
    if os.path.exists(IMAGE_DIR):
        for fname in sorted(os.listdir(IMAGE_DIR)):
            low = fname.lower()
            if low.endswith((".png", ".jpg", ".jpeg", ".webp")):
                p = os.path.join(IMAGE_DIR, fname)
                mtime = os.path.getmtime(p)
                if "capture" in low:
                    capture_file = (p, mtime)
                elif "asset" in low or "aseet" in low:
                    asset_files.append((p, mtime))
                else:
                    bg_files.append((p, mtime))
                    ym_match = re.search(r'(20\d{2}|\d{2})[-_.](1[0-2]|0?[1-9])(?=[^0-9]|$)', fname)
                    if ym_match:
                        y_raw = int(ym_match.group(1))
                        y_num = y_raw if y_raw >= 2000 else 2000 + y_raw
                        m_num = int(ym_match.group(2))
                        ym_map[(y_num, m_num)] = p
    return bg_files, ym_map, capture_file, tuple(asset_files)

def get_b64(path):
    if path and os.path.exists(path):
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return None

@st.cache_data
def slice_emoticons(cap_item):
    res = list()
    if not cap_item:
        return res
    capture_path, _ = cap_item
    if not capture_path or not os.path.exists(capture_path):
        return res
    img = Image.open(capture_path).convert("RGBA")
    w, h = img.size
    cw, ch = w / 5, h / 7
    for r in range(7):
        for c in range(5):
            box = (int(c*cw + cw*0.04), int(r*ch + ch*0.04), int((c+1)*cw - cw*0.04), int((r+1)*ch - ch*0.04))
            crop = img.crop(box)
            ImageDraw.floodfill(crop, (0, 0), (255, 255, 255, 0), thresh=35)
            ImageDraw.floodfill(crop, (crop.width - 1, 0), (255, 255, 255, 0), thresh=35)
            ImageDraw.floodfill(crop, (0, crop.height - 1), (255, 255, 255, 0), thresh=35)
            ImageDraw.floodfill(crop, (crop.width - 1, crop.height - 1), (255, 255, 255, 0), thresh=35)
            buf = io.BytesIO()
            crop.save(buf, format="PNG")
            res.append(base64.b64encode(buf.getvalue()).decode())
    return res

@st.cache_data
def prepare_whole_assets(asset_items):
    res = list()
    for path, _ in asset_items:
        if not path or not os.path.exists(path):
            continue
        img = Image.open(path).convert("RGBA")
        for corner in ((0, 0), (img.width - 1, 0), (0, img.height - 1), (img.width - 1, img.height - 1)):
            if img.getpixel(corner)[3] > 200:
                ImageDraw.floodfill(img, corner, (255, 255, 255, 0), thresh=38)
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        res.append(base64.b64encode(buf.getvalue()).decode())
    return res

bg_items, ym_bg_map, cap_item, asset_items = load_images()
stickers = slice_emoticons(cap_item)
assets = prepare_whole_assets(asset_items)

def icon_img(idx, size=40):
    if stickers and 0 <= idx < len(stickers):
        return f'{LT}img src="data:image/png;base64,{stickers[idx]}" style="width:{size}px;height:{size}px;object-fit:contain;vertical-align:middle;"{GT}'
    return ""

def asset_img(idx, size=62, extra_style=""):
    pool = assets if assets else stickers
    if pool and 0 <= idx < len(pool):
        return f'{LT}img src="data:image/png;base64,{pool[idx]}" style="width:{size}px;height:{size}px;object-fit:contain;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.14));{extra_style}"{GT}'
    return ""
if "members" not in st.session_state:
    st.session_state.members = [
        {"name": "팀장님", "color": "#FFB7B2", "sticker_idx": 0},
        {"name": "보람", "color": "#B5EAD7", "sticker_idx": 7},
        {"name": "가영", "color": "#FFF5BA", "sticker_idx": 14},
    ]
if "archived_members" not in st.session_state:
    st.session_state.archived_members = dict()
if "schedules" not in st.session_state:
    t_str = date.today().strftime("%Y-%m-%d")
    st.session_state.schedules = {t_str: [{"start": "10:00", "end": "11:30", "title": "주간 업무 공유", "content": "월간 일정 점검", "assignees": ["팀장님", "보람", "가영"]}]}
if "selected_date" not in st.session_state:
    st.session_state.selected_date = date.today().strftime("%Y-%m-%d")
if "filter_member" not in st.session_state:
    st.session_state.filter_member = "전체"
if "cur_year" not in st.session_state:
    st.session_state.cur_year = 2026
if "cur_month" not in st.session_state:
    st.session_state.cur_month = datetime.today().month
if "picked_emo" not in st.session_state:
    st.session_state.picked_emo = 2

def sync_ym():
    st.session_state.cur_year = st.session_state.sb_year
    st.session_state.cur_month = st.session_state.sb_month

c1, c2, c3 = st.columns((1.3, 1.3, 7.4))
with c1:
    st.selectbox("연도", list(range(2024, 2031)), index=list(range(2024, 2031)).index(st.session_state.cur_year), format_func=lambda y: f"{y}년", key="sb_year", on_change=sync_ym, label_visibility="collapsed")
with c2:
    st.selectbox("월", list(range(1, 13)), index=st.session_state.cur_month - 1, format_func=lambda m: f"{m}월", key="sb_month", on_change=sync_ym, label_visibility="collapsed")

sel_year = st.session_state.cur_year
sel_month = st.session_state.cur_month

target_bg_path = ym_bg_map.get((sel_year, sel_month))
if not target_bg_path and bg_items:
    target_bg_path = bg_items[(sel_year * 12 + sel_month) % len(bg_items)][0]

current_bg_b64 = get_b64(target_bg_path)
bg_css = f'background-image:url("data:image/png;base64,{current_bg_b64}");background-size:cover;background-position:center;background-attachment:fixed;' if current_bg_b64 else "background-color:#FFF9FA;"

f_btn_css = ""
filter_opts = [{"name": "전체", "color": "#FFFFFF", "sticker_idx": 33}] + st.session_state.members
for idx, fm in enumerate(filter_opts):
    b64_i = stickers[fm["sticker_idx"]] if stickers and 0 <= fm["sticker_idx"] < len(stickers) else ""
    ic = f"background-image:url('data:image/png;base64,{b64_i}')!important;background-repeat:no-repeat!important;background-position:10px center!important;background-size:20px 20px!important;padding-left:34px!important;" if b64_i else ""
    f_btn_css += f".block-container div.st-key-fbtn_{idx} button{{background-color:{fm['color']}!important;{ic}}}"

css_str = (
    "@import url('https://googleapis.com');"
    "header[data-testid='stHeader']{background:transparent!important;}"
    "#MainMenu,footer,[data-testid='stDeployButton']{visibility:hidden!important;}"
    "[data-testid='stExpandSidebarButton'] button,[data-testid='stSidebarCollapseButton'] button,[data-testid='collapsedControl'] button{background-color:#FFE4E8!important;border:2.5px solid #FF5E7E!important;border-radius:12px!important;color:#D6336C!important;box-shadow:0 3px 10px rgba(255,94,126,0.35)!important;opacity:1!important;transform:scale(1.08);}"
    "[data-testid='stExpandSidebarButton'] button:hover,[data-testid='stSidebarCollapseButton'] button:hover,[data-testid='collapsedControl'] button:hover{background-color:#FFCCD5!important;border-color:#E03131!important;}"
    "[data-testid='stExpandSidebarButton'] svg,[data-testid='stSidebarCollapseButton'] svg,[data-testid='collapsedControl'] svg{fill:#D6336C!important;color:#D6336C!important;stroke-width:2.5px!important;}"
    f".stApp{{{bg_css}font-family:'Noto Sans KR',sans-serif;}}"
    "h1,h2,h3{font-family:'Jua',sans-serif!important;color:#5C4B51!important;}"
    ".block-container{background-color:rgba(255,255,255,0.78);border-radius:22px;padding:1.1rem 1.6rem!important;margin:0.8rem auto!important;border:2px solid rgba(255,196,214,0.85);max-width:1240px!important;width:84%!important;overflow:visible!important;}"
    "section[data-testid='stSidebar']{background-color:rgba(255,250,252,0.95);border-right:1px solid #E8D5DC;}"
    "section[data-testid='stSidebar'] button[kind='secondary'],section[data-testid='stSidebar'] button[kind='tertiary'],section[data-testid='stSidebar'] [data-testid='stPopover'] button{height:36px!important;min-height:36px!important;max-height:36px!important;padding:0 10px!important;border-radius:11px!important;border:1.5px solid #FFB7B2!important;background:#FFF5F7!important;display:inline-flex!important;align-items:center!important;justify-content:center!important;}"
    "section[data-testid='stSidebar'] button[kind='secondary'] p,section[data-testid='stSidebar'] button[kind='tertiary'] p,section[data-testid='stSidebar'] [data-testid='stPopover'] button p{font-size:13px!important;font-weight:700!important;color:#4A3B40!important;margin:0!important;text-align:center!important;line-height:1.2!important;}"
    "section[data-testid='stSidebar'] [data-testid='stColorPicker'] > div{height:38px!important;}"
    ".cal-hdr{display:grid;grid-template-columns:repeat(7,1fr);background:#74A874;border-radius:10px;padding:7px 0;margin-bottom:5px;}"
    ".cal-hdr div{text-align:center;color:#FFF;font-family:'Jua',sans-serif;font-size:16px;border-right:1px solid rgba(255,255,255,0.4);}"
    ".cal-hdr div:last-child{border-right:none;}"
    ".block-container div[data-testid='stHorizontalBlock']{gap:6px!important;margin-bottom:-22px!important;}"
    ".block-container div[data-testid='stElementContainer']{margin-bottom:0!important;}"
    ".block-container button[kind='secondary'],.block-container button[kind='primary']{font-family:'Jua',sans-serif!important;border-radius:10px!important;width:100%!important;height:102px!important;min-height:102px!important;padding:7px 8px!important;display:flex!important;flex-direction:column!important;align-items:flex-start!important;justify-content:flex-start!important;text-align:left!important;margin-bottom:0!important;}"
    ".block-container button[kind='secondary']{border:1.5px solid #F3C6CF!important;background:rgba(255,255,255,0.95)!important;}"
    ".block-container button[kind='primary']{border:3.5px solid #FF5E7E!important;background:#FFF8FA!important;}"
    f".block-container button[kind='secondary'] {GT} div,.block-container button[kind='primary'] {GT} div{{width:100%!important;justify-content:flex-start!important;align-items:flex-start!important;}}"
    ".block-container button[kind='secondary'] p,.block-container button[kind='primary'] p{width:100%!important;text-align:left!important;margin:0!important;font-size:18px!important;font-weight:900!important;line-height:1.15!important;color:#5C4B51!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;}"
    ".block-container div[class*='st-key-day_sun_'] button p{color:#E53935!important;}"
    ".block-container div[class*='st-key-day_sat_'] button p{color:#1E88E5!important;}"
    ".cal-empty{height:102px;background:rgba(255,255,255,0.72);border:1.5px solid #F3C6CF;border-radius:10px;margin-bottom:0!important;display:flex;align-items:center;justify-content:center;}"
    ".cal-badges-overlay{position:relative;height:0;pointer-events:none;z-index:10;margin:0!important;padding:0!important;}"
    ".cal-badges-box{position:relative;top:-68px;left:8px;right:8px;display:flex;flex-wrap:wrap;gap:3px;}"
    ".block-container button[kind='tertiary']{height:32px!important;min-height:32px!important;padding:0 12px!important;border-radius:16px!important;font-size:13px!important;font-weight:700!important;color:#4A3B40!important;border:1.5px solid #5C4B51!important;background:#FFF!important;width:100%!important;box-shadow:0 1px 3px rgba(0,0,0,0.06)!important;}"
    ".block-container button[kind='tertiary'] p{font-size:13px!important;font-weight:700!important;color:#4A3B40!important;margin:0!important;text-align:center!important;}"
    "div.st-key-prev_m_btn{position:relative!important;left:-88px!important;top:245px!important;width:54px!important;height:0!important;z-index:999!important;}"
    "div.st-key-next_m_btn{position:relative!important;left:calc(100% + 34px)!important;top:245px!important;width:54px!important;height:0!important;z-index:999!important;}"
    "div.st-key-prev_m_btn button,div.st-key-next_m_btn button{width:54px!important;height:96px!important;min-height:96px!important;border-radius:22px!important;background:rgba(255,245,247,0.96)!important;border:2.5px solid #FF9AA2!important;padding:0!important;box-shadow:0 4px 14px rgba(0,0,0,0.15)!important;}"
    "div.st-key-prev_m_btn button:hover,div.st-key-next_m_btn button:hover{background:#FFE4E8!important;transform:scale(1.06);}"
    "div.st-key-prev_m_btn button p,div.st-key-next_m_btn button p{font-size:28px!important;font-weight:900!important;color:#5C4B51!important;}"
    + f_btn_css
    + ".badge{display:inline-flex;align-items:center;gap:3px;padding:1px 7px;border-radius:12px;font-size:11px;font-weight:700;color:#4A3B40;border:1.2px solid #5C4B51;line-height:1.3;}"
    ".detail-section-wrap{margin-top:26px;padding-top:12px;border-top:2px dashed #F3C6CF;}"
    ".detail-card{background:rgba(255,255,255,0.95);border:2px solid #F3C6CF;border-radius:16px;padding:22px 26px;min-height:145px;margin-bottom:10px;box-shadow:0 3px 10px rgba(0,0,0,0.04);}"
    ".detail-title{font-size:19px;font-weight:800;color:#3D3135;margin-bottom:12px;}"
    ".detail-body{font-size:16px;color:#4A3B40;line-height:1.7;white-space:pre-wrap;}"
)
st.markdown(tag("style", "", css_str), unsafe_allow_html=True)
with st.sidebar:
    st.markdown(tag("h3", "", f"{icon_img(8, 32)} 관련자 명단 관리"), unsafe_allow_html=True)
    with st.expander("➕ 새 관련자 추가", expanded=True):
        n_name = st.text_input("이름 / 직급", placeholder="예: 박대리")
        n_col = st.color_picker("배지 색상", "#E2F0CB")

        st.markdown("**이모티콘 직접 선택:**")
        max_emo = len(stickers) if stickers else 35
        nav_e1, nav_e2, nav_e3 = st.columns((1, 2.2, 1))
        with nav_e1:
            if st.button("◀", key="emo_prev", type="tertiary", use_container_width=True):
                st.session_state.picked_emo = (st.session_state.picked_emo - 1) % max_emo
                st.rerun()
        with nav_e2:
            st.markdown(tag("div", 'style="text-align:center;padding:2px;background:#FFF;border-radius:12px;border:1.5px solid #FFB7B2;"', icon_img(st.session_state.picked_emo, 44) + f" #{st.session_state.picked_emo + 1}"), unsafe_allow_html=True)
        with nav_e3:
            if st.button("▶", key="emo_next", type="tertiary", use_container_width=True):
                st.session_state.picked_emo = (st.session_state.picked_emo + 1) % max_emo
                st.rerun()

        with st.popover("🖼️ 전체 이모티콘 한눈에 보고 고르기", use_container_width=True):
            for row_i in range(0, max_emo, 5):
                e_cols = st.columns(5, gap="small")
                for col_i in range(5):
                    e_idx = row_i + col_i
                    if e_idx < max_emo:
                        with e_cols[col_i]:
                            st.markdown(tag("div", 'style="text-align:center;"', icon_img(e_idx, 34)), unsafe_allow_html=True)
                            if st.button(f"{e_idx+1}", key=f"pick_e_{e_idx}", type="tertiary", use_container_width=True):
                                st.session_state.picked_emo = e_idx
                                st.rerun()

        preview_name = n_name if n_name else "미리보기"
        preview_badge = tag("span", f'class="badge" style="background:{n_col};font-size:13px;padding:3px 10px;"', f'{icon_img(st.session_state.picked_emo, 22)} {preview_name}')
        st.markdown(f"생성될 버튼: {preview_badge}", unsafe_allow_html=True)

        if st.button("✨ 명단에 등록", use_container_width=True):
            if n_name and not any(m["name"] == n_name for m in st.session_state.members):
                st.session_state.members.append({"name": n_name, "color": n_col, "sticker_idx": st.session_state.picked_emo})
                st.session_state.archived_members.pop(n_name, None)
                st.rerun()
            else:
                st.warning("이름을 입력하거나 중복되지 않게 해주세요.")

    st.markdown("**등록된 명단:**")
    m_html = "".join([tag("span", f'class="badge" style="background:{m["color"]};margin:2px 3px 2px 0;"', f'{icon_img(m["sticker_idx"], 18)} {m["name"]}') for m in st.session_state.members])
    st.markdown(m_html, unsafe_allow_html=True)

    with st.expander("🗑️ 관련자 삭제"):
        if not st.session_state.members:
            st.caption("삭제할 관련자가 없습니다.")
        else:
            del_target = st.selectbox("삭제할 대상 선택", [m["name"] for m in st.session_state.members], key="del_member_sel")
            if st.button("선택한 관련자 삭제", type="tertiary", use_container_width=True):
                target_obj = next((m for m in st.session_state.members if m["name"] == del_target), None)
                has_past = any(del_target in sch.get("assignees", list()) for d_list in st.session_state.schedules.values() for sch in d_list)
                st.session_state.members = [m for m in st.session_state.members if m["name"] != del_target]
                if has_past and target_obj:
                    st.session_state.archived_members[del_target] = target_obj
                else:
                    st.session_state.archived_members.pop(del_target, None)
                if st.session_state.filter_member == del_target:
                    st.session_state.filter_member = "전체"
                st.rerun()

    st.divider()
    st.markdown(tag("h3", "", f"{icon_img(33, 32)} 새 일정 등록"), unsafe_allow_html=True)
    st.info(f"선택 날짜: **{st.session_state.selected_date}**")
    with st.form("add_form", clear_on_submit=True):
        t1, t2 = st.columns(2)
        s_t = t1.time_input("시작", datetime.strptime("09:00", "%H:%M").time())
        e_t = t2.time_input("종료", datetime.strptime("10:00", "%H:%M").time())
        ttl = st.text_input("업무 제목")
        cnt = st.text_area("상세 내용")
        sel_a = [m["name"] for i, m in enumerate(st.session_state.members) if st.checkbox(m["name"], key=f"c_{i}")]
        if st.form_submit_button("일정 저장"):
            if ttl and sel_a:
                st.session_state.schedules.setdefault(st.session_state.selected_date, list()).append({"start": s_t.strftime("%H:%M"), "end": e_t.strftime("%H:%M"), "title": ttl, "content": cnt, "assignees": sel_a})
                st.rerun()
m_idx = ((sel_month - 1) * 3) % 35
t_col, f_col = st.columns((5.0, 5.0))
with t_col:
    st.markdown(tag("div", 'style="display:flex;align-items:center;gap:10px;margin-bottom:10px;"', icon_img(m_idx, 44) + tag("h1", 'style="margin:0;font-size:24px;"', f"경영지원팀 {sel_year}년 {sel_month}월 일정표")), unsafe_allow_html=True)
with f_col:
    f_cols = st.columns(len(filter_opts), gap="small")
    for idx, fm in enumerate(filter_opts):
        with f_cols[idx]:
            opt = fm["name"]
            lbl = f"✓ {opt}" if st.session_state.filter_member == opt else opt
            if st.button(lbl, key=f"fbtn_{idx}", type="tertiary", use_container_width=True):
                st.session_state.filter_member = opt
                st.rerun()

if st.button("◀", key="prev_m_btn", type="tertiary"):
    if st.session_state.cur_month == 1:
        st.session_state.cur_month = 12
        st.session_state.cur_year = max(2024, st.session_state.cur_year - 1)
    else:
        st.session_state.cur_month -= 1
    st.rerun()

if st.button("▶", key="next_m_btn", type="tertiary"):
    if st.session_state.cur_month == 12:
        st.session_state.cur_month = 1
        st.session_state.cur_year = min(2030, st.session_state.cur_year + 1)
    else:
        st.session_state.cur_month += 1
    st.rerun()

st.markdown(tag("div", 'class="cal-hdr"', "".join([tag("div", "", d) for d in ("SUN","MON","TUE","WED","THU","FRI","SAT")])), unsafe_allow_html=True)
kr_hol = holidays.KR(years=sel_year)
calendar.setfirstweekday(calendar.SUNDAY)
cal_mat = calendar.monthcalendar(sel_year, sel_month)

m_map = dict(st.session_state.archived_members)
for m in st.session_state.members:
    m_map[m["name"]] = m

today_s = date.today().strftime("%Y-%m-%d")
cur_f = st.session_state.filter_member
pool_len = len(assets) if assets else (len(stickers) if stickers else 1)
empty_slot_counter = 0

for wk_idx, wk in enumerate(cal_mat):
    cols = st.columns(7, gap="small")
    for idx, d_num in enumerate(wk):
        with cols[idx]:
            if d_num == 0:
                a_idx = ((sel_month - 1) * 5 + empty_slot_counter) % pool_len
                rot = -8 if empty_slot_counter % 2 == 0 else 8
                empty_slot_counter += 1
                st.markdown(tag("div", 'class="cal-empty"', asset_img(a_idx, 68, f"transform:rotate({rot}deg);opacity:0.95;")), unsafe_allow_html=True)
            else:
                c_dt = date(sel_year, sel_month, d_num)
                c_str = c_dt.strftime("%Y-%m-%d")
                is_hol = c_dt in kr_hol
                h_name = clean_holiday_name(kr_hol.get(c_dt, ""))
                top_l = f"{d_num} {h_name}".strip() + (" *" if c_str == st.session_state.selected_date else "")
                if idx == 0 or is_hol:
                    role = "sun"
                elif idx == 6:
                    role = "sat"
                else:
                    role = "wkd"

                if st.button(top_l, key=f"day_{role}_{c_str}", type=("primary" if c_str == today_s else "secondary"), use_container_width=True):
                    st.session_state.selected_date = c_str
                    st.rerun()

                d_sch = st.session_state.schedules.get(c_str, list())
                if cur_f != "전체":
                    d_sch = [s for s in d_sch if cur_f in s["assignees"]]
                act_m = list()
                for s in d_sch:
                    for p in s["assignees"]:
                        if (cur_f == "전체" or p == cur_f) and p not in act_m:
                            act_m.append(p)
                b_html = "".join([tag("span", f'class="badge" style="background:{m_map.get(p, dict()).get("color", "#EEE")};"', f'{icon_img(m_map.get(p, dict()).get("sticker_idx", 0), 15)} {p}') for p in act_m])
                st.markdown(tag("div", 'class="cal-badges-overlay"', tag("div", 'class="cal-badges-box"', b_html)), unsafe_allow_html=True)

num_weeks = len(cal_mat)
cal_h = num_weeks * 106
edge_idx1 = ((sel_month - 1) * 5 + empty_slot_counter) % pool_len
edge_idx2 = ((sel_month - 1) * 5 + empty_slot_counter + 1) % pool_len
deco = (
    tag("div", f'style="position:absolute;top:-{cal_h + 36}px;right:-24px;"', asset_img(edge_idx1, 66, "transform:rotate(10deg);"))
    + tag("div", 'style="position:absolute;top:-28px;left:-24px;"', asset_img(edge_idx2, 66, "transform:rotate(-10deg);"))
)
st.markdown(tag("div", 'style="position:relative;height:0;width:100%;pointer-events:none;z-index:20;"', deco), unsafe_allow_html=True)

sel_d = st.session_state.selected_date
st.markdown(tag("div", 'class="detail-section-wrap"', tag("h3", 'style="margin:0 0 10px 0;"', f"{icon_img(9, 36)} {sel_d} 세부 업무 일정")), unsafe_allow_html=True)

s_list = st.session_state.schedules.get(sel_d, list())
if cur_f != "전체":
    s_list = [s for s in s_list if cur_f in s["assignees"]]
if not s_list:
    st.markdown(tag("div", 'class="detail-card" style="display:flex;align-items:center;color:#7A666D;font-size:16px;"', f"{icon_img(12, 36)}&nbsp; 등록된 일정이 없습니다. 왼쪽 사이드바에서 일정을 등록해보세요!"), unsafe_allow_html=True)
else:
    for i, it in enumerate(sorted(s_list, key=lambda x: x["start"])):
        a_col, b_col = st.columns((8.8, 1.2))
        badges = "".join([tag("span", f'class="badge" style="background:{m_map.get(p, dict()).get("color", "#EEE")};margin-left:8px;font-size:13px;padding:3px 10px;"', f'{icon_img(m_map.get(p, dict()).get("sticker_idx", 0), 20)} {p}') for p in it["assignees"]])
        card_html = tag("div", 'class="detail-card"', tag("div", 'class="detail-title"', f"⏰ {it['start']} ~ {it['end']} &nbsp;|&nbsp; {it['title']} {badges}") + tag("div", 'class="detail-body"', it["content"] if it["content"] else "상세 내용 없음"))
        a_col.markdown(card_html, unsafe_allow_html=True)
        with b_col:
            st.markdown('<div style="height:45px;"></div>', unsafe_allow_html=True)
            if st.button("🗑️ 삭제", key=f"del_{sel_d}_{i}", type="tertiary", use_container_width=True):
                st.session_state.schedules[sel_d].remove(it)
                st.rerun()
