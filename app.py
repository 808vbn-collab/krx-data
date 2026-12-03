import streamlit as st
import json
import os
import pandas as pd
import requests
import datetime

st.set_page_config(page_title="KRX 종목 발굴", layout="wide")

st.markdown("""
<style>
.main-title { color: #FFD400; font-size: 15px; letter-spacing: 3px; font-weight: 800; margin-bottom: 0px; }
.big-title-link { font-size: 44px; font-weight: 800; color: white; text-decoration: none !important; border-bottom: none !important; white-space: nowrap; }
.big-title-link:hover { color: white; text-decoration: none !important; border-bottom: none !important; }
.date-text { font-size: 18px; font-weight: 600; margin-top: 4px; }
.count-text { font-size: 16px; margin-bottom: 16px; }
.stock-card { border: 1px solid #EDEDED; border-radius: 18px; padding: 18px; margin-bottom: 14px; background: white; box-shadow: 0 2px 10px rgba(0,0,0,0.04); }
.naver-btn { width: 52px; height: 52px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-size: 10px; font-weight: 800; text-decoration: none; background: radial-gradient(circle at 30% 30%, #5CD85C, #0FA00F 70%); box-shadow: 0 5px 10px rgba(0,0,0,0.25); }
.summary-card { background: transparent !important; background-color: transparent !important; border: none !important; padding: 12px; text-align: center; }
.empty-title { text-align: center; font-size: 24px; font-weight: 700; margin-top: 30px; }
.empty-sub { text-align: center; color: #555; margin-top: 6px; }
div[data-testid="stHorizontalBlock"] > div:nth-child(2) button { height: 30px !important; min-height: 30px !important; padding-top: 2px !important; padding-bottom: 2px !important; font-size: 13px !important; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">Stock Screener</div>', unsafe_allow_html=True)

RAW_BASE = "https://raw.githubusercontent.com/808vbn-collab/krx-data/main/data"

@st.cache_data(ttl=300)
def load_json_raw(name, default):
    try:
        r = requests.get(f"{RAW_BASE}/{name}", timeout=10)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return default

def load_json(path, default):
    name = path.split("/")[-1]
    return load_json_raw(name, default)

@st.cache_data(ttl=3600)
def calc_pattern_return(code, disc_date_str):
    try:
        disc_dt = datetime.datetime.strptime(disc_date_str, "%Y-%m-%d")
        start_ts = int((disc_dt - datetime.timedelta(days=2)).timestamp())
        end_ts = int((disc_dt + datetime.timedelta(days=45)).timestamp())
        for suffix in [".KS", ".KQ"]:
            try:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}{suffix}?period1={start_ts}&period2={end_ts}&interval=1d"
                resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
                j = resp.json()
                res = j["chart"]["result"][0]
                closes = res["indicators"]["quote"][0]["close"]
                times = res["timestamp"]
                dates = [datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d") for t in times]
                idx = None
                for i, d in enumerate(dates):
                    if d >= disc_date_str:
                        idx = i
                        break
                if idx is None:
                    continue
                base = closes[idx]
                if base is None or base == 0:
                    continue
                def get_ret(offset):
                    if idx + offset < len(closes) and closes[idx + offset] is not None:
                        return round((closes[idx + offset] - base) / base * 100, 2)
                    return None
                r5 = get_ret(5)
                r10 = get_ret(10)
                r20 = get_ret(20)
                window = [c for c in closes[idx+1: idx+21] if c is not None]
                peak = round((max(window) - base) / base * 100, 2) if window else None
                return {"r5": r5, "r10": r10, "r20": r20, "peak": peak}
            except Exception:
                continue
        return {"r5": None, "r10": None, "r20": None, "peak": None}
    except Exception:
        return {"r5": None, "r10": None, "r20": None, "peak": None}

data = load_json("data/result.json", {"date": "없음", "count": 0, "stocks": []})
history = load_json("data/discovery_history.json", [])
details = load_json("data/discovery_details.json", [])

if "journal" not in st.session_state:
    st.session_state["journal"] = []
if "menu" not in st.session_state:
    st.session_state["menu"] = "발굴종목"

if "menu" in st.query_params:
    q = st.query_params["menu"]
    if q in ["발굴종목", "매매일지", "백테스트", "패턴기준"]:
        st.session_state["menu"] = q

title_col, btn_col = st.columns([1.2, 2.2])
with title_col:
    st.markdown('<a class="big-title-link" href="?menu=발굴종목">KRX 종목 발굴</a>', unsafe_allow_html=True)
with btn_col:
    spacer, b1, b2, b3, b4 = st.columns([1.8, 1, 1, 1, 1])
    spacer.write("")
    if b1.button("발굴종목"):
        st.session_state["menu"] = "발굴종목"
        st.query_params["menu"] = "발굴종목"
        st.rerun()
    if b2.button("매매일지"):
        st.session_state["menu"] = "매매일지"
        st.query_params["menu"] = "매매일지"
        st.rerun()
    if b3.button("백테스트"):
        st.session_state["menu"] = "백테스트"
        st.query_params["menu"] = "백테스트"
        st.rerun()
    if b4.button("패턴기준"):
        st.session_state["menu"] = "패턴기준"
        st.query_params["menu"] = "패턴기준"
        st.rerun()

menu = st.session_state["menu"]

if menu == "발굴종목":
    stocks = data.get("stocks", [])
    counts = {p: sum(1 for s in stocks if s.get("pattern") == p) for p in ["P1", "P2", "P3", "P4", "P5"]}
    col_date, col_refresh, col_empty = st.columns([2, 1, 4])
    col_date.markdown(f'<div class="date-text">기준일: {data.get("date", "")}</div>', unsafe_allow_html=True)
    if col_refresh.button("새로고침"):
        st.cache_data.clear()
        st.rerun()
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
    left, right = st.columns([1, 1.5])
    with left:
        with st.form("journal_form"):
            t1, t2 = st.columns([2, 1])
            t1.markdown("### 매매 기록 추가")
            submitted = t2.form_submit_button("목록에 추가")
            c1, c2, c3 = st.columns(3)
            j_date = c1.date_input("날짜")
            j_name = c2.text_input("종목명")
            j_code = c3.text_input("종목코드")
            c4, c5 = st.columns([3, 1])
            j_pattern_full = c4.selectbox("패턴", ["패턴1 · 횡보 후 장대양봉", "패턴2 · 전고점 돌파 후 N자형 상승", "패턴3 · 쌍바닥 형성 후 상승", "패턴4 · 볼린저 스퀴즈", "패턴5 · 엔벨로프 하단 반등"])
            auto_score_map = {"패턴1 · 횡보 후 장대양봉": 72, "패턴2 · 전고점 돌파 후 N자형 상승": 78, "패턴3 · 쌍바닥 형성 후 상승": 74, "패턴4 · 볼린저 스퀴즈": 76, "패턴5 · 엔벨로프 하단 반등": 70}
            auto_score = auto_score_map.get(j_pattern_full, 70)
            j_score = c5.number_input("패턴점수", min_value=0, max_value=100, value=auto_score)
            c6, c7, c8 = st.columns(3)
            j_buy = c6.number_input("매수가", min_value=0, value=0)
            j_sell = c7.number_input("매도가", min_value=0, value=0)
            auto_rate_preview = round((j_sell - j_buy) / j_buy * 100, 2) if j_buy > 0 and j_sell > 0 else 0.0
            c8.write("수익율")
            c8.write(f"{auto_rate_preview}%")
            c9, c10 = st.columns(2)
            j_qty = c9.number_input("수량", min_value=1, value=1)
            buy_amount_preview = j_buy * j_qty
            c10.write("매수금액")
            c10.write(f"{buy_amount_preview:,}원 자동계산")
            j_memo = st.text_input("메모")
            if submitted:
                j_pattern_short = j_pattern_full.split(" ·")[0]
                buy_amount = j_buy * j_qty
                profit_amount = (j_sell - j_buy) * j_qty
                profit_rate = round((j_sell - j_buy) / j_buy * 100, 2) if j_buy > 0 else 0.0
                win = 1 if j_sell > j_buy else 0
                st.session_state["journal"].append({
                    "날짜": str(j_date), "종목": j_name, "코드": j_code,
                    "패턴": j_pattern_short, "패턴점수": j_score,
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
            h1, h2, h3, h4, h5, h6, h7, h8, h9 = st.columns([1, 1, 0.8, 0.6, 1, 0.7, 1, 1, 0.5])
            h1.write("**날짜**"); h2.write("**종목**"); h3.write("**패턴**"); h4.write("**수량**"); h5.write("**매수금**"); h6.write("**수익률**"); h7.write("**수익금**"); h8.write("**메모**"); h9.write("**삭제**")
            for idx, j in enumerate(list(journal)):
                r1, r2, r3, r4, r5, r6, r7, r8, r9 = st.columns([1, 1, 0.8, 0.6, 1, 0.7, 1, 1, 0.5])
                r1.write(j.get("날짜")); r2.write(j.get("종목")); r3.write(j.get("패턴")); r4.write(f"{j.get('수량')}"); r5.write(f"{j.get('매수금'):,}"); r6.write(f"{j.get('수익률')}%"); r7.write(f"{j.get('수익금'):,}"); r8.write(j.get("메모"))
                if r9.button("X", key=f"del_{idx}"):
                    st.session_state["journal"].pop(idx)
                    st.rerun()

elif menu == "백테스트":
    st.markdown("### 패턴별 성과보기 (26. 12. 1 ~ 오늘)")
    st.write("패턴이 나온 날 종가에 샀다고 가정하고 계산해요. 네가 실제로 산 거랑은 상관없어.")
    if len(details) > 0:
        total_counts = {p: sum(1 for d in details if d.get("pattern") == p) for p in ["P1", "P2", "P3", "P4", "P5"]}
    else:
        total_counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
        for h in history:
            for k in total_counts:
                total_counts[k] += h.get("counts", {}).get(k, 0)
        for s in data.get("stocks", []):
            if s.get("pattern") in total_counts:
                total_counts[s.get("pattern")] += 1
    pattern_names = {
        "P1": "패턴1 · 횡보 후 장대양봉",
        "P2": "패턴2 · 전고점 돌파 후 N자형 상승",
        "P3": "패턴3 · 쌍바닥 형성 후 상승",
        "P4": "패턴4 · 볼린저 스퀴즈",
        "P5": "패턴5 · 엔벨로프 하단 반등",
    }
    h1, h2, h3, h4, h5, h6, h7 = st.columns([2.2, 0.9, 0.9, 0.9, 0.9, 0.9, 1.4])
    h1.markdown('<div style="text-align:center"><b>패턴명</b></div>', unsafe_allow_html=True)
    h2.markdown('<div style="text-align:center"><b>발생 횟수</b></div>', unsafe_allow_html=True)
    h3.markdown('<div style="text-align:center"><b>5일 수익률</b></div>', unsafe_allow_html=True)
    h4.markdown('<div style="text-align:center"><b>10일 수익률</b></div>', unsafe_allow_html=True)
    h5.markdown('<div style="text-align:center"><b>20일 수익률</b></div>', unsafe_allow_html=True)
    h6.markdown('<div style="text-align:center"><b>최고 수익률</b></div>', unsafe_allow_html=True)
    h7.markdown('<div style="text-align:center"><b>비고</b></div>', unsafe_allow_html=True)
    for k in ["P1", "P2", "P3", "P4", "P5"]:
        cnt = total_counts[k]
        pattern_details = [d for d in details if d.get("pattern") == k]
        if len(pattern_details) > 0:
            rets_5, rets_10, rets_20, rets_peak = [], [], [], []
            for d in pattern_details:
                r = calc_pattern_return(d.get("code", ""), d.get("date", ""))
                if r.get("r5") is not None:
                    rets_5.append(r["r5"])
                if r.get("r10") is not None:
                    rets_10.append(r["r10"])
                if r.get("r20") is not None:
                    rets_20.append(r["r20"])
                if r.get("peak") is not None:
                    rets_peak.append(r["peak"])
            def avg_text(arr):
                if len(arr) == 0:
                    return "-"
                return f"{round(sum(arr)/len(arr), 2)}%"
            t5 = avg_text(rets_5)
            t10 = avg_text(rets_10)
            t20 = avg_text(rets_20)
            tpeak = avg_text(rets_peak)
            avg20_val = sum(rets_20)/len(rets_20) if len(rets_20) > 0 else None
        else:
            t5 = "-"; t10 = "-"; t20 = "-"; tpeak = "-"
            avg20_val = None
        if cnt == 0:
            bigo = "아직 발생 없음"
        elif avg20_val is None:
            bigo = f"{cnt}회 발굴, 아직 20일 안 지남"
        elif avg20_val > 0:
            bigo = f"{cnt}회 발굴, 20일 보유 시 양호"
        else:
            bigo = f"{cnt}회 발굴, 20일 보유 시 주의"
        r1, r2, r3, r4, r5, r6, r7 = st.columns([2.2, 0.9, 0.9, 0.9, 0.9, 0.9, 1.4])
        r1.markdown(f'<div style="text-align:left">{pattern_names[k]}</div>', unsafe_allow_html=True)
        r2.markdown(f'<div style="text-align:center">{cnt}회</div>', unsafe_allow_html=True)
        r3.markdown(f'<div style="text-align:center">{t5}</div>', unsafe_allow_html=True)
        r4.markdown(f'<div style="text-align:center">{t10}</div>', unsafe_allow_html=True)
        r5.markdown(f'<div style="text-align:center">{t20}</div>', unsafe_allow_html=True)
        r6.markdown(f'<div style="text-align:center">{tpeak}</div>', unsafe_allow_html=True)
        r7.markdown(f'<div style="text-align:center">{bigo}</div>', unsafe_allow_html=True)

elif menu == "패턴기준":
    st.markdown("### 패턴기준")
    st.write("패턴1 · 횡보 후 장대양봉: 30일 박스권 횡보 후 거래량 2배 이상 동반 장대양봉으로 박스 상단 돌파")
    st.write("패턴2 · 전고점 돌파 후 N자형 상승: 전고점 돌파 후 눌림이 돌파가를 지키고 오늘 양봉으로 재상승")
    st.write("패턴3 · 쌍바닥 형성 후 상승: 두 번째 바닥이 첫 번째보다 높고, 쌍바닥 사이 고점 돌파")
    st.write("패턴4 · 볼린저 스퀴즈: 밴드폭 축소 후 상단 밴드 돌파, 고가 근처 양봉 마감")
    st.write("패턴5 · 엔벨로프 하단 반등 (KOSPI200만): 엔벨로프 하단 터치 후 반전 양봉, RSI 과매도 구간")
    st.write("공통 규칙: 조건 하나라도 빠지면 제외. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")

st.markdown("<div style='text-align:center; color:#888; font-size:13px; margin-top:30px;'>Stock Screener © 2026 Daehyung. All rights reserved.</div>", unsafe_allow_html=True)
