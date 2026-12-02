import streamlit as st
import json
import os
import pandas as pd

st.set_page_config(page_title="KRX 종목 발굴", layout="wide")

st.markdown("""
<style>
.yellow-small { color: #FFD400; font-size: 12px; letter-spacing: 2px; font-weight: 700; }
.stock-card { border: 1px solid #e5e5e5; border-radius: 16px; padding: 16px; margin-bottom: 12px; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.naver-btn { width: 48px; height: 48px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 10px; font-weight: 800; text-decoration: none; background: radial-gradient(circle at 30% 30%, #4cd964, #1a9e1a 70%); box-shadow: 0 4px 8px rgba(0,0,0,0.25), inset 0 2px 2px rgba(255,255,255,0.6); }
.count-card { border: 1px solid #e5e5e5; border-radius: 12px; padding: 12px 16px; background: #f8f8f8; display: flex; justify-content: space-between; align-items: center; }
</style>
""", unsafe_allow_html=True)

# 데이터 불러오기
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

data = load_json("data/result.json", {"date": "2026-12-02", "count": 0, "stocks": []})
history = load_json("data/discovery_history.json", [])
if "journal" not in st.session_state:
    st.session_state["journal"] = load_json("data/journal.json", [])

# 상단
st.markdown('<div class="yellow-small">Stock Screener</div>', unsafe_allow_html=True)
if st.button("KRX 종목 발굴", key="title_home"):
    st.session_state["menu"] = "발굴종목"
    st.rerun()

if "menu" not in st.session_state:
    st.session_state["menu"] = "발굴종목"

cols = st.columns(4)
labels = ["발굴종목", "매매일지", "백테스트", "패턴기준"]
for i, label in enumerate(labels):
    if cols[i].button(label, key=f"menu_{label}", use_container_width=True):
        st.session_state["menu"] = label
        st.rerun()

menu = st.session_state["menu"]

# 발굴종목
if menu == "발굴종목":
    st.markdown(f"### KRX 종목 발굴 ({data.get('date','')} 기준)")
    stocks = data.get("stocks", [])
    counts = {p: sum(1 for s in stocks if s.get("pattern") == p) for p in ["P1","P2","P3","P4","P5"]}
    c1, c2 = st.columns([5, 1])
    with c1:
        st.markdown(f"전체 · {len(stocks)}개 &nbsp; 패턴1 · {counts['P1']}개 &nbsp; 패턴2 · {counts['P2']}개 &nbsp; 패턴3 · {counts['P3']}개 &nbsp; 패턴4 · {counts['P4']}개 &nbsp; 패턴5 · {counts['P5']}개")
    with c2:
        if st.button("새로고침"):
            st.rerun()
    if len(stocks) == 0:
        st.markdown("## 패턴에 맞는 종목이 없어요...")
        st.markdown("오늘은 살 게 없다는 뜻이에요.")
    else:
        for s in stocks:
            kospi200 = "KOSPI200" if s.get("is_kospi200") else ""
            naver_url = f"https://finance.naver.com/item/main.naver?code={s['code']}"
            st.markdown(f"""
            <div class="stock-card">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <div><b>{s['name']} ({s['code']}) {kospi200}</b></div>
                <div style="display:flex; gap:8px; align-items:center;">
                  <b>{s['score']}점</b>
                  <a class="naver-btn" href="{naver_url}" target="_blank">NAVER</a>
                </div>
              </div>
              <div>{s['market']} · {s['pattern']} {s['pattern_name']}</div>
              <div>{s['reason']}</div>
              <div>종가 {s['close']:,}원 &nbsp;|&nbsp; 등락률 {s['change_rate']:+.2f}% &nbsp;|&nbsp; 거래량 {s['volume_ratio']:.2f}배</div>
            </div>
            """, unsafe_allow_html=True)

