import streamlit as st
import json, os, datetime, requests, base64
import pandas as pd

st.set_page_config(page_title="KRX 종목발굴", layout="wide")
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

# --- 디자인 ---
st.markdown("""
<style>
.english-top { font-size:13px !important; letter-spacing:3px; color:#a0a0a0; margin:0 0 8px 0 !important; padding-left:12px !important; }
.big-title-link { font-size:52px !important; font-weight:800; color:white !important; text-decoration:none !important; line-height:1.1; display:block; margin:2px 0 16px 0 !important; padding:0 0 4px 0 !important; cursor:default !important; }
.big-title-link:hover { color:white !important; text-decoration:none !important; cursor:default !important; }
.sub-title { font-size:15px !important; color:#a0a0a0; margin:0; }
.count-line { font-size:16px; margin:10px 0 44px 0 !important; }
.date-text { font-size:18px; font-weight:600; white-space:nowrap; margin-top:10px !important; margin-bottom:14px !important; padding-top:0 !important; }
.footer { text-align:center; color:#888; font-size:13px; margin-top:40px; }
div[data-testid="stVerticalBlock"], div[data-testid="column"], div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
}
.stock-card {
    background: transparent !important;
    border: 1px solid #3a3a3a;
    border-radius: 12px;
    padding: 14px 14px 20px 14px;
    margin-bottom: 16px;
}
.card-name-row { display:flex; align-items:center; flex-wrap:nowrap; line-height:1.4; margin-bottom:10px !important; padding-bottom:0; }
.card-pattern-row { margin-top:0 !important; margin-bottom:14px !important; line-height:1.7 !important; font-size:15px !important; font-weight:500; }
.card-reason { margin-top:2px !important; margin-bottom:14px !important; line-height:1.6 !important; color:#d0d0d0; font-size:13px; font-weight:400; }
.card-meta { margin-top:4px !important; margin-bottom:6px !important; padding-bottom:6px !important; line-height:1.6 !important; color:#d0d0d0 !important; font-size:13px !important; font-weight:400 !important; overflow: visible !important; }
div[data-testid="stHorizontalBlock"] { gap: 0px !important; }
div[data-testid="column"] { padding-left: 1px !important; padding-right: 1px !important; }
hr { margin: 2px 0 !important; }
div[data-testid="stDivider"] { margin: 6px 0 6px 0 !important; padding: 0 !important; }
div[data-testid="stVerticalBlock"] { gap: 0.2rem !important; }
.naver-inline {
    display: inline-flex !important; align-items: center !important; justify-content: center !important;
    height: 24px !important; min-height: 24px !important; padding: 1px 8px !important; font-size: 12px !important;
    border: 1px solid #555 !important; border-radius: 6px !important; color: white !important;
    background: transparent !important; text-decoration: none !important; white-space: nowrap !important; margin-left: 12px !important;
}
.naver-inline:hover { border-color: #ffcc00 !important; color: #ffcc00 !important; text-decoration: none !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { border: 1px solid #3a3a3a !important; border-radius: 12px !important; background: transparent !important; margin-bottom: 16px !important; overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] > div { background: transparent !important; padding: 14px 14px 20px 14px !important; overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] > div > div { overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] button,
div[data-testid="stVerticalBlockBorderWrapper"] div button,
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stButton"] button,
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stBaseButton-secondary"],
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stBaseButton-primary"],
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stBaseButton-secondary"],
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stBaseButton-primary"] {
    height: 21px !important; min-height: 21px !important; max-height: 21px !important;
    padding-top: 0px !important; padding-bottom: 0px !important; padding-left: 6px !important; padding-right: 6px !important;
    font-size: 12px !important; line-height: 21px !important; white-space: nowrap !important;
    box-sizing: border-box !important; margin: 0 !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stButton"],
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stElementContainer"] {
    height: 21px !important; min-height: 21px !important; max-height: 21px !important;
    margin: 0 !important; padding: 0 !important;
}
.small-record-btn button {
    height: 19px !important; min-height: 19px !important; padding: 0 8px !important;
    font-size: 11px !important; line-height: 1 !important; white-space: nowrap !important;
}
div[data-testid="stFileUploader"] { width: 100% !important; }
div[data-testid="stFileUploader"] label { display: none !important; }
div[data-testid="stFileUploader"] small { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stCaptionContainer"] { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzoneInstructions"] { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stMarkdownContainer"] { display: none !important; }
div[data-testid="stFileUploader"] section {
    background: #262730 !important;
    border: 1px solid #555 !important;
    border-radius: 8px !important;
    padding: 0 !important; min-height: 38px !important; height: 38px !important;
    display: flex !important; justify-content: center !important; align-items: center !important;
    position: relative !important; overflow: hidden !important;
}
div[data-testid="stFileUploader"] section > div { width: 100% !important; display: flex !important; justify-content: center !important; align-items: center !important; }
div[data-testid="stFileUploader"] section > div > div { width: 100% !important; display: flex !important; justify-content: center !important; }
div[data-testid="stFileUploader"] section p, div[data-testid="stFileUploader"] section svg { display: none !important; }
div[data-testid="stFileUploader"] section button {
    width: 100% !important; height: 36px !important; min-height: 36px !important;
    background: #262730 !important; border: none !important;
    color: transparent !important; font-size: 0 !important;
    display: flex !important; justify-content: center !important; align-items: center !important;
    position: relative !important; overflow: visible !important;
}
div[data-testid="stFileUploader"] section button span { display: none !important; }
div[data-testid="stFileUploader"] section button::after {
    content: "매매일지 업로드";
    color: #FFCC00 !important;
    font-size: 14px !important; font-weight: 600 !important;
    position: absolute !important; left: 50% !important; top: 50% !important;
    transform: translate(-50%, -50%) !important;
    white-space: nowrap !important;
    pointer-events: none !important;
    display: block !important; visibility: visible !important;
}
div[data-testid="stFileUploader"] section button:hover::after { color: #FFFFFF !important; }
</style>
""", unsafe_allow_html=True)

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")

GITHUB_OWNER = "808vbn-collab"
GITHUB_REPO = "krx-data"
GITHUB_BRANCH = "main"
GITHUB_JOURNAL_PATH = "data/journal.json"

