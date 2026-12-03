import streamlit as st
import json, os, datetime
import pandas as pd

st.set_page_config(page_title="KRX 종목발굴", layout="wide")

# --- 디자인 ---
st.markdown("""
<style>
.english-top { font-size:13px !important; letter-spacing:3px; color:#a0a0a0; margin:0 0 8px 0 !important; padding-left:12px !important; }
.big-title-link { font-size:52px !important; font-weight:800; color:white !important; text-decoration:none !important; line-height:1.1; display:block; margin:2px 0 0 0 !important; padding:0; }
.big-title-link:hover { color:#ffcc00 !important; text-decoration:none !important; }
.sub-title { font-size:15px !important; color:#a0a0a0; margin:0; }
/* 1번 간격 벌리기: 전체 개수줄 아래 여백 */
.count-line { font-size:16px; margin:10px 0 22px 0 !important; }
.date-text { font-size:18px; font-weight:600; white-space:nowrap; margin-top:0 !important; padding-top:0 !important; }
.footer { text-align:center; color:#888; font-size:13px; margin-top:40px; }
div[data-testid="stVerticalBlock"], div[data-testid="column"], div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
}
.stock-card {
    background: transparent !important;
    border: 1px solid #3a3a3a;
    border-radius: 12px;
    padding: 14px 14px 12px 14px;
    margin-bottom: 12px;
}
/* 2번 간격 좁히기: 이름줄 - 패턴줄 사이 */
.card-name-row { display:flex; align-items:center; flex-wrap:nowrap; line-height:1.4; margin-bottom:6px !important; padding-bottom:0; }
.card-pattern-row { margin-top:0 !important; margin-bottom:8px !important; line-height:1.7 !important; font-size:15px !important; font-weight:500; }
.card-reason { margin-bottom:6px !important; line-height:1.6 !important; color:#aaa; font-size:13px; }
.card-meta { line-height:1.6 !important; color:#888; font-size:13px; }
/* 카드 사이 열간격 최대한 좁히기 */
div[data-testid="stHorizontalBlock"] { gap: 0px !important; }
div[data-testid="column"] { padding-left: 1px !important; padding-right: 1px !important; }
/* 제목이랑 기준일 사이 간격 좁히기 - 구분선 여백 제거 */
hr { margin: 2px 0 !important; }
div[data-testid="stDivider"] { margin: 2px 0 !important; padding: 0 !important; }
div[data-testid="stVerticalBlock"] { gap: 0.2rem !important; }
.refresh-btn {
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: 100% !important;
    height: 23px !important;
    min-height: 23px !important;
    padding: 0 8px !important;
    font-size: 13px !important;
    background: transparent !important;
    color: white !important;
    border: 1px solid #555 !important;
    border-radius: 8px !important;
    text-decoration: none !important;
    white-space: nowrap !important;
}
.refresh-btn:hover { border-color: #ffcc00 !important; color: #ffcc00 !important; text-decoration: none !important; }
.naver-inline {
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    height: 24px !important;
    min-height: 24px !important;
    padding: 1px 8px !important;
    font-size: 12px !important;
    border: 1px solid #555 !important;
    border-radius: 6px !important;
    color: white !important;
    background: transparent !important;
    text-decoration: none !important;
    white-space: nowrap !important;
    margin-left: 12px !important;
}
.naver-inline:hover { border-color: #ffcc00 !important; color: #ffcc00 !important; text-decoration: none !important; }
</style>
""", unsafe_allow_html=True)

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")

def load_json(name):
    p = os.path.join(DATA_DIR, name)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except:
            return None
    return None

def load_journal():
    if os.path.exists(JOURNAL_PATH):
        try:
            with open(JOURNAL_PATH, encoding="utf-8") as f:
                return json.load(f)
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

result = load_json("result.json")
hist = load_json("discovery_history.json") or []
details = load_json("discovery_details.json") or []

if "menu" not in st.session_state:
    st.session_state.menu = "발굴"

if "journal" not in st.session_state:
    st.session_state.journal = load_journal()

try:
    qp = st.query_params
    if qp.get("refresh") == "1":
        st.cache_data.clear()
        st.query_params.clear()
        st.session_state.menu = "발굴"
        st.rerun()
    if qp.get("menu") == "발굴":
        st.session_state.menu = "발굴"
