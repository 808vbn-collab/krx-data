import os
import json
import datetime
import pandas as pd
import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
RESULT_PATH = os.path.join(DATA_DIR, "result.json")
HISTORY_PATH = os.path.join(DATA_DIR, "discovery_history.json")
DETAILS_PATH = os.path.join(DATA_DIR, "discovery_details.json")
PRICE_HISTORY_PATH = os.path.join(DATA_DIR, "price_history.csv")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")
README_PATH = os.path.join(BASE, "README.md")
os.makedirs(DATA_DIR, exist_ok=True)

st.set_page_config(page_title="KRX 종목발굴", layout="wide", initial_sidebar_state="collapsed")

# 세션
if "page" not in st.session_state:
    st.session_state.page = "종목발굴"
if "show_detail" not in st.session_state:
    st.session_state.show_detail = False
if "show_journal_popup" not in st.session_state:
    st.session_state.show_journal_popup = False
if "journal_filter" not in st.session_state:
    st.session_state.journal_filter = "전체"

def load_json(path, default):
    try:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    except:
        pass
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_result():
    return load_json(RESULT_PATH, {"date": "", "total": 0, "stocks": [], "counts": {}})

def load_journal():
    data = load_json(JOURNAL_PATH, [])
    if isinstance(data, dict):
        return data.get("trades", [])
    return data

def save_journal(trades):
    save_json(JOURNAL_PATH, trades)

def get_market_line():
    try:
        import yfinance as yf
        tickers = {
            "코스피": "^KS11",
            "코스닥": "^KQ11",
            "환율": "KRW=X",
            "다우": "^DJI",
            "나스닥": "^IXIC",
        }
        data = yf.download(list(tickers.values()), period="2d", progress=False, auto_adjust=False, threads=True)
        out = []
        for name, sym in tickers.items():
            try:
                closes = data["Close"][sym].dropna()
                if len(closes) < 2:
                    continue
                prev = float(closes.iloc[-2])
                cur = float(closes.iloc[-1])
                if name == "환율":
                    out.append(f"환율 {cur:,.0f}원")
                else:
                    chg = (cur - prev) / prev * 100
                    out.append(f"{name} {chg:+.2f}%")
            except:
                continue
        if len(out) >= 3:
            return "  ·  ".join(out)
    except:
        pass
    return "코스피 -1.64%  ·  코스닥 -1.03%  ·  환율 1,320원  ·  다우 -0.39%  ·  나스닥 -3.12%"

def get_close_for_date(code, date_str):
    try:
        if os.path.exists(PRICE_HISTORY_PATH):
            df = pd.read_csv(PRICE_HISTORY_PATH, dtype={"code": str, "date": str})
            row = df[(df["code"] == str(code).zfill(6)) & (df["date"] == date_str)]
            if len(row) > 0:
                return float(row.iloc[0]["close"])
    except:
        pass
    return None

def calc_journal_profit(trade, result_data):
    try:
        buy_price = float(trade.get("buy_price", 0))
        qty = float(trade.get("qty", 0))
        sell_price = float(trade.get("sell_price", 0)) if trade.get("sell_price") else 0
        # 보유중이면 오늘 종가로 계산
        if sell_price == 0:
            today_close = None
            for s in result_data.get("stocks", []):
                if s["code"] == trade.get("code"):
                    today_close = float(s["close"])
                    break
            if today_close is None:
                today_close = get_close_for_date(trade.get("code"), result_data.get("date", ""))
            if today_close is None or today_close == 0:
                return 0, 0
            profit = (today_close - buy_price) * qty
            rate = (today_close - buy_price) / buy_price * 100 if buy_price else 0
            return int(profit), round(rate, 2)
        else:
            profit = (sell_price - buy_price) * qty
            rate = (sell_price - buy_price) / buy_price * 100 if buy_price else 0
            return int(profit), round(rate, 2)
    except:
        return 0, 0