FEE_RATE = 0.00015
TAX_RATE = 0.0018

def get_github_token():
    try:
        t = st.secrets.get("GITHUB_TOKEN", "")
        if t:
            return t
    except:
        pass
    return os.environ.get("GITHUB_TOKEN", "")

def save_journal_to_github(journal):
    token = get_github_token()
    if not token:
        return False, "토큰 없음"
    if GITHUB_OWNER.startswith("여기에"):
        return False, "깃허브 아이디, 저장소 이름 안 바뀜"
    try:
        url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/contents/{GITHUB_JOURNAL_PATH}"
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        sha = None
        r = requests.get(url, headers=headers, params={"ref": GITHUB_BRANCH}, timeout=10)
        if r.status_code == 200:
            sha = r.json().get("sha")
        content = json.dumps(journal, ensure_ascii=False, indent=2)
        b64 = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        payload = {"message": "매매일지 저장", "content": b64, "branch": GITHUB_BRANCH}
        if sha:
            payload["sha"] = sha
        for attempt in range(3):
            r2 = requests.put(url, headers=headers, json=payload, timeout=15)
            if r2.status_code in (200, 201):
                return True, "성공"
            if r2.status_code == 409:
                r3 = requests.get(url, headers=headers, params={"ref": GITHUB_BRANCH}, timeout=10)
                if r3.status_code == 200:
                    payload["sha"] = r3.json().get("sha")
                    continue
            return False, f"깃허브 저장 실패 {r2.status_code}"
        return False, "재시도 실패"
    except Exception as e:
        return False, str(e)

def load_json(name):
    p = os.path.join(DATA_DIR, name)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except:
            return None
    return None

def load_readme_section4():
    for fname in ["README.md", "readme.md"]:
        p = os.path.join(BASE, fname)
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    txt = f.read()
                idx = txt.find("4. 패턴 및 배점 기준")
                if idx == -1:
                    return None
                rest = txt[idx:]
                end = len(rest)
                for marker in ["\n## ", "\n# ", "\n### 5", "\n## 5", "\n5. "]:
                    pos = rest.find(marker, 10)
                    if pos != -1:
                        end = min(end, pos)
                sec = rest[:end].strip()
                lines = sec.splitlines()
                lines = [l for l in lines if "4. 패턴 및 배점 기준" not in l]
                sec = "\n".join(lines).strip()
                for bad in [
                    "패턴기준 버튼 안에 있는 패턴 1~5 내용. 이게 제일 중요해. 이건 네 규칙이니까.",
                    "이게 제일 중요해.",
                    "이건 네 규칙이니까.",
                    "이건 네 규칙",
                ]:
                    sec = sec.replace(bad, "")
                return sec
            except:
                return None
    return None

def load_journal():
    if os.path.exists(JOURNAL_PATH):
        try:
            with open(JOURNAL_PATH, encoding="utf-8") as f:
                data = json.load(f)
                for e in data:
                    if "buy_qty" not in e and "qty" in e:
                        e["buy_qty"] = e.get("qty", 0)
                        e["buy_price"] = int(e.get("amount", 0) / e["qty"]) if e.get("qty") else 0
                        e["buy_amount"] = e.get("amount", 0)
                        e["sell_price"] = 0; e["sell_qty"] = 0; e["sell_amount"] = 0
                return data
        except:
            return []
    return []

def save_journal(journal):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(JOURNAL_PATH, "w", encoding="utf-8") as f:
            json.dump(journal, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"journal 저장 실패: {e}")
    ok, msg = save_journal_to_github(journal)
    if not ok:
        print(f"깃허브 저장 실패: {msg}")
    return ok

def parse_name_code(text):
    text = (text or "").strip()
    if " (" in text and text.endswith(")"):
        name = text.split(" (")[0].strip()
        code = text.split(" (")[1][:-1].strip()
        return name, code
    return text, ""

@st.cache_data(ttl=600, show_spinner=False)
def fetch_today_price(code):
    try:
        r = requests.get(f"https://polling.finance.naver.com/api/realtime?query=SERVICE_ITEM:{code}", headers={"User-Agent":"Mozilla/5.0"}, timeout=4)
        d = r.json().get("datas", [])
        if d:
            nv = d[0].get("nv", 0) or 0
            return int(nv)
    except:
        return 0
    return 0

@st.cache_data(ttl=600, show_spinner=False)
def fetch_kospi():
    try:
        r = requests.get("https://polling.finance.naver.com/api/realtime?query=SERVICE_INDEX:KOSPI", headers={"User-Agent":"Mozilla/5.0"}, timeout=4)
        d = r.json().get("datas", [])
        if d:
            nv = d[0].get("nv", 0) or 0
            cr = d[0].get("cr", 0) or 0
            return float(nv), float(cr)
    except:
        return 0, 0
    return 0, 0

@st.cache_data(ttl=600, show_spinner=False)
def fetch_market_indices():
    try:
        url = "https://polling.finance.naver.com/api/realtime?query=SERVICE_INDEX:KOSPI,SERVICE_INDEX:KOSDAQ,SERVICE_INDEX:KPI200,SERVICE_EXCHANGE:USD_KRW"
        r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=5)
        datas = r.json().get("datas", [])
        keys = ["KOSPI", "KOSDAQ", "KPI200", "USD_KRW"]
        out = {}
        for i, key in enumerate(keys):
            if i < len(datas):
                d = datas[i]
                out[key] = {"price": float(d.get("nv", 0) or 0), "change": float(d.get("cv", 0) or 0), "rate": float(d.get("cr", 0) or 0)}
            else:
                out[key] = {"price": 0, "change": 0, "rate": 0}
        return out
    except:
        return {}

result = load_json("result.json")
hist = load_json("discovery_history.json") or []
details = load_json("discovery_details.json") or []

name_map = {}
if result and result.get("stocks"):
    for s in result["stocks"]:
        name_map[s["name"]] = s

PATTERN_INFO = {
    "P1": ("횡보 후 장대양봉", 72),
    "P2": ("전고점 돌파 후 N자형 상승", 78),
    "P3": ("쌍바닥 형성 후 상승", 85),
    "P4": ("볼린저 스퀴즈", 76),
    "P5": ("엔벨로프 하단 반등", 70),
}
PATTERN_OPTIONS = [f"{k} · {v[0]}" for k, v in PATTERN_INFO.items()]