except:
    pass

# --- 상단: 제목 + 메뉴 4개 - 아래쪽 맞춤, 오른쪽 맞춤 ---
col_title, col_menu = st.columns([1.2, 2.8], vertical_alignment="bottom")
with col_title:
    st.markdown('<div class="english-top">STOCK SCREENER</div>', unsafe_allow_html=True)
    st.markdown('<a href="?menu=발굴" class="big-title-link">KRX 종목발굴</a>', unsafe_allow_html=True)

with col_menu:
    _, m1, m2, m3, m4 = st.columns([1.2, 1, 1, 1, 1], vertical_alignment="bottom", gap="small")
    with m1:
        _, c, _ = st.columns([0.11, 0.78, 0.11], vertical_alignment="bottom", gap="small")
        with c:
            if st.button("종목발굴", use_container_width=True):
                st.session_state.menu = "발굴"
    with m2:
        _, c, _ = st.columns([0.11, 0.78, 0.11], vertical_alignment="bottom", gap="small")
        with c:
            if st.button("매매일지", use_container_width=True):
                st.session_state.menu = "매매일지"
    with m3:
        _, c, _ = st.columns([0.11, 0.78, 0.11], vertical_alignment="bottom", gap="small")
        with c:
            if st.button("패턴성과", use_container_width=True):
                st.session_state.menu = "성과"
    with m4:
        _, c, _ = st.columns([0.11, 0.78, 0.11], vertical_alignment="bottom", gap="small")
        with c:
            if st.button("패턴기준", use_container_width=True):
                st.session_state.menu = "설명"

st.divider()

# ============ 1. 종목발굴 ============
if st.session_state.menu == "발굴":
    if not result:
        st.markdown("<div style='text-align:center; margin-top:80px;'><h3>패턴에 맞는 종목이 없어요...</h3><p>오늘은 살 게 없다는 뜻이에요.</p></div>", unsafe_allow_html=True)
    else:
        date_str = result.get("date", "")
        stocks = result.get("stocks", [])
        counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1","P2","P3","P4","P5"]}

        d_col, gap_col, r_col, _ = st.columns([2.2, 0.15, 0.7, 4.0], vertical_alignment="center", gap="small")
        with d_col:
            st.markdown(f'<div class="date-text">기준일 · {date_str}</div>', unsafe_allow_html=True)
        with gap_col:
            st.markdown('&nbsp;&nbsp;&nbsp;', unsafe_allow_html=True)
        with r_col:
            st.markdown('<a href="?menu=발굴&refresh=1" class="refresh-btn">새로고침</a>', unsafe_allow_html=True)

        st.markdown(f'<div class="count-line">전체: {len(stocks)}개 · 패턴1: {counts["P1"]}개 · 패턴2: {counts["P2"]}개 · 패턴3: {counts["P3"]}개 · 패턴4: {counts["P4"]}개 · 패턴5: {counts["P5"]}개</div>', unsafe_allow_html=True)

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
                        mark = " · KOSPI200" if s.get("is_kospi200") else ""
                        st.markdown(
                            f'<div class="stock-card">'
                            f'<div class="card-name-row"><span style="font-weight:700; white-space:nowrap;">{s["name"]} ({s["code"]}){mark}</span>'
                            f'<a href="https://finance.naver.com/item/main.naver?code={s["code"]}" target="_blank" class="naver-inline">NAVER</a></div>'
                            f'<div class="card-pattern-row">{s["pattern"]} · {s.get("pattern_name","")} · {s["score"]}점</div>'
                            f'<div class="card-reason">{s.get("reason","")}</div>'
                            f'<div class="card-meta">종가 {s.get("close",0)}원 &nbsp;|&nbsp; 등락률 {s.get("change_rate",0)}% &nbsp;|&nbsp; 거래량 {s.get("volume_ratio",0)}배</div>'
                            f'</div>',
                            unsafe_allow_html=True
                        )