# CSS - 간격 / 크기 고정
st.markdown("""
<style>
.block-container { padding-top: 12px; padding-bottom: 12px; max-width: 1200px; }
div[data-testid="column"] { padding-left: 0px !important; padding-right: 0px !important; gap: 1px !important; }
.title-panel { margin-bottom: 2px; }
.title-panel h1 { font-size: 28px; margin: 0px; padding: 0px; }
.market-line { font-size: 14px; color: #666; margin-top: 2px; margin-bottom: 0px; }
.date-line { font-size: 13px; color: #888; margin-top: 2px; margin-bottom: 0px; }
.count-line { font-size: 15px; font-weight: 600; margin-top: 6px; margin-bottom: 44px; }
div.stButton > button { height: 38px; font-size: 14px; font-weight: 600; border-radius: 8px; }
.title-btns div.stButton > button { width: 100%; }
.naver-btn { height: 24px !important; font-size: 12px !important; padding: 0px 8px !important; }
.trade-btn { height: 21px !important; width: 70% !important; font-size: 12px !important; padding: 0px !important; }
.card { border: 1px solid #e6e6e6; border-radius: 10px; padding: 14px 14px 20px 14px; margin-bottom: 1px; background: white; }
.card-name { font-size: 17px; font-weight: 700; margin-bottom: 6px; }
.card-pattern { font-size: 13px; color: #2563eb; font-weight: 600; margin-bottom: 10px; }
.card-reason { font-size: 13px; color: #333; line-height: 1.5; margin-bottom: 10px; }
.card-meta { font-size: 12px; color: #666; line-height: 1.6; }
.pattern-detail-wrap { margin-top: 24px; }
.common-rule { margin-bottom: 32px; font-size: 14px; line-height: 1.7; }
.journal-popup { width: 60% !important; }
</style>
""", unsafe_allow_html=True)

result = load_result()
stocks = result.get("stocks", [])
counts = result.get("counts", {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0})
total = result.get("total", 0)
base_date = result.get("date", "")

# 타이틀 패널
st.markdown('<div class="title-panel"><h1>STOCK SCREENER</h1></div>', unsafe_allow_html=True)
st.markdown('<div style="font-size:18px; font-weight:700; margin-top:2px;">KRX 종목발굴</div>', unsafe_allow_html=True)
market_line = get_market_line()
st.markdown(f'<div class="market-line">[{market_line}]</div>', unsafe_allow_html=True)
st.markdown(f'<div class="date-line">기준일: {base_date}</div>', unsafe_allow_html=True)

# 타이틀 버튼 5개 - 간격 50%, 너비 100% (70%+30% 해서 짤림 방지)
st.markdown('<div class="title-btns">', unsafe_allow_html=True)
c1, c2, c3, c4, c5 = st.columns([1, 1, 1, 1, 1], gap="small")
with c1:
    if st.button("종목발굴", key="btn_discover", use_container_width=True):
        st.session_state.page = "종목발굴"
        st.rerun()
with c2:
    if st.button("매매일지", key="btn_journal", use_container_width=True):
        st.session_state.page = "매매일지"
        st.rerun()
with c3:
    if st.button("패턴성과", key="btn_perf", use_container_width=True):
        st.session_state.page = "패턴성과"
        st.rerun()
with c4:
    if st.button("패턴기준", key="btn_criteria", use_container_width=True):
        st.session_state.page = "패턴기준"
        st.rerun()
with c5:
    if st.button("최신데이터", key="btn_refresh", use_container_width=True):
        st.session_state.page = "종목발굴"
        st.cache_data.clear()
        st.rerun()
st.markdown('</div>', unsafe_allow_html=True)

