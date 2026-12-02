# analyze_patterns.py - 전체 파일 (빠른 버전)
# 데이터: 네이버 목록 + KRX 전체 파일을 한 번에 (1~2분이면 끝남)
# 패턴: 최종 5개만, 엄격 필터

import requests
import pandas as pd
import json
import os
from datetime import datetime, timedelta
from pykrx import stock as krx_stock

HEADERS = {"User-Agent": "Mozilla/5.0"}

# ============ 1. 종목 목록 (네이버, 한 번에 100개씩, 20번만) ============

def get_ticker_list(market):
    tickers = []
    page = 1
    while True:
        url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}"
        params = {"page": page, "pageSize": 100}
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=15)
            data = r.json()
            stocks = data.get("stocks", [])
            if not stocks:
                break
            for s in stocks:
                tickers.append({"code": s["itemCode"], "name": s["stockName"]})
            if len(stocks) < 100:
                break
            page += 1
            if page > 30:
                break
        except:
            break
    return tickers

def get_kospi200_set():
    # KOSPI200은 KRX에서 한 번에 가져오기
    try:
        df = krx_stock.get_index_portfolio_deposit_file("1001")
        return set(df.index.tolist())
    except:
        return set()

# ============ 2. 주가 한 번에 가져오기 (핵심 - 이게 빨라) ============

def get_all_ohlcv():
    # KRX 전체 종목을 한 번에 가져오기 - 2,000개를 1번에
    # 하나씩이 아니라, 전체 파일을 1번에 받는 거야
    end = datetime.now()
    start = end - timedelta(days=300)
    s = start.strftime("%Y%m%d")
    e = end.strftime("%Y%m%d")
    print(f"전체 주가 한 번에 가져오는 중: {s} ~ {e}")
    # pykrx의 전체 조회 - 1번 호출로 전체 종목
    df = krx_stock.get_market_ohlcv_by_ticker(s, e, market="ALL")
    # df는 (날짜, 종목코드) 멀티인덱스
    return df

# ============ 3. 지표 ============

def calc_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss.replace(0, 0.0001)
    return 100 - (100 / (1 + rs))

# ============ 4. 패턴 1~5 (전과 똑같음) ============

def check_p1(df):
    if len(df) < 35:
        return None
    last30 = df.tail(30)
    high30 = last30["고가"].max()
    low30 = last30["저가"].min()
    if low30 == 0 or (high30 - low30) / low30 * 100 > 10:
        return None
    today = df.iloc[-1]
    prev = df.iloc[-2]
    up = (today["종가"] - prev["종가"]) / prev["종가"] * 100 if prev["종가"] != 0 else 0
    if up < 8 or today["종가"] <= today["시가"]:
        return None
    score_candle = 35 if up >= 10 else 25
    vol_avg = df.tail(21).head(20)["거래량"].mean()
    if vol_avg == 0:
        return None
    vol_ratio = today["거래량"] / vol_avg
    if vol_ratio >= 3:
        score_vol = 30
    elif vol_ratio >= 2:
        score_vol = 20
    else:
        return None
    return {"pattern": "P1", "score": 35 + score_candle + score_vol, "detail": f"횡보 35 + 양봉 {score_candle} + 거래량 {score_vol}"}

def check_p2(df):
    if len(df) < 40:
        return None
    past30 = df.tail(31).head(30)
    high30 = past30["고가"].max()
    today = df.iloc[-1]
    if today["종가"] <= high30 or today["종가"] <= today["시가"]:
        return None
    last5 = df.tail(6).head(5)
    for _, row in last5.iterrows():
        if row["저가"] < high30:
            return None
    ma5 = df["종가"].rolling(5).mean().iloc[-1]
    if today["종가"] < ma5:
        return None
    vol_avg = df.tail(21).head(20)["거래량"].mean()
    if vol_avg == 0:
        return None
    vol_ratio = today["거래량"] / vol_avg
    if vol_ratio >= 2:
        score_re = 50
    elif vol_ratio >= 1.5:
        score_re = 30
    else:
        return None
    return {"pattern": "P2", "score": 25 + 25 + score_re, "detail": f"돌파 25 + 눌림 25 + 재상승 {score_re}"}

def check_p3(df):
    if len(df) < 50:
        return None
    ma30 = df["종가"].rolling(30).mean().iloc[-1]
    ma10 = df["종가"].rolling(10).mean().iloc[-1]
    if not (ma30 > ma10):
        return None
    recent60 = df.tail(60).copy().reset_index(drop=True)
    idx1 = recent60["저가"].idxmin()
    low1 = recent60.loc[idx1, "저가"]
    vol1 = recent60.loc[idx1, "거래량"]
    after = recent60.iloc[idx1+7:]
    if len(after) == 0:
        return None
    idx2_rel = after["저가"].idxmin()
    low2 = after.loc[idx2_rel, "저가"]
    vol2 = after.loc[idx2_rel, "거래량"]
    if vol1 > 0 and vol2 > vol1 * 1.2:
        return None
    if low2 < low1 * 0.95:
        return None
    between = recent60.iloc[idx1:idx2_rel+1]
    if len(between) == 0:
        return None
    mid_high = between["고가"].max()
    today = df.iloc[-1]
    if today["종가"] <= mid_high:
        return None
    vol_avg = df.tail(21).head(20)["거래량"].mean()
    if vol_avg == 0:
        return None
    vol_ratio = today["거래량"] / vol_avg
    if vol_ratio >= 3:
        score_vol = 30
    elif vol_ratio >= 2:
        score_vol = 20
    elif vol_ratio >= 1.5:
        score_vol = 15
    else:
        return None
    return {"pattern": "P3", "score": 30 + 40 + score_vol, "detail": f"쌍바닥 30 + 돌파 40 + 거래량 {score_vol}"}