# ============ 2. 매매일지 ============
elif st.session_state.menu == "매매일지":
    st.subheader("매매일지")
    left, right = st.columns([1, 2])
    with left:
        st.write("**기록 추가**")
        j_date = st.date_input("날짜", datetime.date.today())
        j_name = st.text_input("종목명")
        j_code = st.text_input("종목코드 (6자리)")
        j_pat = st.selectbox("패턴", ["P1","P2","P3","P4","P5"])
        j_qty = st.number_input("수량", min_value=1, value=10)
        j_amt = st.number_input("매수금액", min_value=0, value=0)
        j_memo = st.text_input("메모")
        score_map = {"P1":72,"P2":78,"P3":74,"P4":76,"P5":70}
        st.write(f"패턴 점수: {score_map[j_pat]}점 (자동)")
        if st.button("추가하기", use_container_width=True):
            if j_name and j_code:
                st.session_state.journal.append({
                    "date": str(j_date), "name": j_name, "code": j_code, "pattern": j_pat,
                    "qty": j_qty, "amount": j_amt, "memo": j_memo
                })
                save_journal(st.session_state.journal)
                st.rerun()
        st.divider()
        st.write("**백업**")
        if len(st.session_state.journal) > 0:
            j_json = json.dumps(st.session_state.journal, ensure_ascii=False, indent=2)
            st.download_button("매매일지 백업 내려받기", data=j_json, file_name="journal_backup.json", mime="application/json", use_container_width=True)
        up = st.file_uploader("백업 파일 불러오기", type=["json"])
        if up is not None:
            try:
                data = json.load(up)
                if isinstance(data, list):
                    st.session_state.journal = data
                    save_journal(data)
                    st.success("백업 불러왔어요!")
                    st.rerun()
            except:
                st.error("백업 파일이 이상해요.")
    with right:
        st.write("**내 기록**")
        if len(st.session_state.journal) == 0:
            st.write("아직 저장된 기록이 없어요.")
        else:
            df = pd.DataFrame(st.session_state.journal)
            df_show = df.rename(columns={"date":"날짜","name":"종목","pattern":"패턴","qty":"수량","amount":"매수금액","memo":"메모"})
            st.dataframe(df_show, use_container_width=True)
            if st.button("전체 지우기"):
                st.session_state.journal = []
                save_journal([])
                st.rerun()

# ============ 3. 패턴성과 ============
elif st.session_state.menu == "성과":
    st.subheader("패턴성과 (26. 12. 1 ~ 오늘)")
    st.caption("공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")
    if not hist:
        st.write("아직 저장된 기록이 없어요.")
    else:
        rows = []
        for p, name, rule in [
            ("P1","패턴1 · 횡보 후 장대양봉","30일 횡보 후 거래량 2배 장대양봉 돌파"),
            ("P2","패턴2 · 전고점 돌파 후 N자형 상승","전고점 돌파 후 눌림 지지 재상승"),
            ("P3","패턴3 · 쌍바닥 형성 후 상승","두번째 바닥이 더 높고 오늘 돌파"),
            ("P4","패턴4 · 볼린저 스퀴즈","밴드 축소 후 오늘 상단 돌파"),
            ("P5","패턴5 · 엔벨로프 하단 반등","KOSPI200만, 하단 터치 후 반전"),
        ]:
            total = sum(h.get("counts",{}).get(p,0) for h in hist)
            rows.append({"패턴":name, "규칙":rule, "발생횟수":total, "5일":"-", "10일":"-", "20일":"-", "최고수익률":"-", "비고":"데이터 쌓이는 중"})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ============ 4. 패턴기준 ============
else:
    st.subheader("패턴기준")
    st.write("**공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.**")
    st.write("- **패턴1 · 횡보 후 장대양봉**: 30일 박스에서 횡보하다 거래량 터지며 장대양봉으로 돌파")
    st.write("- **패턴2 · 전고점 돌파 후 N자형 상승**: 전고점 뚫고 눌렸다가 다시 올라갈 때")
    st.write("- **패턴3 · 쌍바닥 형성 후 상승**: 두 번 찍고 두번째가 더 높을 때, 오늘 돌파")
    st.write("- **패턴4 · 볼린저 스퀴즈**: 밴드가 좁아졌다가 오늘 위로 뚫을 때")
    st.write("- **패턴5 · 엔벨로프 하단 반등**: KOSPI200만, 엔벨로프 하단에서 반전 양봉")

st.markdown('<div class="footer">Stock Screener © 2026 Daehyung. All rights reserved.</div>', unsafe_allow_html=True)