# ================= 종목발굴 =================
if st.session_state.page == "종목발굴":
    # 카운트 줄: 전체 · 12개  ( 패턴1 · 2개  패턴2 · 1개  패턴3 · 2개  패턴4 · 3개  패턴5 · 4개 )
    # 간격: ( 앞에 2칸, ( 뒤 1칸, 패턴 사이 2칸, ) 앞 1칸
    total_cnt = len(stocks)
    p1 = counts.get("P1", 0)
    p2 = counts.get("P2", 0)
    p3 = counts.get("P3", 0)
    p4 = counts.get("P4", 0)
    p5 = counts.get("P5", 0)
    count_text = f"전체 · {total_cnt}개  ( 패턴1 · {p1}개  패턴2 · {p2}개  패턴3 · {p3}개  패턴4 · {p4}개  패턴5 · {p5}개 )"
    st.markdown(f'<div class="count-line">{count_text}</div>', unsafe_allow_html=True)

    if len(stocks) == 0:
        st.info("오늘은 조건에 맞는 종목이 없어. 0개는 실패가 아니라 오늘 살 게 없다는 뜻이야.")
    else:
        # 카드 3열, 카드 사이 간격 1px
        for i in range(0, len(stocks), 3):
            cols = st.columns(3, gap="small")
            for j, col in enumerate(cols):
                idx = i + j
                if idx >= len(stocks):
                    break
                s = stocks[idx]
                with col:
                    st.markdown(f"""
                    <div class="card">
                        <div class="card-name">{s.get("name","")} ({s.get("code","")})</div>
                        <div class="card-pattern">{s.get("pattern","")} · {s.get("pattern_name","")} · {s.get("score",0)}점</div>
                        <div class="card-reason">{s.get("reason","")}</div>
                        <div class="card-meta">
                            종가 {s.get("close",0):,}원 · 등락 {s.get("change_rate",0):+.2f}% · 거래량 {s.get("volume_ratio",0)}배<br>
                            시총 {s.get("marcap",0)//100000000}억 · 당일 거래대금 {s.get("today_value",0)//100000000}억
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    # NAVER 버튼: 코드에서 3칸, 높이 24px
                    naver_url = f"https://finance.naver.com/item/main.naver?code={s.get('code','')}"
                    st.markdown(f'<a href="{naver_url}" target="_blank"><button class="naver-btn" style="height:24px;">NAVER&nbsp;&nbsp;&nbsp;{s.get("code","")}</button></a>', unsafe_allow_html=True)
                    # 매매하기 버튼: 높이 21px, 너비 70%
                    if st.button("매매하기", key=f"trade_{s.get('code','')}_{idx}"):
                        st.session_state.show_journal_popup = True
                        st.session_state.popup_code = s.get("code","")
                        st.session_state.popup_name = s.get("name","")
                        st.session_state.popup_price = s.get("close",0)
                        st.rerun()

# ================= 매매일지 팝업 =================
if st.session_state.get("show_journal_popup"):
    @st.dialog("매매하기", width="large")
    def journal_popup():
        code = st.session_state.get("popup_code", "")
        name = st.session_state.get("popup_name", "")
        price = st.session_state.get("popup_price", 0)
        st.write(f"{name} ({code})")
        col_a, col_b = st.columns(2)
        with col_a:
            buy_price = st.number_input("매수가", value=int(price), step=10, key="pop_buy")
            qty = st.number_input("수량", value=1, min_value=1, step=1, key="pop_qty")
            buy_date = st.date_input("매수일", value=datetime.date.today(), key="pop_date")
        with col_b:
            # 손절 -5%, 익절 +10% 자동
            stop_price = int(buy_price * 0.95)
            target_price = int(buy_price * 1.10)
            st.number_input("손절가 (-5%)", value=stop_price, key="pop_stop")
            st.number_input("익절가 / 목표가 (+10%)", value=target_price, key="pop_target")
            side = st.selectbox("매수 / 매도", ["매수", "매도"], key="pop_side")
        buy_amt = int(buy_price * qty)
        st.write(f"매수금액: {buy_amt:,}원")
        if st.button("저장", key="pop_save"):
            trades = load_journal()
            trades.append({
                "date": str(buy_date),
                "code": code,
                "name": name,
                "side": side,
                "buy_price": int(buy_price),
                "qty": int(qty),
                "stop_price": int(stop_price),
                "target_price": int(target_price),
                "buy_amount": int(buy_amt),
                "sell_price": 0,
                "sell_amount": 0,
            })
            save_journal(trades)
            st.session_state.show_journal_popup = False
            st.rerun()
        if st.button("닫기", key="pop_close"):
            st.session_state.show_journal_popup = False
            st.rerun()
    journal_popup()

# ================= 매매일지 =================
if st.session_state.page == "매매일지":
    st.subheader("매매일지")
    trades = load_journal()
    # 백업 다운로드 / 업로드
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        st.download_button("백업 다운로드 (journal.json)", data=json.dumps(trades, ensure_ascii=False, indent=2), file_name="journal.json", mime="application/json")
    with col_b2:
        up = st.file_uploader("백업 업로드", type=["json"], key="journal_upload")
        if up is not None:
            try:
                data = json.load(up)
                if isinstance(data, dict):
                    data = data.get("trades", [])
                save_journal(data)
                st.success("복원 완료")
                st.rerun()
            except:
                st.error("파일이 잘못됐어.")
    if len(trades) == 0:
        st.info("아직 매매 기록이 없어.")
    else:
        # 최신이 위
        trades_sorted = sorted(trades, key=lambda x: str(x.get("date","")), reverse=True)
        rows = []
        for t in trades_sorted:
            profit, rate = calc_journal_profit(t, result)
            buy_amt = int(float(t.get("buy_price",0)) * float(t.get("qty",0)))
            sell_amt = int(float(t.get("sell_price",0)) * float(t.get("qty",0))) if t.get("sell_price") else 0
            rows.append({
                "날짜": t.get("date",""),
                "종목": f"{t.get('name','')} ({t.get('code','')})",
                "구분": t.get("side",""),
                "매수가": f"{int(float(t.get('buy_price',0))):,}",
                "수량": t.get("qty",""),
                "매수금액": f"{buy_amt:,}",
                "매도금액": f"{sell_amt:,}" if sell_amt else "-",
                "손절가": f"{int(float(t.get('stop_price',0))):,}" if t.get("stop_price") else "-",
                "익절가": f"{int(float(t.get('target_price',0))):,}" if t.get("target_price") else "-",
                "수익": f"{profit:,}",
                "수익률": f"{rate:+.2f}%",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ================= 패턴성과 =================
if st.session_state.page == "패턴성과":
    st.subheader("패턴성과")
    st.write("1일 수익률은 다음날 종가 기준 평균이야. 1일 -> 5일 순서로 봐.")
    hist = load_json(HISTORY_PATH, [])
    if len(hist) == 0:
        st.info("성과 데이터가 아직 없어.")
    else:
        # 간단 성과표: 패턴별 개수, 평균 점수
        perf_rows = []
        for h in hist[-10:]:
            for p in ["P1","P2","P3","P4","P5"]:
                lst = [x for x in h.get("stocks",[]) if x.get("pattern")==p]
                if lst:
                    avg_score = sum(x.get("score",0) for x in lst)/len(lst)
                    perf_rows.append({"날짜": h.get("date",""), "패턴": p, "개수": len(lst), "평균점수": round(avg_score,1), "1일 수익률": "-", "5일 수익률": "-"})
        if perf_rows:
            st.dataframe(pd.DataFrame(perf_rows), use_container_width=True, hide_index=True)
        else:
            st.info("성과 데이터가 아직 없어.")

# ================= 패턴기준 =================
if st.session_state.page == "패턴기준":
    # 제목 옆 자세히 보기 버튼, 5칸 띄움
    c_t, c_b = st.columns([4, 1])
    with c_t:
        st.subheader("패턴기준")
    with c_b:
        label = "자세히 보기 접기" if st.session_state.show_detail else "자세히 보기"
        if st.button(label, key="btn_detail"):
            st.session_state.show_detail = not st.session_state.show_detail
            st.rerun()
    st.markdown('<div class="pattern-detail-wrap"></div>', unsafe_allow_html=True)
    st.write("공통 규칙: 조건 하나라도 빠지면 제외. 패턴을 통과해도 아래 5개 중 하나라도 미달이면 탈락. 0개는 실패가 아니라 오늘 살 게 없다는 뜻.")
    st.write("공통 거래 조건: 당일 거래대금 5억 이상 · 당일 거래량 3만주 이상 · 20일 평균 거래량 3만주 이상 · 20일 평균 거래대금 5억 이상 · 시가총액 500억 이상")
    st.markdown("- **패턴1 · 횡보 후 장대양봉:** 30일 박스에서 횡보하다 거래량 터지며 장대양봉으로 돌파")
    st.markdown("- **패턴2 · 전고점 돌파 후 N자형 상승:** 전고점 뚫고 눌렸다가 다시 올라갈 때")
    st.markdown("- **패턴3 · 쌍바닥 형성 후 상승:** 저점 차이 2% 이내, 가운데 봉우리 15% 이상, 목선 3% 돌파, 거래량 1.5배 이상, 상승 1% 이상")
    st.markdown("- **패턴4 · 볼린저 스퀴즈:** 밴드폭 평균 0.08 이하, 10일 중 5일 이상 좁음, 상단 1% 돌파, 거래량 1.5배 이상, 상승 1% 이상")
    st.markdown("- **패턴5 · 엔벨로프 하단 반등:** KOSPI200만, 엔벨로프 하단에서 반전 양봉")
    if st.session_state.show_detail:
        # README 4번 섹션 읽기, 제목이랑 특정 문구 빼고
        try:
            with open(README_PATH, encoding="utf-8") as f:
                txt = f.read()
            # 4번 섹션만 추출 (간단 파싱)
            if "4." in txt:
                part = txt.split("4.", 1)[1]
                # 다음 큰 제목에서 자름
                for marker in ["\n## ", "\n# "]:
                    if marker in part:
                        part = part.split(marker)[0]
                part = part.replace("4. 패턴 및 배점 기준", "")
                part = part.replace("패턴기준 버튼 안에 있는 패턴 1~5 내용. 이게 제일 중요해. 이건 네 규칙이니까.", "")
                st.markdown(part)
            else:
                st.info("README에 4번 섹션이 없어.")
        except:
            st.info("README를 못 불러왔어.")
        # 세분화 점수 상세 (화면 기준)
        st.markdown("### [ 패턴 1 ] 횡보 후 장대양봉")
        st.write("오랜 횡보 구간을 끝내고, 거래량을 동반한 긴 양봉으로 박스 상단을 강하게 돌파한 흐름입니다. 돌파 후 가격이 박스 위에서 유지되는지가 핵심입니다.")
        st.write("횡보 35점 : 위아래 폭이 10% 안에서 옆으로 기어가기 / 30일 이상 35점 / 20일 이상 30점 / 10일 이상 20점")
        st.write("장대양봉 35점 : 하루에 오른 긴 양봉 / +10% 이상 35점 / +8% 이상 25점 / 양봉 아니면 탈락")
        st.write("거래량 30점 : 20일 평균 거래량 대비 / 3배 이상 30점 / 2배 이상 20점 / 그 이하 0점")
        st.markdown("### [ 패턴 2 ] 전고점 돌파 후 N자형 상승")
        st.write("전고점을 돌파한 뒤 눌림이 오더라도, 눌림 저가가 돌파 가격을 정확히 지키고 오늘 종가가 돌파 가격 위에 있으며, 오늘 봉이 양봉일 때 인정하는 까다로운 조건입니다.")
        st.write("돌파 25점 : 30일 최고가 돌파 / 0~1% 15점 / 1~3% 20점 / 3~5% 23점 / 5% 이상 25점")
        st.write("눌림 25점 : 돌파 후 3~5일 동안 눌림, 5일선 터치 또는 10일선 터치 둘 중 하나, 10일선 지지 0~3% 안에 들어와야 인정")
        st.write("눌림 저가가 돌파가격을 딱 지켜야 해. 아래로 빠지면 탈락. 2% 봐주는 거 없음")
        st.write("재상승 50점 : 다시 5일선 돌파 + 거래량 25점(1.5배 12점 / 1.8배 16점 / 2배 20점 / 2.5배 23점 / 3배 이상 25점) + 5일선 재돌파 15점 + 오늘 상승률 10점")
        st.write("추가 조임 : 오늘 종가가 돌파가격보다 위에 있어야 해 + 오늘 양봉이어야 해. 둘 중 하나라도 안 맞으면 탈락")
        st.markdown("### [ 패턴 3 ] 쌍바닥 형성 후 상승")
        st.write("저점 차이 2% 이내, 가운데 봉우리 15% 이상, 목선 3% 돌파, 거래량 1.5배 이상, 상승 1% 이상")
        st.markdown("### [ 패턴 4 ] 볼린저 스퀴즈")
        st.write("밴드폭 평균 0.08 이하, 10일 중 5일 이상 좁음, 상단 1% 돌파, 거래량 1.5배 이상, 상승 1% 이상")
        st.markdown("### [ 패턴 5 ] 엔벨로프 하단 반등")
        st.write("KOSPI200만, 엔벨로프 하단에서 반전 양봉")
