import os
import json
import datetime
import pandas as pd
import numpy as np
from pykrx import stock

# 16:40 KST 실행 기준 - 오늘 날짜를 한국 날짜로
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

def get_rsi(closes, period=14):
    s = pd.Series(closes, dtype=float)
    delta = s.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50).tolist()

def check_p1(df):
    # P1 횡보 후 장대양봉: 30일 박스권 횡보 후 거래량 2배 + 장대양봉으로 박스 상단 돌파
    if len(df) < 35:
        return False
    box = df.iloc[-31:-1]
    box_high = box["종가"].max()
    box_low = box["종가"].min()
    if box_low <= 0:
        return False
    box_range = (box_high - box_low) / box_low
    if not (0 < box_range < 0.08):
        return False
    last = df.iloc[-1]
    prev = df.iloc[-2]
    vol_ma20 = df.iloc[-21:-1]["거래량"].mean()
    if vol_ma20 == 0:
        return False
    vol_ratio = last["거래량"] / vol_ma20
    body = (last["종가"] - last["시가"]) / last["시가"] if last["시가"] > 0 else 0
    if last["종가"] <= box_high:
        return False
    if vol_ratio < 2.0:
        return False
    if body < 0.03:
        return False
    if last["종가"] <= prev["종가"]:
        return False
    return True

def check_p2(df):
    # P2 전고점 돌파 후 N자형: 전고점 돌파 후 눌림이 돌파가 지키고 오늘 양봉 재상승
    if len(df) < 30:
        return False
    # 60~10일 전 고점
    past_high = df.iloc[-60:-10]["종가"].max() if len(df) >= 60 else df.iloc[:-10]["종가"].max()
    # 최근 10일 중 돌파가 있었는지
    breakout_idx = None
    for i in range(len(df)-10, len(df)-1):
        if df.iloc[i]["종가"] > past_high:
            breakout_idx = i
            break
    if breakout_idx is None:
        return False
    # 눌림이 돌파가 지킴 - 돌파 이후 저가가 돌파가 * 0.98 위
    pullback_low = df.iloc[breakout_idx+1:-1]["저가"].min() if breakout_idx+1 < len(df)-1 else 999999
    if pullback_low < past_high * 0.98:
        return False
    last = df.iloc[-1]
    prev = df.iloc[-2]
    if last["종가"] <= prev["종가"]:
        return False
    if last["종가"] <= last["시가"]:
        return False
    if last["종가"] <= past_high:
        return False
    return True

def check_p3(df):
    # P3 쌍바닥: 두번째 바닥이 첫번째보다 높고, 쌍바닥 사이 고점 돌파
    if len(df) < 40:
        return False
    # 첫번째 바닥 60~30일 전, 두번째 바닥 30~1일 전
    first_window = df.iloc[-60:-30] if len(df) >= 60 else df.iloc[:-30]
    second_window = df.iloc[-30:-1]
    low1 = first_window["저가"].min()
    low2 = second_window["저가"].min()
    if low2 <= low1:
        return False
    # 사이 고점 - low1 이후 low2 이전 최고가
    # 간단히: 전체에서 두 저점 사이 구간 고점
    idx_low1 = first_window["저가"].idxmin()
    idx_low2 = second_window["저가"].idxmin()
    # idx는 원본 인덱스, 위치로 변환
    try:
        pos1 = df.index.get_loc(idx_low1) if not isinstance(idx_low1, (int, np.integer)) else idx_low1
        pos2 = df.index.get_loc(idx_low2) if not isinstance(idx_low2, (int, np.integer)) else idx_low2
    except:
        return False
    if pos2 <= pos1:
        return False
    mid_high = df.iloc[pos1:pos2+1]["종가"].max()
    last = df.iloc[-1]
    if last["종가"] <= mid_high:
        return False
    if last["종가"] <= last["시가"]:
        return False
    return True

def check_p4(df):
    # P4 볼린저 스퀴즈: 밴드폭 축소 후 상단 돌파, 고가 근처 양봉 마감
    if len(df) < 30:
        return False
    closes = df["종가"].astype(float)
    ma20 = closes.rolling(20).mean()
    std20 = closes.rolling(20).std()
    upper = ma20 + (std20 * 2)
    # 5일 전 밴드폭이 축소됐는지
    if len(df) < 25:
        return False
    bandwidth_prev = (upper.iloc[-6] - (ma20.iloc[-6] - std20.iloc[-6]*2)) / ma20.iloc[-6] if ma20.iloc[-6] != 0 else 1
    if bandwidth_prev > 0.08:
        return False
    last = df.iloc[-1]
    upper_today = upper.iloc[-1]
    if last["종가"] <= upper_today:
        return False
    if last["종가"] <= last["시가"]:
        return False
    # 고가 근처 마감 - 고가 대비 1% 안
    if last["고가"] > 0 and (last["고가"] - last["종가"]) / last["고가"] > 0.01:
        return False
    return True

def check_p5(df, rsi_list):
    # P5 엔벨로프 하단 반등: KOSPI200만, 하단 터치 후 반전 양봉, RSI 과매도
    if len(df) < 30:
        return False
    closes = df["종가"].astype(float)
    ma20 = closes.rolling(20).mean().iloc[-1]
    if pd.isna(ma20) or ma20 == 0:
        return False
    envelope_low = ma20 * 0.92
    prev = df.iloc[-2]
    last = df.iloc[-1]
    # 어제 저가가 엔벨로프 하단 터치
    if prev["저가"] > envelope_low:
        return False
    rsi_today = rsi_list[-1] if len(rsi_list) > 0 else 50
    if rsi_today > 40:
        return False
    if last["종가"] <= last["시가"]:
        return False
    if last["종가"] <= prev["종가"]:
        return False
    return True