# 매매일지
elif menu == "매매일지":
    st.markdown("### 매매기록 추가")
    with st.form("journal_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            j_date = st.date_input("날짜")
            j_name = st.text_input("종목명")
        with col2:
            j_code = st.text_input("코드")
            j_pattern = st.selectbox("패턴", ["P1 횡보 후 장대양봉", "P2 전고점 돌파 후 N자형 상승", "P3 쌍바닥 형성 후 상승", "P4 볼린저 스퀴즈", "P5 엔벨로프 하단 반등"])
        with col3:
            j_buy = st.number_input("매수가", min_value=0)
            j_sell = st.number_input("매도가", min_value=0)
        j_memo = st.text_input("메모")
        submitted = st.form_submit_button("목록에 추가", use_container_width=False)
        if submitted:
            profit = round((j_sell - j_buy) / j_buy * 100, 2) if j_buy > 0 and j_sell > 0 else 0
            win = 1 if j_sell > j_buy else 0
            st.session_state["journal"].append({"date": str(j_date), "name": j_name, "code": j_code, "pattern": j_pattern, "buy": j_buy, "sell": j_sell, "profit": profit, "win": win, "memo": j_memo})
            st.rerun()
    if len(st.session_state["journal"]) > 0:
        st.dataframe(pd.DataFrame(st.session_state["journal"]), use_container_width=True)
    else:
        st.markdown("아직 기록이 없어.")

# 백테스트
elif menu == "백테스트":
    st.markdown("### 패턴별 성과보기")
    st.markdown("#### 패턴별 통계 · 오늘 기준")
    total_counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for h in history:
        for k in total_counts:
            total_counts[k] += h.get("counts", {}).get(k, 0)
    rows = []
    patterns = {"P1": "P1 횡보 후 장대양봉", "P2": "P2 전고점 돌파 후 N자형 상승", "P3": "P3 쌍바닥 형성 후 상승", "P4": "P4 볼린저 스퀴즈", "P5": "P5 엔벨로프 하단 반등"}
    journal_df = pd.DataFrame(st.session_state["journal"]) if len(st.session_state["journal"]) > 0 else pd.DataFrame(columns=["pattern", "profit", "win"])
    for k, name in patterns.items():
        j = journal_df[journal_df["pattern"] == name] if len(journal_df) > 0 else pd.DataFrame()
        win_rate = round(j["win"].mean() * 100, 1) if len(j) > 0 else 0
        avg_profit = round(j["profit"].mean(), 2) if len(j) > 0 else 0
        rows.append({"패턴": name, "발굴 횟수": total_counts[k], "평균 승률": f"{win_rate}%", "평균 수익률": f"{avg_profit}%"})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption("발굴 횟수는 발굴 기록에서, 승률과 수익률은 매매일지에서 자동으로 계산돼.")

# 패턴기준
elif menu == "패턴기준":
    st.markdown("### 패턴기준")
    st.markdown("""
    **P1 횡보 후 장대양봉**: 30일 박스권 횡보 후 거래량 2배 이상 동반 장대양봉으로 박스 상단 돌파

    **P2 전고점 돌파 후 N자형 상승**: 전고점 돌파 후 눌림이 돌파가를 지키고 오늘 양봉으로 재상승

    **P3 쌍바닥 형성 후 상승**: 두 번째 바닥이 첫 번째보다 높고, 쌍바닥 사이 고점 돌파

    **P4 볼린저 스퀴즈**: 밴드폭 축소 후 상단 밴드 돌파, 고가 근처 양봉 마감

    **P5 엔벨로프 하단 반등 (KOSPI200만)**: 엔벨로프 하단 터치 후 반전 양봉, RSI 과매도 구간

    **공통 규칙**: 조건 하나라도 빠지면 제외해. 점수를 깎는 게 아니야. 0개는 실패가 아니라 오늘 살 게 없다는 뜻이야.
    """)

st.markdown("---")
st.markdown("**참고 링크**")
st.markdown("- [GitHub](https://github.com/808vbn-collab/krx-data) : 데이터 원본")
st.markdown("- [Streamlit](https://krx-data-tacwze2mqrk8upvprqjwij.streamlit.app/) : 실제 데이터 확인용")
st.markdown("- [NAVER](https://finance.naver.com) : 종목별 상세")
st.markdown("- [KRX](https://www.krx.co.kr) : 거래소 공시")
st.markdown("Stock Screener © 2026 Daehyung. All rights reserved.")
