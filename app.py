import streamlit as st
import json, os, datetime
import pandas as pd

st.set_page_config(page_title="KRX 종목발굴", layout="wide")

# --- 디자인 ---
st.markdown("""
<style>
/* 영어: 한 칸 들여쓰기 + 제목이랑 간격 벌리기 */
.english-top { font-size:13px !important; letter-spacing:3px; color:#a0a0a0; margin:0 0 8px 0 !important; padding-left:12px !important; }
.big-title-link { font-size:52px !important; font-weight:800; color:white !important; text-decoration:none !important; line-height:1.1; display:block; margin:2px 0 0 0 !important; padding:0; }
.big-title-link:hover { color:#ffcc00 !important; text-decoration:none !important; }
.sub-title { font-size:15px !important; color:#a0a0a0; margin:0; }
.count-line { font-size:16px; margin:10px 0; }
.date-text { font-size:18px; font-weight:600; white-space:nowrap; }
.footer { text-align:center; color:#888; font-size:13px; margin-top:40px; }
div[data-testid="stVerticalBlock"], div[data-testid="column"], div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
}
.stock-card {
    background: transparent !important;
    border: 1px solid #3a3a3a;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 12px;
}
/* 4개 버튼 사이 간격 50% 축소 */
div[data-testid="stHorizontalBlock"] { gap: 0.25rem !important; }
div[data-testid="column"] { padding-left: 2px !important; padding-right: 2px !important; }
/* 새로고침 버튼 - 넓이 50%, 높이 60% (38px -> 23px) */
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
/* 카드 안 네이버 버튼 - 높이 24px, 코드 바로 옆에 붙이기 */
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
    margin-left: 4px !important;
}
.naver-inline:hover { border-color: #ffcc00 !important; color: #ffcc00 !important; text-decoration: none !important; }
</style>
""", unsafe_allow_html=True)

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")

def load_json(name):
    p = os.path.join(DATA_DIR, name)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except:
            return None
    return None

result = load_json("result.json")
hist = load_json("discovery_history.json") or []
details = load_json("discovery_details.json") or []

if "menu" not in st.session_state:
    st.session_state.menu = "발굴"

# 새로고침 / 제목 클릭 처리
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
    # 왼쪽에 빈칸을 둬서 오른쪽 맞춤 + 간격 50% 축소
    _, m1, m2, m3, m4 = st.columns([1.2, 1, 1, 1, 1], vertical_alignment="bottom", gap="small")
    with m1:
        # 버튼 넓이 30% 늘림: 60% -> 78%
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

        # 기준일 + 새로고침 한 줄 - 새로고침은 날짜 바로 옆 3칸 띄워서, 넓이 50% 높이 60%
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
                cols = st.columns(2)
                for j in range(2):
                    idx = i + j
                    if idx >= len(stocks):
                        continue
                    s = stocks[idx]
                    with cols[j]:
                        mark = " · KOSPI200" if s.get("is_kospi200") else ""
                        st.markdown(f'<div class="stock-card">', unsafe_allow_html=True)
                        # 종목명 (종목코드) 옆에 네이버 버튼을 한 줄에 붙이기 - 컬럼 안 씀
                        st.markdown(
                            f'<div style="display:flex; align-items:center; flex-wrap:nowrap;">'
                            f'<span style="font-weight:700; white-space:nowrap;">{s["name"]} ({s["code"]}){mark}</span>'
                            f'<a href="https://finance.naver.com/item/main.naver?code={s["code"]}" target="_blank" class="naver-inline">NAVER</a>'
                            f'</div>',
                            unsafe_allow_html=True
                        )
                        st.write(f"{s['pattern']} · {s.get('pattern_name','')} · {s['score']}점")
                        st.caption(f"{s.get('reason','')}")
                        st.caption(f"종가 {s.get('close',0)}원  |  등락률 {s.get('change_rate',0)}%  |  거래량 {s.get('volume_ratio',0)}배")
                        st.markdown('</div>', unsafe_allow_html=True)

# ============ 2. 매매일지 ============
elif st.session_state.menu == "매매일지":
    st.subheader("매매일지")
    if "journal" not in st.session_state:
        st.session_state.journal = []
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
                st.rerun()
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