def main():
    # 기준일 - 가장 최근 영업일
    try:
        base_date = stock.get_nearest_business_day_in_a_week()
        base_date_str = base_date.strftime("%Y-%m-%d") if hasattr(base_date, "strftime") else str(base_date)
    except Exception:
        base_date_str = TODAY.strftime("%Y-%m-%d")
    # 60일 전 날짜
    start_date = (TODAY - datetime.timedelta(days=90)).strftime("%Y%m%d")
    end_date = TODAY.strftime("%Y%m%d")
    # KOSPI200 목록
    kospi200 = set()
    try:
        kospi200 = set(stock.get_index_portfolio_deposit_file("1028"))
    except Exception:
        try:
            kospi200 = set(stock.get_index_portfolio_deposit_file("1001"))
        except Exception:
            kospi200 = set()
    # 전종목
    try:
        tickers_kospi = stock.get_market_ticker_list(market="KOSPI")
    except Exception:
        tickers_kospi = []
    try:
        tickers_kosdaq = stock.get_market_ticker_list(market="KOSDAQ")
    except Exception:
        tickers_kosdaq = []
    tickers = list(set(tickers_kospi + tickers_kosdaq))
    print(f"기준일 {base_date_str}, 전종목 {len(tickers)}개")
    stocks = []
    score_map = {"P1": 72, "P2": 78, "P3": 74, "P4": 76, "P5": 70}
    pattern_names = {
        "P1": "횡보 후 장대양봉",
        "P2": "전고점 돌파 후 N자형 상승",
        "P3": "쌍바닥 형성 후 상승",
        "P4": "볼린저 스퀴즈",
        "P5": "엔벨로프 하단 반등",
    }
    for code in tickers:
        try:
            df = stock.get_market_ohlcv_by_date(start_date, end_date, code)
            if df is None or len(df) < 30:
                continue
            df = df.reset_index()
            # 컬럼 이름 통일 - pykrx는 날짜가 인덱스
            # get_market_ohlcv_by_date는 날짜 인덱스 + 시가 고가 저가 종가 거래량
            if "날짜" in df.columns:
                df = df.rename(columns={"날짜": "date"})
            # 종가 등 컬럼 확인
            if "종가" not in df.columns:
                continue
            closes = df["종가"].astype(float).tolist()
            rsi_list = get_rsi(closes)
            # 오늘 데이터가 기준일과 맞는지 - 마지막 행이 오늘 또는 최근 영업일
            last = df.iloc[-1]
            close = float(last["종가"])
            open_p = float(last["시가"])
            change_rate = round((close - float(df.iloc[-2]["종가"])) / float(df.iloc[-2]["종가"]) * 100, 2) if len(df) >= 2 and float(df.iloc[-2]["종가"]) != 0 else 0.0
            vol_ma20 = df.iloc[-21:-1]["거래량"].mean() if len(df) >= 21 else 0
            vol_ratio = round(float(last["거래량"]) / float(vol_ma20), 2) if vol_ma20 and vol_ma20 != 0 else 0.0
            try:
                name = stock.get_market_ticker_name(code)
            except Exception:
                name = code
            is_kospi200 = code in kospi200
            found = []
            if check_p1(df):
                found.append("P1")
            if check_p2(df):
                found.append("P2")
            if check_p3(df):
                found.append("P3")
            if check_p4(df):
                found.append("P4")
            if is_kospi200 and check_p5(df, rsi_list):
                found.append("P5")
            for p in found:
                stocks.append({
                    "code": code,
                    "name": name,
                    "pattern": p,
                    "pattern_name": pattern_names[p],
                    "score": score_map[p],
                    "reason": f"{pattern_names[p]} 조건 충족",
                    "close": int(close),
                    "change_rate": change_rate,
                    "volume_ratio": vol_ratio,
                    "is_kospi200": bool(is_kospi200)
                })
        except Exception as e:
            continue
    # 저장 - result.json
    result = {"date": base_date_str, "count": len(stocks), "stocks": stocks}
    with open(os.path.join(DATA_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    # history 저장 - 날짜별 개수
    counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for s in stocks:
        if s["pattern"] in counts:
            counts[s["pattern"]] += 1
    history_path = os.path.join(DATA_DIR, "discovery_history.json")
    history = []
    if os.path.exists(history_path):
        try:
            with open(history_path, encoding="utf-8") as f:
                history = json.load(f)
        except:
            history = []
    # 같은 날짜 있으면 교체
    history = [h for h in history if h.get("date") != base_date_str]
    history.append({"date": base_date_str, "counts": counts, "total": len(stocks)})
    history = sorted(history, key=lambda x: x.get("date", ""))
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    # details 저장 - 백테스트용
    details_path = os.path.join(DATA_DIR, "discovery_details.json")
    existing = []
    if os.path.exists(details_path):
        try:
            with open(details_path, encoding="utf-8") as f:
                existing = json.load(f)
        except:
            existing = []
    # 같은 날짜+코드 중복 제거 후 추가
    existing = [d for d in existing if not (d.get("date") == base_date_str and any(d.get("code") == s["code"] and d.get("pattern") == s["pattern"] for s in stocks))]
    for s in stocks:
        existing.append({"date": base_date_str, "code": s["code"], "name": s["name"], "pattern": s["pattern"], "close": s["close"]})
    with open(details_path, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)
    print(f"완료: {base_date_str} {len(stocks)}개, {counts}")

if __name__ == "__main__":
    main()