def check_p4(df):
    if len(df) < 30:
        return None
    close = df["종가"]
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    upper = ma20 + 2*std20
    band_width = (upper - (ma20 - 2*std20)) / ma20 * 100
    last20_width = band_width.tail(20)
    if (last20_width > 10).any():
        return None
    today = df.iloc[-1]
    upper_today = upper.iloc[-1]
    if upper_today == 0:
        return None
    over = (today["종가"] - upper_today) / upper_today * 100
    if over < 1:
        yesterday = df.iloc[-2]
        upper_y = upper.iloc[-2]
        over_y = (yesterday["종가"] - upper_y) / upper_y * 100 if upper_y != 0 else 0
        if not (over_y >= 1 and today["종가"] >= upper_today):
            return None
    vol_avg = df.tail(21).head(20)["거래량"].mean()
    if vol_avg == 0:
        return None
    vol_ratio = today["거래량"] / vol_avg
    if vol_ratio >= 2:
        score_vol = 25
    elif vol_ratio >= 1.5:
        score_vol = 20
    else:
        return None
    if today["종가"] <= today["시가"]:
        return None
    if today["고가"] == today["저가"]:
        return None
    pos = (today["종가"] - today["저가"]) / (today["고가"] - today["저가"]) * 100
    if pos < 60:
        return None
    return {"pattern": "P4", "score": 30 + 30 + score_vol + 15, "detail": f"스퀴즈 30 + 돌파 30 + 거래량 {score_vol} + 캔들 15"}

def check_p5(df, is_kospi200):
    if not is_kospi200 or len(df) < 70:
        return None
    close = df["종가"]
    ma20 = close.rolling(20).mean()
    env_low = ma20 * 0.85
    today = df.iloc[-1]
    low_today = env_low.iloc[-1]
    if low_today == 0:
        return None
    diff = abs(today["저가"] - low_today) / low_today * 100
    if diff > 2 and today["저가"] > low_today:
        return None
    rsi = calc_rsi(close)
    rsi_today = rsi.iloc[-1]
    if pd.isna(rsi_today) or rsi_today > 40:
        return None
    ma60 = close.rolling(60).mean()
    ma60_today = ma60.iloc[-1]
    ma60_prev = ma60.iloc[-6]
    if pd.isna(ma60_today) or pd.isna(ma60_prev) or ma60_prev == 0:
        return None
    slope = (ma60_today - ma60_prev) / ma60_prev * 100
    if slope < -0.5:
        return None
    if today["종가"] <= today["시가"]:
        return None
    if today["고가"] == today["저가"]:
        return None
    pos = (today["종가"] - today["저가"]) / (today["고가"] - today["저가"]) * 100
    if pos < 50:
        return None
    vol5_avg = df.tail(6).head(5)["거래량"].mean()
    if vol5_avg == 0 or today["거래량"] > vol5_avg * 1.2:
        return None
    return {"pattern": "P5", "score": 30 + 20 + 20 + 20 + 10, "detail": "하단 30 + KOSPI200 20 + RSI 20 + 추세 20 + 반전 10"}

# ============ 5. 메인 - 한 번에 가져와서 빠르게 ============

def main():
    print("종목 목록 가져오는 중...")
    kospi = get_ticker_list("KOSPI")
    kosdaq = get_ticker_list("KOSDAQ")
    name_map = {x["code"]: x["name"] for x in kospi + kosdaq}
    print(f"종목 수: {len(name_map)}")
    kospi200 = get_kospi200_set()
    print(f"KOSPI200 수: {len(kospi200)}")

    print("전체 주가 한 번에 가져오는 중... (이게 1~2분이면 끝남)")
    all_df = get_all_ohlcv()
    # all_df 인덱스가 (날짜, 종목코드)야
    dates = sorted(set(all_df.index.get_level_values(0)))
    latest = dates[-1].strftime("%Y-%m-%d") if hasattr(dates[-1], "strftime") else str(dates[-1])
    print(f"날짜 목록 200개: {[str(d)[:10] for d in dates[-5:]]}")
    print(f"최신일 후보: {latest}")

    results = []
    # 종목별로 잘라서 패턴 체크
    for code, group in all_df.groupby(level=1):
        if code not in name_map:
            continue
        df = group.reset_index(level=1, drop=True).reset_index()
        df = df.rename(columns={"index": "날짜"})
        # 컬럼 이름 맞추기 (pykrx는 시가, 고가, 저가, 종가, 거래량)
        if len(df) < 60:
            continue
        # 최신일만 계산 - 마지막 날짜가 latest인 종목만
        last_date = df.iloc[-1]["날짜"]
        last_str = last_date.strftime("%Y-%m-%d") if hasattr(last_date, "strftime") else str(last_date)[:10]
        if last_str != latest:
            continue
        is200 = code in kospi200
        for fn in [check_p1, check_p2, check_p3, check_p4]:
            r = fn(df)
            if r:
                r["code"] = code
                r["name"] = name_map[code]
                r["close"] = float(df.iloc[-1]["종가"])
                r["date"] = latest
                results.append(r)
        r5 = check_p5(df, is200)
        if r5:
            r5["code"] = code
            r5["name"] = name_map[code]
            r5["close"] = float(df.iloc[-1]["종가"])
            r5["date"] = latest
            results.append(r5)

    print(f"발견 {len(results)}개, 최신일 {latest}")
    os.makedirs("data", exist_ok=True)
    out = {"date": latest, "count": len(results), "results": results}
    with open("data/result.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    with open(f"data/{latest}.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"SAVED result.json {len(results)}개")

if __name__ == "__main__":
    main()
