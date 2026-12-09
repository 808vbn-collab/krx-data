import streamlit as st
import json, os, datetime, requests, base64
import pandas as pd

st.set_page_config(page_title="KRX 종목발굴", layout="wide")
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

st.markdown("""
<style>
.english-top { font-size:13px !important; letter-spacing:3px; color:#a0a0a0; margin:0 0 8px 0 !important; padding-left:12px !important; }
.big-title-link { font-size:52px !important; font-weight:800; color:white !important; text-decoration:none !important; line-height:1.1; display:block; margin:2px 0 16px 0 !important; padding:0 0 4px 0 !important; cursor:default !important; }
.big-title-link:hover { color:white !important; text-decoration:none !important; cursor:default !important; }
.sub-title { font-size:15px !important; color:#a0a0a0; margin:0; }
.count-line { font-size:16px; margin:10px 0 44px 0 !important; }
.date-text { font-size:18px; font-weight:600; white-space:nowrap; margin-top:10px !important; margin-bottom:14px !important; padding-top:0 !important; }
.footer { text-align:center; color:#888; font-size:13px; margin-top:40px; }
div[data-testid="stVerticalBlock"], div[data-testid="column"], div[data-testid="stHorizontalBlock"] { background: transparent !important; }
.stock-card { background: transparent !important; border: 1px solid #3a3a3a; border-radius: 12px; padding: 14px 14px 20px 14px; margin-bottom: 16px; }
.card-name-row { display:flex; align-items:center; flex-wrap:nowrap; line-height:1.4; margin-bottom:10px !important; padding-bottom:0; }
.card-pattern-row { margin-top:0 !important; margin-bottom:14px !important; line-height:1.7 !important; font-size:15px !important; font-weight:500; }
.card-reason { margin-top:2px !important; margin-bottom:14px !important; line-height:1.6 !important; color:#d0d0d0; font-size:13px; font-weight:400; }
.card-meta { margin-top:4px !important; margin-bottom:6px !important; padding-bottom:6px !important; line-height:1.6 !important; color:#d0d0d0 !important; font-size:13px !important; font-weight:400 !important; overflow: visible !important; }
div[data-testid="stHorizontalBlock"] { gap: 0px !important; }
div[data-testid="column"] { padding-left: 1px !important; padding-right: 1px !important; }
hr { margin: 2px 0 !important; }
div[data-testid="stDivider"] { margin: 6px 0 6px 0 !important; padding: 0 !important; }
div[data-testid="stVerticalBlock"] { gap: 0.2rem !important; }
.naver-inline { display: inline-flex !important; align-items: center !important; justify-content: center !important; height: 24px !important; min-height: 24px !important; padding: 1px 8px !important; font-size: 12px !important; border: 1px solid #555 !important; border-radius: 6px !important; color: white !important; background: transparent !important; text-decoration: none !important; white-space: nowrap !important; margin-left: 12px !important; }
.naver-inline:hover { border-color: #ffcc00 !important; color: #ffcc00 !important; text-decoration: none !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { border: 1px solid #3a3a3a !important; border-radius: 12px !important; background: transparent !important; margin-bottom: 16px !important; overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] > div { background: transparent !important; padding: 14px 14px 20px 14px !important; overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] > div > div { overflow: visible !important; }
div[data-testid="stVerticalBlockBorderWrapper"] button, div[data-testid="stVerticalBlockBorderWrapper"] div button, div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stButton"] button, div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stBaseButton-secondary"], div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stBaseButton-primary"], div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stBaseButton-secondary"], div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stBaseButton-primary"] { height: 21px !important; min-height: 21px !important; max-height: 21px !important; padding-top: 0px !important; padding-bottom: 0px !important; padding-left: 6px !important; padding-right: 6px !important; font-size: 12px !important; line-height: 21px !important; white-space: nowrap !important; box-sizing: border-box !important; margin: 0 !important; }
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stButton"], div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stElementContainer"] { height: 21px !important; min-height: 21px !important; max-height: 21px !important; margin: 0 !important; padding: 0 !important; }
.small-record-btn button { height: 19px !important; min-height: 19px !important; padding: 0 8px !important; font-size: 11px !important; line-height: 1 !important; white-space: nowrap !important; }
div[data-testid="stFileUploader"] { width: 100% !important; }
div[data-testid="stFileUploader"] label { display: none !important; }
div[data-testid="stFileUploader"] small { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stCaptionContainer"] { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzoneInstructions"] { display: none !important; }
div[data-testid="stFileUploader"] [data-testid="stMarkdownContainer"] { display: none !important; }
div[data-testid="stFileUploader"] section { background: #262730 !important; border: 1px solid #555 !important; border-radius: 8px !important; padding: 0 !important; min-height: 38px !important; height: 38px !important; display: flex !important; justify-content: center !important; align-items: center !important; position: relative !important; overflow: hidden !important; }
div[data-testid="stFileUploader"] section > div { width: 100% !important; display: flex !important; justify-content: center !important; align-items: center !important; }
div[data-testid="stFileUploader"] section > div > div { width: 100% !important; display: flex !important; justify-content: center !important; }
div[data-testid="stFileUploader"] section p, div[data-testid="stFileUploader"] section svg { display: none !important; }
div[data-testid="stFileUploader"] section button { width: 100% !important; height: 36px !important; min-height: 36px !important; background: #262730 !important; border: none !important; color: transparent !important; font-size: 0 !important; display: flex !important; justify-content: center !important; align-items: center !important; position: relative !important; overflow: visible !important; }
div[data-testid="stFileUploader"] section button span { display: none !important; }
div[data-testid="stFileUploader"] section button::after { content: "매매일지 업로드"; color: #FFCC00 !important; font-size: 14px !important; font-weight: 600 !important; position: absolute !important; left: 50% !important; top: 50% !important; transform: translate(-50%, -50%) !important; white-space: nowrap !important; pointer-events: none !important; display: block !important; visibility: visible !important; }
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
YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0"}
START_DATE = "2026-12-04"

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

def load_json_from_github(name):
    try:
        url = f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{GITHUB_REPO}/{GITHUB_BRANCH}/data/{name}"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            return r.json()
    except:
        pass
    return None

def load_json(name):
    g = load_json_from_github(name)
    if g is not None:
        return g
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
                lines = [l for l in lines if "패턴기준 버튼 안에 있는 패턴" not in l]
                lines = [l for l in lines if "이게 제일 중요해" not in l]
                lines = [l for l in lines if "이건 네 규칙이니까" not in l]
                sec = "\n".join(lines).strip()
                return sec
            except:
                return None
    return None

def load_journal():
    g = load_json_from_github("journal.json")
    if isinstance(g, list):
        return g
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

def has_hangul(s):
    return any("\uac00" <= c <= "\ud7a3" for c in (s or ""))

_ticker_cache = {}

def yahoo_symbol(code):
    code = str(code).strip().zfill(6)
    if code in _ticker_cache:
        return _ticker_cache[code]
    for suffix in [".KS", ".KQ"]:
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}{suffix}?range=1d&interval=1d"
            r = requests.get(url, headers=YAHOO_HEADERS, timeout=5)
            j = r.json()
            if j.get("chart", {}).get("result"):
                sym = f"{code}{suffix}"
                _ticker_cache[code] = sym
                return sym
        except:
            continue
    sym = f"{code}.KS"
    _ticker_cache[code] = sym
    return sym

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_korean_name(code):
    try:
        sym = yahoo_symbol(code)
        url = f"https://query1.finance.yahoo.com/v6/finance/quote?symbols={sym}&lang=ko-KR"
        r = requests.get(url, headers=YAHOO_HEADERS, timeout=5)
        j = r.json()
        res = j.get("quoteResponse", {}).get("result", [])
        if res:
            nm = res[0].get("shortName") or res[0].get("longName") or res[0].get("displayName") or ""
            if nm:
                return nm
    except:
        return ""
    return ""

def enrich_korean_name(code, name):
    name = (name or "").strip()
    if name and has_hangul(name):
        return name
    kr = fetch_korean_name(code) if code else ""
    if kr:
        return kr
    return name if name else code

@st.cache_data(ttl=600, show_spinner=False)
def fetch_today_price(code):
    try:
        sym = yahoo_symbol(code)
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d"
        r = requests.get(url, headers=【entity-YAHOO¦canonical_name=Yahoo】_HEADERS, timeout=5)
        j = r.json()
        result = j.get("chart", {}).get("result", [])
        if result:
            meta = result[0].get("meta", {})
            price = meta.get("regularMarketPrice") or meta.get("previousClose") or 0
            if price:
                return int(price)
            closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
            closes = [c for c in closes if c is not None]
            if closes:
                return int(closes[-1])
    except:
        return 0
    return 0

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_daily_closes(code):
    try:
        sym = yahoo_symbol(code)
        end = datetime.datetime.now() + datetime.timedelta(days=2)
        start = end - datetime.timedelta(days=45)
        p1 = int(start.timestamp())
        p2 = int(end.timestamp())
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d"
        r = requests.get(url, headers=YAHOO_HEADERS, timeout=6)
        j = r.json()
        result = j.get("chart", {}).get("result", [])
        if not result:
            return {}
        ts_list = result[0].get("timestamp", []) or []
        closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", []) or []
        out = {}
        for ts, cl in zip(ts_list, closes):
            if ts is None or cl is None:
                continue
            dt_kst = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc) + datetime.timedelta(hours=9)
            d_str = dt_kst.strftime("%Y-%m-%d")
            out[d_str] = int(round(float(cl)))
        return out
    except:
        return {}

@st.cache_data(ttl=60, show_spinner=False)
def fetch_market_all():
    def _one(sym_encoded):
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym_encoded}?range=5d&interval=1d"
            r = requests.get(url, headers=YAHOO_HEADERS, timeout=5)
            j = r.json()
            result = j.get("chart", {}).get("result", [])
            if result:
                meta = result[0].get("meta", {})
                price = meta.get("regularMarketPrice", 0) or 0
                prev = meta.get("chartPreviousClose", 0) or meta.get("previousClose", 0) or 0
                if price and prev:
                    return float(price), (price - prev) / prev * 100
                if price:
                    return float(price), 0.0
        except:
            return 0, 0
        return 0, 0
    kospi_p, kospi_c = _one("%5EKS11")
    kosdaq_p, kosdaq_c = _one("%5EKQ11")
    usd_p, usd_c = _one("KRW%3DX")
    dow_p, dow_c = _one("%5EDJI")
    nasdaq_p, nasdaq_c = _one("%5EIXIC")
    return {"kospi_price": kospi_p, "kospi_chg": kospi_c, "kosdaq_price": kosdaq_p, "kosdaq_chg": kosdaq_c, "usdkrw": usd_p, "usdkrw_chg": usd_c, "dow_price": dow_p, "dow_chg": dow_c, "nasdaq_price": nasdaq_p, "nasdaq_chg": nasdaq_c}

@st.fragment(run_every=60)
def render_market_line(date_str):
    m = fetch_market_all()
    market_text = f"[코스피 {m['kospi_chg']:+.2f}% &nbsp;·&nbsp; 코스닥 {m['kosdaq_chg']:+.2f}% &nbsp;·&nbsp; 환율 {m['usdkrw']:,.0f}원 &nbsp;·&nbsp; 다우 {m['dow_chg']:+.2f}% &nbsp;·&nbsp; 나스닥 {m['nasdaq_chg']:+.2f}%]"
    st.markdown(f"<div style='display:flex; align-items:center; flex-wrap:wrap; margin-top:10px; margin-bottom:14px;'><span style='font-size:18px; font-weight:600; white-space:nowrap;'>기준일 · {date_str}</span><span>&nbsp;&nbsp;&nbsp;&nbsp;</span><span style='font-size:15px; color:#d0d0d0; white-space:nowrap;'>{market_text}</span></div>", unsafe_allow_html=True)

result = load_json("result.json")
hist = load_json("discovery_history.json") or []
details = load_json("discovery_details.json") or []

name_map = {}
if result and result.get("stocks"):
    for s in result["stocks"]:
        name_map[s["name"]] = s

PATTERN_INFO = {
    "P1": ("횡보 후 장대양봉", 0),
    "P2": ("전고점 돌파 후 N자형 상승", 0),
    "P3": ("쌍바닥 형성 후 상승", 0),
    "P4": ("볼린저 스퀴즈", 0),
    "P5": ("엔벨로프 하단 반등", 0),
}
PATTERN_OPTIONS = [f"{k} · {v[0]}" for k, v in PATTERN_INFO.items()]

if "menu" not in st.session_state:
    st.session_state.menu = "발굴"
if st.session_state.menu == "시장":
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
    st.session_state.j_score = 0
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
if "show_history" not in st.session_state:
    st.session_state.show_history = False

if st.session_state.get("clear_after_add"):
    for k in ["j_name","j_code","buy_price","buy_qty","sell_price","sell_qty","j_memo","j_date","stop_loss","target_price","prev_buy_for_sl"]:
        if k in st.session_state:
            del st.session_state[k]
    st.session_state.prev_j_name = ""
    st.session_state.j_pattern = PATTERN_OPTIONS[1]
    st.session_state.j_score = 0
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
                new_entry = {"date": str(j_date), "name": base_name, "code": final_code, "pattern": pat_code, "pattern_score": int(st.session_state.j_score), "buy_price": int(buy_price), "buy_qty": int(buy_qty), "buy_amount": int(buy_amount), "sell_price": int(sell_price), "sell_qty": int(sell_qty), "sell_amount": int(sell_amount), "stop_loss": int(stop_loss), "target_price": int(target_price), "memo": j_memo}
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

def collect_all_discoveries(include_journal=True):
    seen = {}
    def _add(d, code, name, pat, score, close):
        if not d or not code:
            return
        if d < START_DATE:
            return
        code = str(code).strip()
        name = enrich_korean_name(code, (name or "").strip())
        seen[(d, code)] = {"date": d, "code": code, "name": name, "pattern": pat or "", "score": score or 0, "close": close or 0}
    for source in [details, hist]:
        if isinstance(source, list):
            for entry in source:
                if not isinstance(entry, dict):
                    continue
                d = entry.get("date", "")
                if d and d < START_DATE:
                    continue
                stocks_list = entry.get("stocks") or entry.get("items") or []
                if stocks_list and isinstance(stocks_list, list):
                    for s in stocks_list:
                        if isinstance(s, str):
                            _add(d, s, "", "", 0, 0)
                        elif isinstance(s, dict):
                            _add(d, s.get("code",""), s.get("name","") or s.get("stock_name","") or s.get("종목명",""), s.get("pattern",""), s.get("score", 0), s.get("close", 0) or 0)
                elif "code" in entry:
                    _add(d, entry.get("code",""), entry.get("name","") or entry.get("stock_name",""), entry.get("pattern",""), entry.get("score", 0), entry.get("close", 0) or 0)
    if result and result.get("stocks"):
        d = result.get("date", "")
        if not d or d >= START_DATE:
            for s in result["stocks"]:
                if s.get("code"):
                    _add(d, s["code"], s.get("name",""), s.get("pattern",""), s.get("score", 0), s.get("close", 0) or 0)
    if include_journal:
        for e in st.session_state.get("journal", []):
            d = e.get("date","")
            if d and d < START_DATE:
                continue
            code = e.get("code","")
            if d and code and (d, code) not in seen:
                pat = e.get("pattern","")
                sc = e.get("pattern_score", PATTERN_INFO.get(pat, ("", 0))[1])
                _add(d, code, e.get("name",""), pat, sc, e.get("buy_price", 0) or 0)
            elif d and code:
                if not seen[(d, code)]["name"] or not has_hangul(seen[(d, code)]["name"]):
                    seen[(d, code)]["name"] = enrich_korean_name(code, e.get("name",""))
    return list(seen.values())

def render_history_inline():
    all_items = collect_all_discoveries(include_journal=True)
    if not all_items:
        st.write("아직 기록이 없어요.")
        return
    all_items = sorted(all_items, key=lambda x: x["date"], reverse=True)
    dates_sorted = sorted(set(x["date"] for x in all_items), reverse=True)
    for d in dates_sorted:
        group = [x for x in all_items if x["date"] == d]
        st.markdown(f"**{d} ({len(group)}개)**")
        for i in range(0, len(group), 2):
            cols = st.columns(2, gap="small")
            for j in range(2):
                idx = i + j
                if idx >= len(group):
                    continue
                it = group[idx]
                with cols[j]:
                    disp_name = it.get("name") or it.get("code")
                    st.markdown(
                        f'<div class="notranslate" translate="no" style="border:1px solid #3a3a3a; border-radius:10px; padding:12px 12px; margin-bottom:10px; display:flex; align-items:center; justify-content:space-between; gap:10px; white-space:nowrap; overflow:hidden; background:transparent; min-height:44px;">'
                        f'<span style="font-size:14px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{disp_name} ({it["code"]})</span>'
                        f'<span style="font-size:14px; white-space:nowrap; display:flex; align-items:center; gap:8px;"><span>{it["pattern"]} &nbsp;<span style="color:#ffcc00; font-weight:600;">{it["score"]}점</span></span><a href="https://finance.naver.com/item/main.naver?code={it["code"]}" target="_blank" class="naver-inline" style="margin-left:2px !important;">NAVER</a></span>'
                        f'</div>',
                        unsafe_allow_html=True
                    )
        st.divider()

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
    _, b1, g1, b2, g2, b3, g3, b4, g4, b5 = st.columns([1.6, 1.25, 0.15, 1.25, 0.15, 1.25, 0.15, 1.25, 0.15, 1.25], vertical_alignment="bottom", gap="small")
    with b1:
        if st.button("종목발굴", use_container_width=True):
            st.session_state.menu = "발굴"
    with b2:
        if st.button("최신데이터", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    with b3:
        if st.button("매매일지", use_container_width=True):
            st.session_state.menu = "매매일지"
            journal_dialog()
    with b4:
        if st.button("패턴성과", use_container_width=True):
            st.session_state.menu = "성과"
    with b5:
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
        render_market_line(date_str)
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
                                st.markdown(f"<div style='display:flex; align-items:center; gap:0px; flex-wrap:nowrap;'><span style='font-weight:700; white-space:nowrap;'>{s['name']} ({s['code']}){mark}</span><a href=\"https://finance.naver.com/item/main.naver?code={s['code']}\" target=\"_blank\" class=\"naver-inline\">NAVER</a></div>", unsafe_allow_html=True)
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

elif st.session_state.menu == "매매일지":
    token_ok = bool(get_github_token())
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
        st.download_button("백업파일 다운로드", data=j_json.encode("utf-8"), file_name="journal_backup.json", mime="application/json", use_container_width=True, key="btn_backup_download")
    groups = {}
    for idx, e in enumerate(st.session_state.journal):
        key = e.get("code", e.get("name"))
        if key not in groups:
            groups[key] = {"date": e.get("date",""), "last_date": e.get("date",""), "order": idx, "name": e.get("name",""), "code": e.get("code",""), "pattern": e.get("pattern",""), "buy_qty": 0, "buy_amount": 0, "sell_qty": 0, "sell_amount": 0, "memo": e.get("memo",""), "stop_loss": 0, "target_price": 0}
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
        st.markdown('<h3 style="margin:0; padding:0; white-space:nowrap;">패턴성과 (26. 12. 4 ~ 오늘)</h3>', unsafe_allow_html=True)
    with hdr2:
        btn_label = "발굴기록 접기" if st.session_state.show_history else "발굴기록보기"
        if st.button(btn_label, use_container_width=True):
            st.session_state.show_history = not st.session_state.show_history
            st.rerun()
    st.caption("공통 규칙: 조건 하나라도 빠지면 제외. 패턴을 통과해도 아래 5개 중 하나라도 미달이면 탈락. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")
    st.caption("공통 거래 조건: 당일 거래대금 5억 이상 · 당일 거래량 3만주 이상 · 20일 평균 거래량 3만주 이상 · 20일 평균 거래대금 5억 이상 · 시가총액 500억 이상")
    st.caption("1일 = 발굴 다음 거래일 야후 일봉 종가 기준 평균 수익률, 수수료 세금 제외. 오늘 발굴된 건 내일 종가가 들어와야 뜸.")
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    all_disc_perf = collect_all_discoveries(include_journal=False)
    hist_counts_by_date = {}
    for h in hist:
        if isinstance(h, dict) and h.get("date") and isinstance(h.get("counts"), dict):
            if h["date"] < START_DATE:
                continue
            hist_counts_by_date[h["date"]] = h["counts"]
    disc_by_date_pat = {}
    for x in all_disc_perf:
        key = (x["date"], x["pattern"])
        disc_by_date_pat[key] = disc_by_date_pat.get(key, 0) + 1
    all_dates = set(hist_counts_by_date.keys()) | set(x["date"] for x in all_disc_perf)
    all_dates = {d for d in all_dates if d >= START_DATE}
    ret_by_pat = {}
    detail_rows = []
    for x in all_disc_perf:
        d = x["date"]
        code = x["code"]
        pat = x["pattern"]
        closes = fetch_daily_closes(code)
        disc_close = closes.get(d, 0) or x["close"] or 0
        if not disc_close:
            continue
        sorted_dates = sorted([dt for dt in closes.keys() if dt > d])
        if not sorted_dates:
            continue
        next_d = sorted_dates[0]
        next_close = closes.get(next_d, 0)
        if not next_close:
            continue
        ret = (next_close - disc_close) / disc_close * 100
        if pat not in ret_by_pat:
            ret_by_pat[pat] = []
        ret_by_pat[pat].append(ret)
        detail_rows.append({"date": d, "next_date": next_d, "name": x["name"], "code": code, "pattern": pat, "disc_close": disc_close, "next_close": next_close, "ret": ret})
    rows = []
    for p, name, rule in [
        ("P1","패턴1 · 횡보 후 장대양봉","30일 횡보 후 거래량 1.8배 장대양봉 돌파"),
        ("P2","패턴2 · 전고점 돌파 후 N자형 상승","전고점 돌파 후 눌림 지지 재상승"),
        ("P3","패턴3 · 쌍바닥 형성 후 상승","저점 차이 2% 이내, 가운데 봉우리 15% 이상, 목선 3% 돌파, 거래량 1.5배 이상"),
        ("P4","패턴4 · 볼린저 스퀴즈","밴드폭 평균 0.08 이하, 상단 1% 돌파, 거래량 1.5배 이상"),
        ("P5","패턴5 · 엔벨로프 하단 반등","KOSPI200만, 하단 터치 후 반전"),
    ]:
        total = 0
        for dt in all_dates:
            hc = hist_counts_by_date.get(dt, {}).get(p, 0) or 0
            dc = disc_by_date_pat.get((dt, p), 0)
            total += max(hc, dc)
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
    if detail_rows:
        with st.expander("계산 확인 - 종목별 1일 수익률 (야후 일봉 종가)", expanded=False):
            detail_rows_sorted = sorted(detail_rows, key=lambda x: (x["date"], x["name"]))
            for dr in detail_rows_sorted:
                st.write(f"{dr['date']} -> {dr['next_date']} | {dr['name']} ({dr['code']}) {dr['pattern']} | 발굴 종가 {dr['disc_close']:,}원 -> 다음 종가 {dr['next_close']:,}원 = {dr['ret']:+.2f}%")
            st.caption("이 숫자를 야후 파이낸스 일봉 차트 종가랑 직접 대조해봐. 안 맞으면 종목명을 알려줘.")
    if st.session_state.show_history:
        st.divider()
        st.markdown("### 발굴 기록")
        st.caption("12/4부터만 보여. 한 줄에 2개씩, 한 카드에 종목명 (코드) 패턴 점수 NAVER야.")
        render_history_inline()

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
    st.markdown("<div style='font-size:16px; line-height:1.6;'><b>공통 규칙: 조건 하나라도 빠지면 제외. 패턴을 통과해도 아래 5개 중 하나라도 미달이면 탈락. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.</b></div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-top:8px;'>공통 거래 조건: 당일 거래대금 5억 이상 · 당일 거래량 3만주 이상 · 20일 평균 거래량 3만주 이상 · 20일 평균 거래대금 5억 이상 · 시가총액 500억 이상</div>", unsafe_allow_html=True)
    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴1 · 횡보 후 장대양봉</b>: 30일 박스에서 횡보하다 거래량 터지며 장대양봉으로 돌파</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴2 · 전고점 돌파 후 N자형 상승</b>: 전고점 뚫고 눌렸다가 다시 올라갈 때</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴3 · 쌍바닥 형성 후 상승</b>: 저점 차이 2% 이내, 가운데 봉우리 15% 이상, 목선 3% 돌파, 거래량 1.5배 이상, 상승 1% 이상</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴4 · 볼린저 스퀴즈</b>: 밴드폭 평균 0.08 이하, 10일 중 5일 이상 좁음, 상단 1% 돌파, 거래량 1.5배 이상, 상승 1% 이상</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:15px; line-height:1.8; margin-bottom:14px;'>- <b>패턴5 · 엔벨로프 하단 반등</b>: KOSPI200만, 엔벨로프 하단에서 반전 양봉</div>", unsafe_allow_html=True)
    if st.session_state.show_pattern_detail:
        st.divider()
        readme_sec = load_readme_section4()
        if readme_sec:
            st.markdown(readme_sec)

st.markdown("""
<style>
div[data-testid="stVerticalBlockBorderWrapper"] button { height: 21px !important; min-height: 21px !important; max-height: 21px !important; padding-top: 0px !important; padding-bottom: 0px !important; font-size: 12px !important; line-height: 21px !important; }
div[data-testid="stFileUploader"] small, div[data-testid="stFileUploader"] [data-testid="stCaptionContainer"] { display: none !important; }
</style>
""", unsafe_allow_html=True)
st.markdown('<div class="footer">Stock Screener © 2026 Daehyung. All rights reserved.</div>', unsafe_allow_html=True)