if "menu" not in st.session_state:
    st.session_state.menu = "발굴"
if "journal" not in st.session_state:
    st.session_state.journal = load_journal()
if "prev_j_name" not in st.session_state:
    st.session_state.prev_j_name = ""
if "j_name" not in st.session_state:
    st.session_state.j_name = ""
if "j_code" not in st.session_state:
    st.session_state.j_code = ""
if "j_pattern" not in st.session_state:
    st.session_state.j_pattern = PATTERN_OPTIONS[1]
if "j_score" not in st.session_state:
    st.session_state.j_score = 78
if "clear_after_add" not in st.session_state:
    st.session_state.clear_after_add = False
if "stop_loss" not in st.session_state:
    st.session_state.stop_loss = 0
if "target_price" not in st.session_state:
    st.session_state.target_price = 0
if "prev_buy_for_sl" not in st.session_state:
    st.session_state.prev_buy_for_sl = 0
if "show_pattern_detail" not in st.session_state:
    st.session_state.show_pattern_detail = False

if st.session_state.get("clear_after_add"):
    for k in ["j_name","j_code","buy_price","buy_qty","sell_price","sell_qty","j_memo","j_date","stop_loss","target_price","prev_buy_for_sl"]:
        if k in st.session_state:
            del st.session_state[k]
    st.session_state.prev_j_name = ""
    st.session_state.j_pattern = PATTERN_OPTIONS[1]
    st.session_state.j_score = 78
    st.session_state.stop_loss = 0
    st.session_state.target_price = 0
    st.session_state.prev_buy_for_sl = 0
    st.session_state.clear_after_add = False

if st.session_state.get("j_name", "") != st.session_state.prev_j_name:
    st.session_state.prev_j_name = st.session_state.get("j_name", "")
    base_name, _ = parse_name_code(st.session_state.get("j_name", ""))
    auto = name_map.get(base_name) if base_name else None
    if auto:
        st.session_state.j_code = auto["code"]
        expected = f"{base_name} ({auto['code']})"
        if st.session_state.get("j_name", "") != expected:
            st.session_state.j_name = expected
        pat = auto["pattern"]
        st.session_state.j_pattern = f"{pat} · {PATTERN_INFO.get(pat, ('', 0))[0]}"
        st.session_state.j_score = auto.get("score", PATTERN_INFO.get(pat, ('', 0))[1])

@st.dialog("매매일지 입력", width="small")
def journal_dialog():
    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
    dc, nc = st.columns([1, 1.8], gap="small")
    with dc:
        j_date = st.date_input("날짜", datetime.date.today(), key="j_date")
    with nc:
        st.text_input("종목명(종목코드)", key="j_name", placeholder="예: 멀티캠퍼스 (067280)")
    pc, sc = st.columns([1.3, 0.7], gap="small")
    with pc:
        st.selectbox("해당패턴", PATTERN_OPTIONS, key="j_pattern")
    with sc:
        st.number_input("패턴점수", min_value=0, max_value=100, key="j_score", disabled=True)
    bc1, bc2, bc3 = st.columns(3, gap="small")
    with bc1:
        buy_price = st.number_input("매수가", min_value=0, value=0, key="buy_price")
    with bc2:
        buy_qty = st.number_input("매수수량", min_value=0, value=0, key="buy_qty")
    with bc3:
        buy_amount = int(buy_price) * int(buy_qty)
        st.text_input("매수금액", value=f"{buy_amount:,}", key=f"buy_amt_{buy_price}_{buy_qty}", disabled=True)
    sc1, sc2, sc3 = st.columns(3, gap="small")
    with sc1:
        sell_price = st.number_input("매도가", min_value=0, value=0, key="sell_price")
    with sc2:
        sell_qty = st.number_input("매도수량", min_value=0, value=0, key="sell_qty")
    with sc3:
        sell_amount = int(sell_price) * int(sell_qty)
        st.text_input("매도금액", value=f"{sell_amount:,}", key=f"sell_amt_{sell_price}_{sell_qty}", disabled=True)
    if buy_price != st.session_state.get("prev_buy_for_sl", 0):
        st.session_state.stop_loss = int(buy_price * 0.95) if buy_price else 0
        st.session_state.target_price = int(buy_price * 1.10) if buy_price else 0
        st.session_state.prev_buy_for_sl = buy_price
    sl_c, tg_c = st.columns(2, gap="small")
    with sl_c:
        stop_loss = st.number_input("손절가 (-5%)", min_value=0, key="stop_loss")
    with tg_c:
        target_price = st.number_input("익절가 (+10%)", min_value=0, key="target_price")
    j_memo = st.text_input("메모", key="j_memo", placeholder="직접 입력")
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2, gap="small")
    with c1:
        if st.button("기록추가", use_container_width=True, type="primary"):
            pat_code = st.session_state.j_pattern.split(" ·")[0] if " · " in st.session_state.j_pattern else st.session_state.j_pattern
            base_name, code_from_name = parse_name_code(st.session_state.j_name)
            final_code = code_from_name or st.session_state.j_code
            if base_name and final_code:
                new_entry = {
                    "date": str(j_date),
                    "name": base_name,
                    "code": final_code,
                    "pattern": pat_code,
                    "pattern_score": int(st.session_state.j_score),
                    "buy_price": int(buy_price), "buy_qty": int(buy_qty), "buy_amount": int(buy_amount),
                    "sell_price": int(sell_price), "sell_qty": int(sell_qty), "sell_amount": int(sell_amount),
                    "stop_loss": int(stop_loss), "target_price": int(target_price),
                    "memo": j_memo,
                }
                st.session_state.journal.append(new_entry)
                ok = save_journal(st.session_state.journal)
                if not ok:
                    st.warning("로컬에는 저장됐는데, 깃허브 저장은 실패했어. 토큰이랑 아이디, 저장소 이름 확인해봐.")
                st.session_state.clear_after_add = True
                st.session_state.menu = "매매일지"
                st.rerun()
            else:
                st.warning("종목명을 입력해요. 예: 멀티캠퍼스")
    with c2:
        if st.button("닫기", use_container_width=True):
            st.session_state.menu = "매매일지"
            st.rerun()

