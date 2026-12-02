import streamlit as st
import json
import os
import pandas as pd

st.set_page_config(page_title="KRX 종목 발굴", layout="wide")

st.markdown("""
<style>
.main-title { color: #FFD400; font-size: 15px; letter-spacing: 3px; font-weight: 800; margin-bottom: 0px; }
.big-title { font-size: 32px; font-weight: 800; margin-top: 0px; margin-bottom: 0px; white-space: nowrap; }
.dot-line { text-align: center; color: #999; font-size: 18px; margin: 2px 0 10px 0; }
.count-text { font-size: 16px; margin-bottom: 16px; }
.stock-card { border: 1px solid #EDEDED; border-radius: 18px; padding: 18px; margin-bottom: 14px; background: white; box-shadow: 0 2px 10px rgba(0,0,0,0.04); }
.naver-btn { width: 52px; height: 52px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 10px; font-weight: 800; text-decoration: none; background: radial-gradient(circle at 30% 30%, #5CD85C, #0FA00F 70%); box-shadow: 0 5px 10px rgba(0,0,0,0.25); }
.summary-card { background: #F7F7F7; border-radius: 12px; padding: 12px; text-align: center; }
.footer { text-align: center; color: #888; font-size: 13px; margin-top: 30px; }
.empty-title { text-align: center; font-size: 24px; font-weight: 700; margin-top: 30px; }
.empty-sub { text-align: center; color: #555; margin-top: 6px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">Stock Screener</div>', unsafe_allow_html=True)

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

data = load_json("data/result.json", {"date": "없음", "count": 0, "stocks": []})
history = load_json("data/discovery_history.json", [])

if "journal" not in st.session_state:
    st.session_state["journal"] = []
if "menu" not in st.session_state:
    st.session_state["menu"] = "발굴종목"

# 제목 왼쪽, 버튼 4개 오른쪽 옆으로
title_col, btn_col = st.columns([1.2, 2.2])
with title_col:
    st.markdown('<div class="big-title">KRX 종목 발굴</div>', unsafe_allow_html=True)
with btn_col:
    b1, b2, b3, b4 = st.columns(4)
    if b1.button("발굴종목"):
        st.session_state["menu"] = "발굴종목"
        st.rerun()
    if b2.button("매매일지"):
        st.session_state["menu"] = "매매일지"
        st.rerun()
    if b3.button("백테스트"):
        st.session_state["menu"] = "백테스트"
        st.rerun()
    if b4.button("패턴기준"):
        st.session_state["menu"] = "패턴기준"
        st.rerun()

st.markdown('<div class="dot-line">·</div>', unsafe_allow_html=True)
menu = st.session_state["menu"]

if menu == "발굴종목":
    stocks = data.get("stocks", [])
    counts = {p: sum(1 for s in stocks if s.get("pattern") == p) for p in ["P1", "P2", "P3", "P4", "P5"]}

    # 기준일 바로 옆에 새로고침 버튼
    col_date, col_refresh, col_empty = st.columns([2, 1, 4])
    col_date.write(f"기준일: {data.get('date', '')}")
    if col_refresh.button("새로고침"):
        st.rerun()

    # 흰색 배경 없이 글자만
    st.markdown(f'<div class="count-text">전체: {len(stocks)}개 &nbsp;·&nbsp; 패턴1: {counts["P1"]}개 &nbsp;·&nbsp; 패턴2: {counts["P2"]}개 &nbsp;·&nbsp; 패턴3: {counts["P3"]}개 &nbsp;·&nbsp; 패턴4: {counts["P4"]}개 &nbsp;·&nbsp; 패턴5: {counts["P5"]}개</div>', unsafe_allow_html=True)

    if len(stocks) == 0:
        st.markdown('<div class="empty-title">패턴에 맞는 종목이 없어요...</div>', unsafe_allow_html=True)
        st.markdown('<div class="empty-sub">오늘은 살 게 없다는 뜻이에요.</div>', unsafe_allow_html=True)
    else:
        for s in stocks:
            kospi200 = "KOSPI200" if s.get("is_kospi200") else ""
            naver_url = f"https://finance.naver.com/item/main.naver?code={s.get('code')}"
            st.markdown(f"""
            <div class="stock-card">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <div><b>{s.get('name')} ({s.get('code')}) {kospi200}</b></div>
                <div style="display:flex; gap:10px; align-items:center;">
                  <b>{s.get('score')}점</b>
                  <a class="naver-btn" href="{naver_url}" target="_blank">NAVER</a>
                </div>
              </div>
              <div style="margin-top:8px; color:#555;">{s.get('pattern')} {s.get('pattern_name')}</div>
              <div style="margin-top:4px;">{s.get('reason')}</div>
              <div style="margin-top:8px; color:#333;">종가 {s.get('close'):,}원 &nbsp;|&nbsp; 등락률 {s.get('change_rate')}% &nbsp;|&nbsp; 거래량 {s.get('volume_ratio')}배</div>
            </div>
            """, unsafe_allow_html=True)

elif menu == "매매일지":
    left, right = st.columns([1, 1.4])
    with left:
        st.markdown("### 매매 기록 추가")
        with st.form("journal_form"):
            c1, c2, c3 = st.columns(3)
            j_date = c1.date_input("날짜")
            j_name = c2.text_input("종목명")
            j_code = c3.text_input("종목코드")
            c4, c5 = st.columns(2)
            j_pattern = c4.selectbox("패턴", ["패턴1", "패턴2", "패턴3", "패턴4", "패턴5"])
            j_score = c5.number_input("패턴점수", min_value=0, max_value=100, value=70)
            c6, c7, c8 = st.columns(3)
            j_buy = c6.number_input("매수가", min_value=0, value=0)
            j_sell = c7.number_input("매도가", min_value=0, value=0)
            auto_rate = round((j_sell - j_buy) / j_buy * 100, 2) if j_buy > 0 and j_sell > 0 else 0.0
            c8.write("수익율")
            c8.write(f"{auto_rate}% 자동계산")
            j_qty = st.number_input("수량", min_value=1, value=1)
            j_memo = st.text_input("메모")
            submitted = st.form_submit_button("목록에 추가")
            if submitted:
                buy_amount = j_buy * j_qty
                profit_amount = (j_sell - j_buy) * j_qty
                profit_rate = round((j_sell - j_buy) / j_buy * 100, 2) if j_buy > 0 else 0.0
                win = 1 if j_sell > j_buy else 0
                st.session_state["journal"].append({
                    "날짜": str(j_date), "종목": j_name, "코드": j_code,
                    "패턴": j_pattern, "패턴점수": j_score,
                    "수량": j_qty, "매수가": j_buy, "매도가": j_sell,
                    "매수금": buy_amount, "수익률": profit_rate, "수익금": profit_amount,
                    "메모": j_memo, "win": win
                })
                st.rerun()
    with right:
        journal = st.session_state["journal"]
        total = len(journal)
        if total > 0:
            wins = sum(1 for j in journal if j.get("win") == 1)
            win_rate = round(wins / total * 100, 1)
            total_profit = sum(j.get("수익금", 0) for j in journal)
            avg_rate = round(sum(j.get("수익률", 0) for j in journal) / total, 1)
        else:
            win_rate = 0.0
            total_profit = 0
            avg_rate = 0.0
        s1, s2, s3, s4 = st.columns(4)
        s1.markdown(f'<div class="summary-card">총 매매 수<br><b>{total}회</b></div>', unsafe_allow_html=True)
        s2.markdown(f'<div class="summary-card">승률<br><b>{win_rate}%</b></div>', unsafe_allow_html=True)
        s3.markdown(f'<div class="summary-card">총 수익금<br><b>{total_profit:,}원</b></div>', unsafe_allow_html=True)
        s4.markdown(f'<div class="summary-card">평균 수익률<br><b>{avg_rate}%</b></div>', unsafe_allow_html=True)
        st.write("")
        if total == 0:
            st.write("아직 기록이 없어. 왼쪽에서 입력하면 여기에 자동으로 채워져.")
        else:
            df = pd.DataFrame(journal)
            show_cols = ["날짜", "종목", "패턴", "수량", "매수금", "수익률", "수익금", "메모"]
            st.dataframe(df[show_cols])
            st.write("삭제하기")
            del_idx = st.selectbox("삭제할 종목을 골라", [f"{i+1}. {j.get('날짜')} {j.get('종목')} {j.get('패턴')}" for i, j in enumerate(journal)])
            if st.button("삭제"):
                idx = int(del_idx.split(".")[0]) - 1
                st.session_state["journal"].pop(idx)
                st.rerun()

elif menu == "백테스트":
    st.markdown("### 패턴별 성과보기")
    st.write("패턴별 통계 · 오늘 기준")
    total_counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for h in history:
        for k in total_counts:
            total_counts[k] += h.get("counts", {}).get(k, 0)
    rows = []
    for k in ["P1", "P2", "P3", "P4", "P5"]:
        rows.append({"패턴": k, "발굴 횟수": total_counts[k]})
    st.dataframe(pd.DataFrame(rows))

elif menu == "패턴기준":
    st.markdown("### 패턴기준")
    st.write("패턴1 · 횡보 후 장대양봉: 30일 박스권 횡보 후 거래량 2배 이상 동반 장대양봉으로 박스 상단 돌파")
    st.write("패턴2 · 전고점 돌파 후 N자형 상승: 전고점 돌파 후 눌림이 돌파가를 지키고 오늘 양봉으로 재상승")
    st.write("패턴3 · 쌍바닥 형성 후 상승: 두 번째 바닥이 첫 번째보다 높고, 쌍바닥 사이 고점 돌파")
    st.write("패턴4 · 볼린저 스퀴즈: 밴드폭 축소 후 상단 밴드 돌파, 고가 근처 양봉 마감")
    st.write("패턴5 · 엔벨로프 하단 반등 (KOSPI200만): 엔벨로프 하단 터치 후 반전 양봉, RSI 과매도 구간")
    st.write("공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")

st.markdown('<div class="footer">Stock Screener © 2026 Daehyung. All rights reserved.</div>', unsafe_allow_html=True)