@st.dialog("발굴 기록", width="large")
def history_dialog():
    # 1번: 팝업 전체 넓이를 줄임 + 카드 사이 공백 0으로
    st.markdown("""
    <style>
    div[data-testid="stDialog"] > div { width: 480px !important; max-width: 480px !important; }
    div[data-testid="stDialog"] div[data-testid="stHorizontalBlock"] { gap: 0px !important; }
    </style>
    """, unsafe_allow_html=True)
    seen = {}
    for source in [details, hist]:
        if isinstance(source, list):
            for entry in source:
                if not isinstance(entry, dict):
                    continue
                d = entry.get("date", "")
                stocks_list = entry.get("stocks") or entry.get("items") or []
                if stocks_list and isinstance(stocks_list, list):
                    for s in stocks_list:
                        if not isinstance(s, dict):
                            continue
                        code = s.get("code", "")
                        if d and code:
                            seen[(d, code)] = {"date": d, "code": code, "name": s.get("name",""), "pattern": s.get("pattern",""), "pattern_name": s.get("pattern_name",""), "score": s.get("score", 0)}
                elif "code" in entry:
                    code = entry.get("code", "")
                    if d and code:
                        seen[(d, code)] = {"date": d, "code": code, "name": entry.get("name",""), "pattern": entry.get("pattern",""), "pattern_name": entry.get("pattern_name",""), "score": entry.get("score", 0)}
    if result and result.get("stocks"):
        d = result.get("date", "")
        for s in result["stocks"]:
            if s.get("code"):
                seen[(d, s["code"])] = {"date": d, "code": s["code"], "name": s.get("name",""), "pattern": s.get("pattern",""), "pattern_name": s.get("pattern_name",""), "score": s.get("score", 0)}
    has_1204 = any(v["date"] == "2026-12-04" for v in seen.values())
    if not has_1204:
        for e in st.session_state.get("journal", []):
            if e.get("date") == "2026-12-04":
                code = e.get("code", "")
                if code and ("2026-12-04", code) not in seen:
                    pat = e.get("pattern", "")
                    sc = e.get("pattern_score", PATTERN_INFO.get(pat, ("", 0))[1])
                    seen[("2026-12-04", code)] = {"date": "2026-12-04", "code": code, "name": e.get("name",""), "pattern": pat, "pattern_name": PATTERN_INFO.get(pat, ("", 0))[0], "score": sc}
    if not seen:
        st.write("아직 기록이 없어요.")
        if st.button("닫기", use_container_width=True):
            st.rerun()
        return
    all_items = sorted(seen.values(), key=lambda x: x["date"], reverse=True)
    dates_sorted = sorted(set(x["date"] for x in all_items), reverse=True)
    for d in dates_sorted:
        st.markdown(f"**{d}**", unsafe_allow_html=True)
        group = [x for x in all_items if x["date"] == d]
        for i in range(0, len(group), 2):
            # 1번: 두 카드 사이 공백 0 - flex gap 0, 카드끼리 딱 붙음
            row_html = "<div style='display:flex; gap:0; width:100%; margin-bottom:10px;'>"
            for j in range(2):
                idx = i + j
                if idx < len(group):
                    it = group[idx]
                    row_html += f"<div style='width:50%; box-sizing:border-box; padding:0; margin:0;'><div style='border:1px solid #3a3a3a; border-radius:10px; padding:8px 10px; background:transparent; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; display:flex; align-items:center; gap:5px; box-sizing:border-box; margin:0;'><span style='font-size:13px; font-weight:700; white-space:nowrap;'>{it['name']} ({it['code']})</span><span style='font-size:13px; white-space:nowrap;'>{it['pattern']}</span><span style='font-size:13px; color:#ffcc00; font-weight:600; white-space:nowrap;'>{it['score']}점</span></div></div>"
                else:
                    row_html += "<div style='width:50%;'></div>"
            row_html += "</div>"
            st.markdown(row_html, unsafe_allow_html=True)
        st.divider()
    if st.button("닫기", use_container_width=True):
        st.rerun()

try:
    qp = st.query_params
    if qp.get("refresh") == "1":
        st.cache_data.clear()
        st.query_params.clear()
        st.session_state.menu = "발굴"
        st.rerun()
except:
    pass

col_title, col_menu = st.columns([1.2, 2.8], vertical_alignment="bottom")
with col_title:
    st.markdown('<div class="english-top notranslate" translate="no">STOCK SCREENER</div>', unsafe_allow_html=True)
    st.markdown('<div class="big-title-link notranslate" translate="no">KRX 종목발굴</div>', unsafe_allow_html=True)
with col_menu:
    _, b1, g1, b2, g2, b3, g3, b4, g4, b5, g5, b6 = st.columns([1.6, 1.25, 0.15, 1.25, 0.15, 1.25, 0.15, 1.25, 0.15, 1.25, 0.15, 1.25], vertical_alignment="bottom", gap="small")
    with b1:
        if st.button("종목발굴", use_container_width=True):
            st.session_state.menu = "발굴"
    with b2:
        if st.button("오늘의 시장", use_container_width=True):
            st.session_state.menu = "시장"
    with b3:
        if st.button("최신데이터", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    with b4:
        if st.button("매매일지", use_container_width=True):
            st.session_state.menu = "매매일지"
            journal_dialog()
    with b5:
        if st.button("패턴성과", use_container_width=True):
            st.session_state.menu = "성과"
    with b6:
        if st.button("패턴기준", use_container_width=True):
            st.session_state.menu = "설명"

st.divider()

if st.session_state.menu == "발굴":
    if not result:
        st.markdown("<div style='text-align:center; margin-top:80px;'><h3>패턴에 맞는 종목이 없어요...</h3><p>오늘은 살 게 없다는 뜻이에요.</p></div>", unsafe_allow_html=True)
    else:
        date_str = result.get("date", "")
        stocks = result.get("stocks", [])
        counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1","P2","P3","P4","P5"]}
        kospi_price, kospi_cr = fetch_kospi()
        if kospi_price > 0:
            if kospi_cr <= -1.5:
                kospi_html = f"<span style='background:#4a1a1a; border:1px solid #ff5555; border-radius:8px; padding:6px 10px; font-size:15px; white-space:nowrap;'>⚠코스피 {kospi_cr:.2f}% 하락중 &nbsp;·&nbsp; 매수 주의</span>"
            elif kospi_cr <= -1.0:
                kospi_html = f"<span style='background:#3a331a; border:1px solid #ffcc00; border-radius:8px; padding:6px 10px; font-size:15px; white-space:nowrap;'>⚠코스피 {kospi_cr:.2f}% 하락중 &nbsp;·&nbsp; 주의 바람</span>"
            else:
                kospi_html = f"<span style='font-size:14px; color:#a0a0a0; white-space:nowrap;'>코스피 {kospi_cr:+.2f}%</span>"
            st.markdown(f"<div style='display:flex; align-items:center; flex-wrap:wrap; margin-top:10px; margin-bottom:14px;'><span style='font-size:18px; font-weight:600; white-space:nowrap;'>기준일 · {date_str}</span><span>&nbsp;&nbsp;&nbsp;</span>{kospi_html}</div>", unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="date-text">기준일 · {date_str}</div>', unsafe_allow_html=True)
        count_html = f'전체 · {len(stocks)}개&nbsp;&nbsp;(&nbsp;패턴1 · {counts["P1"]}개&nbsp;&nbsp;패턴2 · {counts["P2"]}개&nbsp;&nbsp;패턴3 · {counts["P3"]}개&nbsp;&nbsp;패턴4 · {counts["P4"]}개&nbsp;&nbsp;패턴5 · {counts["P5"]}개&nbsp;)'
        st.markdown(f'<div class="count-line">{count_html}</div>', unsafe_allow_html=True)
        if len(stocks) == 0:
            st.markdown("<div style='text-align:center; margin-top:80px;'><h3>패턴에 맞는 종목이 없어요...</h3><p>오늘은 살 게 없다는 뜻이에요.</p></div>", unsafe_allow_html=True)
        else:
            for i in range(0, len(stocks), 2):
                cols = st.columns(2, gap="small")
                for j in range(2):
                    idx = i + j
                    if idx >= len(stocks):
                        continue
                    s = stocks[idx]
                    with cols[j]:
                        with st.container(border=True):
                            hc1, hc2 = st.columns([2.8, 1.2], gap="small", vertical_alignment="center")
                            with hc1:
                                mark = " · KOSPI200" if s.get("is_kospi200") else ""
                                st.markdown(
                                    f"<div style='display:flex; align-items:center; gap:0px; flex-wrap:nowrap;'>"
                                    f"<span style='font-weight:700; white-space:nowrap;'>{s['name']} ({s['code']}){mark}</span>"
                                    f"<a href=\"https://finance.naver.com/item/main.naver?code={s['code']}\" target=\"_blank\" class=\"naver-inline\">NAVER</a>"
                                    f"</div>",
                                    unsafe_allow_html=True
                                )
                            with hc2:
                                w1, w2, w3 = st.columns([0.15, 0.7, 0.15], gap="small")
                                with w2:
                                    if st.button("매매하기", key=f"trade_{s['code']}", use_container_width=True):
                                        st.session_state.j_name = f"{s['name']} ({s['code']})"
                                        st.session_state.j_code = s["code"]
                                        st.session_state.prev_j_name = st.session_state.j_name
                                        st.session_state.j_pattern = f"{s['pattern']} · {s.get('pattern_name','')}"
                                        st.session_state.j_score = int(s.get("score", 0))
                                        st.session_state.clear_after_add = False
                                        st.session_state.menu = "매매일지"
                                        journal_dialog()
                            st.markdown(f'<div class="card-pattern-row">{s["pattern"]} · {s.get("pattern_name","")} · {s["score"]}점</div>', unsafe_allow_html=True)
                            st.markdown(f'<div class="card-reason">{s.get("reason","")}</div>', unsafe_allow_html=True)
                            st.markdown(f'<div class="card-meta">종가 {s.get("close",0)}원 &nbsp;|&nbsp; 등락률 {s.get("change_rate",0)}% &nbsp;|&nbsp; 거래량 {s.get("volume_ratio",0)}배</div>', unsafe_allow_html=True)

elif st.session_state.menu == "시장":
    st.markdown('<h3 style="margin:0 0 16px 0;">오늘의 시장</h3>', unsafe_allow_html=True)
    st.caption("네이버 실시간 지수 기준. 10분마다 새로고침돼. 장중에는 실시간, 장 끝나면 종가로 보여.")
    idx = fetch_market_indices()
    if not idx or idx.get("KOSPI", {}).get("price", 0) == 0:
        st.write("지금 시장 데이터를 못 가져왔어. 잠시 뒤에 오늘의 시장 버튼을 다시 눌러봐.")
    else:
        def _card(name, data, is_fx=False):
            price = data["price"]
            chg = data["change"]
            rate = data["rate"]
            if rate > 0:
                col = "#ff5555"
                arrow = "▲"
                sign = "+"
            elif rate < 0:
                col = "#5555ff"
                arrow = "▼"
                sign = ""
            else:
                col = "#a0a0a0"
                arrow = "–"
                sign = ""
            if is_fx:
                price_str = f"{price:,.1f}원"
                chg_str = f"{chg:+.1f}원"
            else:
                price_str = f"{price:,.2f}"
                chg_str = f"{chg:+.2f}"
            return f"""
            <div style='border:1px solid #3a3a3a; border-radius:12px; padding:16px 14px; background:transparent;'>
                <div style='font-size:15px; color:#a0a0a0; margin-bottom:8px;'>{name}</div>
                <div style='font-size:26px; font-weight:800; line-height:1.1; margin-bottom:8px;'>{price_str}</div>
                <div style='font-size:15px; color:{col}; font-weight:600;'>{arrow} {chg_str} ({sign}{rate:.2f}%)</div>
            </div>
            """
        c1, c2, c3, c4 = st.columns(4, gap="small")
        with c1:
            st.markdown(_card("코스피", idx.get("KOSPI", {})), unsafe_allow_html=True)
        with c2:
            st.markdown(_card("코스닥", idx.get("KOSDAQ", {})), unsafe_allow_html=True)
        with c3:
            st.markdown(_card("코스피200", idx.get("KPI200", {})), unsafe_allow_html=True)
        with c4:
            st.markdown(_card("달러 · 원", idx.get("USD_KRW", {}), is_fx=True), unsafe_allow_html=True)
        st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)
        kospi_rate = idx.get("KOSPI", {}).get("rate", 0)
        if kospi_rate <= -1.5:
            st.markdown(f"<div style='background:#4a1a1a; border:1px solid #ff5555; border-radius:8px; padding:10px 12px; font-size:15px;'>⚠코스피 {kospi_rate:.2f}% 하락중 &nbsp;·&nbsp; 매수 주의</div>", unsafe_allow_html=True)
        elif kospi_rate <= -1.0:
            st.markdown(f"<div style='background:#3a331a; border:1px solid #ffcc00; border-radius:8px; padding:10px 12px; font-size:15px;'>⚠코스피 {kospi_rate:.2f}% 하락중 &nbsp;·&nbsp; 주의 바람</div>", unsafe_allow_html=True)
        else:
            st.caption("코스피 -1% 이내라서 오늘은 경고 없어.")

elif st.session_state.menu == "매매일지":
    token_ok = bool(get_github_token()) and not GITHUB_OWNER.startswith("여기에")
    if token_ok:
        st.caption("깃허브 저장 연결됨. 기록하면 깃허브에도 같이 저장돼.")
    else:
        st.caption("깃허브 저장 안 연결됨. 로컬에만 저장돼. 토큰이랑 아이디, 저장소 이름 확인해봐.")
    up_col, down_col = st.columns(2, gap="small")
    with up_col:
        up = st.file_uploader("매매일지 업로드", type=["json"], key="journal_upload", label_visibility="collapsed")
        if up is not None:
            try:
                data = json.load(up)
                if isinstance(data, list):
                    st.session_state.journal = data
                    save_journal(data)
                    st.success("불러왔어요!")
                    st.rerun()
            except:
                st.error("백업 파일이 이상해요.")
    with down_col:
        j_json = json.dumps(st.session_state.journal, ensure_ascii=False, indent=2)
        st.download_button(
            "백업파일 다운로드",
            data=j_json.encode("utf-8"),
            file_name="journal_backup.json",
            mime="application/json",
            use_container_width=True,
            key="btn_backup_download"
        )
    groups = {}
    for idx, e in enumerate(st.session_state.journal):
        key = e.get("code", e.get("name"))
        if key not in groups:
            groups[key] = {"date": e.get("date",""), "last_date": e.get("date",""), "order": idx, "name": e.get("name",""), "code": e.get("code",""), "pattern": e.get("pattern",""),
                           "buy_qty": 0, "buy_amount": 0, "sell_qty": 0, "sell_amount": 0, "memo": e.get("memo",""),
                           "stop_loss": 0, "target_price": 0}
        g = groups[key]
        if e.get("date","") < g["date"]:
            g["date"] = e.get("date","")
        if e.get("date","") > g["last_date"]:
            g["last_date"] = e.get("date","")
        g["order"] = idx
        g["buy_qty"] += int(e.get("buy_qty", e.get("qty", 0)) or 0)
        g["buy_amount"] += int(e.get("buy_amount", e.get("amount", 0)) or 0)
        g["sell_qty"] += int(e.get("sell_qty", 0) or 0)
        g["sell_amount"] += int(e.get("sell_amount", 0) or 0)
        if e.get("memo"):
            g["memo"] = e.get("memo","")
        if e.get("stop_loss") and not g["stop_loss"]:
            g["stop_loss"] = int(e.get("stop_loss"))
        if e.get("target_price") and not g["target_price"]:
            g["target_price"] = int(e.get("target_price"))
    sorted_groups = sorted(groups.items(), key=lambda kv: (kv[1].get("last_date",""), kv[1].get("order",0)), reverse=True)
    def _w(vals, min_w=0.5, max_w=2.2, per_char=0.13):
        m = max([len(str(v)) for v in vals] + [1])
        return max(min_w, min(max_w, m * per_char + 0.3))
    if groups:
        gvals = [g for _, g in sorted_groups]
        date_w = _w([g["date"] for g in gvals] + ["날짜"], 0.9, 1.1, 0.09)
        name_w = _w([g["name"] for g in gvals] + ["종목"], 0.8, 1.8, 0.14)
        pat_w = _w([g["pattern"] for g in gvals] + ["패턴"], 0.5, 0.8, 0.12)
        qty_w = _w([f"{g['buy_qty']-g['sell_qty']}주" for g in gvals] + ["수량"], 0.5, 0.9, 0.12)
        buy_w = _w([f"{g['buy_amount']:,}원" for g in gvals] + ["매수금"], 0.8, 1.3, 0.11)
        stop_w = _w([f"{int(g['buy_amount']/g['buy_qty']*0.95) if g['buy_qty'] else 0:,}원" for g in gvals] + ["손절가"], 0.8, 1.2, 0.11)
        target_w = _w([f"{int(g['buy_amount']/g['buy_qty']*1.10) if g['buy_qty'] else 0:,}원" for g in gvals] + ["익절가"], 0.8, 1.2, 0.11)
        rate_w = _w(["수익률", "12.3%"], 0.6, 0.9, 0.11)
        profit_w = _w([f"{g['buy_amount']:,}원" for g in gvals] + ["수익금"], 0.8, 1.3, 0.11)
        memo_w = _w([g["memo"] for g in gvals] + ["메모"], 0.6, 2.0, 0.09)
        del_w = 0.5
        col_weights = [date_w, name_w, pat_w, qty_w, buy_w, stop_w, target_w, rate_w, profit_w, memo_w, del_w]
    else:
        col_weights = [1.0, 1.1, 0.6, 0.6, 0.9, 0.9, 0.9, 0.7, 0.9, 1.0, 0.5]
    h_cols = st.columns(col_weights, gap="small", vertical_alignment="center")
    headers = ["날짜", "종목", "패턴", "수량", "매수금", "손절가", "익절가", "수익률", "수익금", "메모", "삭제"]
    for hc, h in zip(h_cols, headers):
        with hc:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px; height:32px; font-weight:700;'>{h}</div>", unsafe_allow_html=True)
    st.markdown("<hr style='margin:2px 0;'>", unsafe_allow_html=True)
    for code, g in sorted_groups:
        avg_buy = g["buy_amount"] / g["buy_qty"] if g["buy_qty"] > 0 else 0
        remain = g["buy_qty"] - g["sell_qty"]
        if g.get("stop_loss"):
            stop_display = g["stop_loss"]
        else:
            stop_display = int(avg_buy * 0.95) if avg_buy else 0
        if g.get("target_price"):
            target_display = g["target_price"]
        else:
            target_display = int(avg_buy * 1.10) if avg_buy else 0
        buy_fee_total = g["buy_amount"] * FEE_RATE
        realized_net = 0
        if g["sell_qty"] > 0 and g["buy_qty"] > 0:
            cost_sold = avg_buy * g["sell_qty"]
            buy_fee_sold = buy_fee_total * (g["sell_qty"] / g["buy_qty"])
            sell_fee = g["sell_amount"] * FEE_RATE
            sell_tax = g["sell_amount"] * TAX_RATE
            realized_net = g["sell_amount"] - cost_sold - buy_fee_sold - sell_fee - sell_tax
        if remain > 0:
            cur_price = 0
            if result and result.get("stocks"):
                for s in result["stocks"]:
                    if s["code"] == code:
                        cur_price = s.get("close", 0)
                        break
            if not cur_price:
                cur_price = fetch_today_price(code)
            if cur_price > 0 and avg_buy > 0:
                cur_value = cur_price * remain
                buy_fee_remain = buy_fee_total * (remain / g["buy_qty"]) if g["buy_qty"] > 0 else 0
                sell_fee_remain = cur_value * FEE_RATE
                sell_tax_remain = cur_value * TAX_RATE
                unrealized_net = cur_value - (avg_buy * remain) - buy_fee_remain - sell_fee_remain - sell_tax_remain
                total_profit = realized_net + unrealized_net
                rate = (total_profit / g["buy_amount"] * 100) if g["buy_amount"] > 0 else 0
                rate_str = f"{rate:.1f}%"
                profit_str = f"{int(total_profit):,}원"
            else:
                total_profit = realized_net
                rate = (total_profit / g["buy_amount"] * 100) if g["buy_amount"] > 0 else 0
                rate_str = f"{rate:.1f}%"
                profit_str = f"{int(total_profit):,}원"
        else:
            total_profit = realized_net
            rate = (total_profit / g["buy_amount"] * 100) if g["buy_amount"] > 0 else 0
            rate_str = f"{rate:.1f}%"
            profit_str = f"{int(total_profit):,}원"
        r_cols = st.columns(col_weights, gap="small", vertical_alignment="center")
        with r_cols[0]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{g['date']}</div>", unsafe_allow_html=True)
        with r_cols[1]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{g['name']}</div>", unsafe_allow_html=True)
        with r_cols[2]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{g['pattern']}</div>", unsafe_allow_html=True)
        with r_cols[3]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{remain}주</div>", unsafe_allow_html=True)
        with r_cols[4]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{g['buy_amount']:,}원</div>", unsafe_allow_html=True)
        with r_cols[5]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{stop_display:,}원</div>", unsafe_allow_html=True)
        with r_cols[6]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{target_display:,}원</div>", unsafe_allow_html=True)
        with r_cols[7]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{rate_str}</div>", unsafe_allow_html=True)
        with r_cols[8]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{profit_str}</div>", unsafe_allow_html=True)
        with r_cols[9]:
            st.markdown(f"<div style='text-align:center; display:flex; align-items:center; justify-content:center; min-height:32px;'>{g['memo']}</div>", unsafe_allow_html=True)
        with r_cols[10]:
            if st.button("✕", key=f"del_{code}", use_container_width=True):
                st.session_state.journal = [e for e in st.session_state.journal if e.get("code") != code]
                save_journal(st.session_state.journal)
                st.rerun()
        st.markdown("<hr style='margin:2px 0;'>", unsafe_allow_html=True)
    st.caption(f"현재 {len(st.session_state.journal)}개 기록 저장됨. 수익률, 수익금은 수수료 0.015%, 거래세 0.18%를 뺀 실제 수익이야. 보유중 종목은 오늘 종가 기준으로 자동계산돼요. 분할 매수/매도는 같은 종목으로 자동 합쳐져요.")

elif st.session_state.menu == "성과":
    hdr1, hdr2 = st.columns([2.6, 1.0], vertical_alignment="center", gap="small")
    with hdr1:
        st.markdown('<h3 style="margin:0; padding:0; white-space:nowrap;">패턴성과 (26. 12. 1 ~ 오늘)</h3>', unsafe_allow_html=True)
    with hdr2:
        if st.button("발굴기록보기", use_container_width=True):
            history_dialog()
    st.caption("공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")
    st.caption("1일 = 발굴 다음 거래일 종가 기준 평균 수익률. 오늘 발굴된 건 내일 종가가 들어와야 뜸.")
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    price_map = {}
    discoveries = []
    for source in [details, hist]:
        if isinstance(source, list):
            for entry in source:
                if not isinstance(entry, dict):
                    continue
                d = entry.get("date", "")
                stocks_list = entry.get("stocks") or entry.get("items") or []
                if stocks_list and isinstance(stocks_list, list):
                    for s in stocks_list:
                        if not isinstance(s, dict):
                            continue
                        code = s.get("code", "")
                        close = s.get("close", 0) or 0
                        pat = s.get("pattern", "")
                        if d and code and close:
                            price_map[(d, code)] = int(close)
                            discoveries.append((d, code, pat, int(close)))
                elif "code" in entry:
                    code = entry.get("code", "")
                    close = entry.get("close", 0) or 0
                    pat = entry.get("pattern", "")
                    if d and code and close:
                        price_map[(d, code)] = int(close)
                        discoveries.append((d, code, pat, int(close)))
    today_date = result.get("date", "") if result else ""
    if result and result.get("stocks"):
        for s in result["stocks"]:
            if s.get("code") and s.get("close"):
                price_map[(today_date, s["code"])] = int(s["close"])
    seen = {}
    for d, code, pat, close in discoveries:
        seen[(d, code)] = (d, code, pat, close)
    discoveries = list(seen.values())
    dates_sorted = sorted(set(d for d, _, _, _ in discoveries))
    ret_by_pat = {}
    for d, code, pat, close in discoveries:
        if d not in dates_sorted:
            continue
        idx = dates_sorted.index(d)
        next_close = None
        if idx + 1 < len(dates_sorted):
            next_d = dates_sorted[idx + 1]
            next_close = price_map.get((next_d, code))
            if next_close is None and next_d == today_date:
                try:
                    next_close = fetch_today_price(code)
                except:
                    next_close = None
        else:
            if today_date and d != today_date:
                try:
                    next_close = fetch_today_price(code)
                except:
                    next_close = None
        if next_close and close:
            ret = (next_close - close) / close * 100
            if pat not in ret_by_pat:
                ret_by_pat[pat] = []
            ret_by_pat[pat].append(ret)
    if not hist and not discoveries:
        st.write("아직 저장된 기록이 없어요.")
    else:
        rows = []
        for p, name, rule in [
            ("P1","패턴1 · 횡보 후 장대양봉","30일 횡보 후 거래량 2배 장대양봉 돌파"),
            ("P2","패턴2 · 전고점 돌파 후 N자형 상승","전고점 돌파 후 눌림 지지 재상승"),
            ("P3","패턴3 · 쌍바닥 형성 후 상승","하락추세 중에 이중바닥을 형성하고 상승"),
            ("P4","패턴4 · 볼린저 스퀴즈","밴드 축소 후 오늘 상단 돌파"),
            ("P5","패턴5 · 엔벨로프 하단 반등","KOSPI200만, 하단 터치 후 반전"),
        ]:
            total = sum(h.get("counts",{}).get(p,0) for h in hist) if hist else sum(1 for _,_,pp,_ in discoveries if pp == p)
            vals = ret_by_pat.get(p, [])
            if vals:
                avg = sum(vals) / len(vals)
                one_day = f"{avg:+.1f}% ({len(vals)}개)"
                note = "1일 수익률 계산됨"
            else:
                one_day = "-"
                note = "데이터 쌓이는 중"
            rows.append({"패턴":name, "규칙":rule, "발생횟수":total, "1일":one_day, "5일":"-", "10일":"-", "20일":"-", "최고수익률":"-", "비고":note})
        st.markdown("""
        <style>
        .perf-table { width:100%; border-collapse: collapse; font-size:14px; }
        .perf-table th { text-align:center !important; background:#262730; color:white; padding:10px 6px; border-bottom:1px solid #444; font-weight:600; white-space:nowrap; }
        .perf-table td { padding:10px 6px; border-bottom:1px solid #333; vertical-align:middle; }
        .perf-table td.center { text-align:center !important; }
        .perf-table td.left { text-align:left; }
        .perf-table th:nth-child(1) { width:20%; }
        .perf-table th:nth-child(2) { width:27.3%; }
        .perf-table th:nth-child(3) { width:7%; }
        .perf-table th:nth-child(4) { width:7%; }
        .perf-table th:nth-child(5) { width:7%; }
        .perf-table th:nth-child(6) { width:7%; }
        .perf-table th:nth-child(7) { width:7%; }
        .perf-table th:nth-child(8) { width:7%; }
        .perf-table th:nth-child(9) { width:10.7%; }
        </style>
        """, unsafe_allow_html=True)
        perf_headers = ["패턴","규칙","발생횟수","1일","5일","10일","20일","최고","비고"]
        perf_html = '<table class="perf-table"><thead><tr>' + "".join([f"<th>{h}</th>" for h in perf_headers]) + "</tr></thead><tbody>"
        for r in rows:
            perf_html += "<tr>"
            perf_html += f"<td class='left'>{r['패턴']}</td>"
            perf_html += f"<td class='left'>{r['규칙']}</td>"
            perf_html += f"<td class='center'>{r['발생횟수']}</td>"
            perf_html += f"<td class='center'>{r['1일']}</td>"
            perf_html += f"<td class='center'>{r['5일']}</td>"
            perf_html += f"<td class='center'>{r['10일']}</td>"
            perf_html += f"<td class='center'>{r['20일']}</td>"
            perf_html += f"<td class='center'>{r['최고수익률']}</td>"
            perf_html += f"<td class='left'>{r['비고']}</td>"
            perf_html += "</tr>"
        perf_html += "</tbody></table>"
        st.markdown(perf_html, unsafe_allow_html=True)

else:
    t1, t2, t3 = st.columns([1.4, 1.8, 4.8], vertical_alignment="center", gap="medium")
    with t1:
        st.markdown('<h3 style="margin:0; padding:0; white-space:nowrap;">패턴기준</h3>', unsafe_allow_html=True)
    with t2:
        btn_label = "자세히 보기 접기" if st.session_state.show_pattern_detail else "자세히 보기"
        if st.button(btn_label, key="btn_pattern_detail"):
            st.session_state.show_pattern_detail = not st.session_state.show_pattern_detail
            st.rerun()
    with t3:
        st.markdown("")
    st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:16px; line-height:1.6;'><b>공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.</b></div>", unsafe_allow_html=True)
    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴1 · 횡보 후 장대양봉</b>: 30일 박스에서 횡보하다 거래량 터지며 장대양봉으로 돌파</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴2 · 전고점 돌파 후 N자형 상승</b>: 전고점 뚫고 눌렸다가 다시 올라갈 때</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴3 · 쌍바닥 형성 후 상승</b>: 하락추세 중에 이중바닥을 형성하고 상승</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴4 · 볼린저 스퀴즈</b>: 밴드가 좁아졌다가 오늘 위로 뚫을 때</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴5 · 엔벨로프 하단 반등</b>: KOSPI200만, 엔벨로프 하단에서 반전 양봉</div>", unsafe_allow_html=True)
    if st.session_state.show_pattern_detail:
        st.divider()
        readme_sec = load_readme_section4()
        if readme_sec:
            st.markdown(readme_sec)

st.markdown("""
<style>
div[data-testid="stVerticalBlockBorderWrapper"] button {
    height: 21px !important; min-height: 21px !important; max-height: 21px !important;
    padding-top: 0px !important; padding-bottom: 0px !important;
    font-size: 12px !important; line-height: 21px !important;
}
div[data-testid="stFileUploader"] small, div[data-testid="stFileUploader"] [data-testid="stCaptionContainer"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="footer">Stock Screener © 2026 Daehyung. All rights reserved.</div>', unsafe_allow_html=True)
