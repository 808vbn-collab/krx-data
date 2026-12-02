# analyze_patterns.py - 전체 파일
# 데이터: 네이버 금융 (당일 저녁 바로 들어옴, KRX보다 빠름)
# 패턴: 최종 5개만, 엄격 필터

import requests
import pandas as pd
import json
import os
from datetime import datetime, timedelta

HEADERS = {"User-Agent": "Mozilla/5.0"}

# ============ 1. 종목 목록 가져오기 (네이버) ============

def get_ticker_list(market):
    # market: KOSPI 또는 KOSDAQ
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
    # KOSPI200 종목만 모으기
    kospi200 = set()
    page = 1
    while True:
        url = "https://m.stock.naver.com/api/index/KOSPI200/constituents"
        params = {"page": page, "pageSize": 100}
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=15)
            data = r.json()
            stocks = data.get("stocks", [])
            if not stocks:
                break
            for s in stocks:
                kospi200.add(s["itemCode"])
            if len(stocks) < 100:
                break
            page += 1
            if page > 5:
                break
        except:
            break
    return kospi200

# ============ 2. 주가 가져오기 (네이버, 당일 데이터) ============

def get_ohlcv_naver(code, days=250):
    end = datetime.now()
    start = end - timedelta(days=days+60)
    url = "https://api.finance.naver.com/siseJson.naver"
    params = {
        "symbol": code,
        "requestType": 1,
        "startTime": start.strftime("%Y%m%d"),
        "endTime": end.strftime("%Y%m%d"),
        "timeframe": "day"
    }
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=15)
        lines = r.text.strip().split("\n")
        rows = []
        for line in lines[1:]:
            line = line.strip().strip(",[]")
            if not line:
                continue
            parts = [p.strip().strip('"') for p in line.split(",")]
            if len(parts) < 6:
                continue
            try:
                rows.append({
                    "날짜": parts[0],
                    "시가": float(parts[1]),
                    "고가": float(parts[2]),
                    "저가": float(parts[3]),
                    "종가": float(parts[4]),
                    "거래량": float(parts[5]),
                })
            except:
                continue
        df = pd.DataFrame(rows)
        if len(df) == 0:
            return df
        df["날짜"] = pd.to_datetime(df["날짜"], format="%Y%m%d")
        df = df.sort_values("날짜").tail(days)
        df = df.reset_index(drop=True)
        return df
    except:
        return pd.DataFrame()

# ============ 3. 지표 계산 ============

def calc_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss.replace(0, 0.0001)
    rsi = 100 - (100 / (1 + rs))
    return rsi

# ============ 4. 패턴 1~5 ============

def check_p1(df):
    # P1 횡보 후 장대양봉
    if len(df) < 35:
        return None
    recent = df.tail(35).copy()
    # 횡보: 30일 이상, 위아래 폭 10% 안
    # 여기서는 최근 30일 기준
    last30 = df.tail(30)
    high30 = last30["고가"].max()
    low30 = last30["저가"].min()
    if low30 == 0:
        return None
    width = (high30 - low30) / low30 * 100
    if width > 10:
        return None
    # 횡보 기간 점수
    # 30일 이상 유지면 35점 (최근 30일 횡보면)
    score_box = 35
    # 오늘 봉
    today = df.iloc[-1]
    prev = df.iloc[-2]
    # 장대양봉: 오늘 종가 상승률
    up = (today["종가"] - prev["종가"]) / prev["종가"] * 100 if prev["종가"] != 0 else 0
    if up < 8:
        return None
    if today["종가"] <= today["시가"]:
        return None  # 양봉 아니면 탈락
    if up >= 10:
        score_candle = 35
    elif up >= 8:
        score_candle = 25
    else:
        return None
    # 거래량: 20일 평균 대비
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
    total = score_box + score_candle + score_vol
    return {"pattern": "P1", "score": total, "detail": f"횡보 {score_box} + 양봉 {score_candle} + 거래량 {score_vol}"}

def check_p2(df):
    # P2 전고점 돌파 후 N자형 상승 - 까다로운 버전
    if len(df) < 40:
        return None
    # 30일 최고가
    past30 = df.tail(31).head(30)
    high30 = past30["고가"].max()
    today = df.iloc[-1]
    # 오늘 종가가 돌파가격 위에 있어야 함 + 오늘 양봉
    if today["종가"] <= high30:
        return None
    if today["종가"] <= today["시가"]:
        return None
    # 돌파 후 눌림: 최근 1~5일 중 5일선 터치 또는 이탈, 10일선 터치
    # 간단히: 지난 5일 중 저가가 돌파가격을 지켜야 함
    last5 = df.tail(6).head(5)
    for _, row in last5.iterrows():
        if row["저가"] < high30:
            return None  # 눌림 저가가 돌파가격 아래로 빠지면 탈락, 봐주기 없음
    # 재상승: 다시 5일선 돌파 + 거래량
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
    total = 25 + 25 + score_re
    return {"pattern": "P2", "score": total, "detail": f"돌파 25 + 눌림 25 + 재상승 {score_re}"}

def check_p3(df):
    # P3 쌍바닥 형성 후 상승
    if len(df) < 50:
        return None
    # 하향추세: 30일 평균 > 10일 평균
    ma30 = df["종가"].rolling(30).mean().iloc[-1]
    ma10 = df["종가"].rolling(10).mean().iloc[-1]
    if not (ma30 > ma10):
        return None
    # 최근 60일에서 두 바닥 찾기 (간단 버전: 최근 60일 최저점 2개)
    recent60 = df.tail(60).copy().reset_index(drop=True)
    # 첫 번째 바닥: 전체에서 가장 낮은 날
    idx1 = recent60["저가"].idxmin()
    low1 = recent60.loc[idx1, "저가"]
    vol1 = recent60.loc[idx1, "거래량"]
    # 두 번째 바닥: 첫 바닥 이후 7일 이상 뒤에서 가장 낮은 날
    after = recent60.iloc[idx1+7:]
    if len(after) == 0:
        return None
    idx2_rel = after["저가"].idxmin()
    low2 = after.loc[idx2_rel, "저가"]
    vol2 = after.loc[idx2_rel, "거래량"]
    # 두 바닥 사이 7일 이상은 이미 보장
    # 두 번째 바닥 거래량이 첫 번째보다 20%까지만 많아도 됨, 그 이상이면 탈락
    if vol1 > 0 and vol2 > vol1 * 1.2:
        return None
    # 두 번째 바닥이 첫 번째보다 크게 깨지면 탈락 (여기서는 5%까지 허용, 그 이상 깨지면 탈락)
    if low2 < low1 * 0.95:
        return None
    # 오른쪽 바닥이 왼쪽보다 높을 때 가점 (여기서는 조건으로 안 하고, 점수에 반영)
    # 쌍바닥 사이 고점 돌파
    between = recent60.iloc[idx1:idx2_rel+1]
    if len(between) == 0:
        return None
    mid_high = between["고가"].max()
    today = df.iloc[-1]
    if today["종가"] <= mid_high:
        return None
    # 거래량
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
    total = 30 + 40 + score_vol
    return {"pattern": "P3", "score": total, "detail": f"쌍바닥 30 + 돌파 40 + 거래량 {score_vol}"}

def check_p4(df):
    # P4 볼린저 스퀴즈 돌파
    if len(df) < 30:
        return None
    close = df["종가"]
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    upper = ma20 + 2*std20
    lower = ma20 - 2*std20
    band_width = (upper - lower) / ma20 * 100
    # 최근 20일 밴드폭 축소 유지, 밴드폭 10% 이내
    last20_width = band_width.tail(20)
    if (last20_width > 10).any():
        return None
    # 좁은 날 15일 이상: 밴드폭이 평균보다 좁은 날이 15일 이상
    # 여기서는 최근 20일 중 15일 이상이 10% 이내면 통과 (위에서 이미 확인)
    score_squeeze = 30
    # 상단 밴드 돌파: 종가가 상단을 +1% 이상 뚫고 마감
    today = df.iloc[-1]
    upper_today = upper.iloc[-1]
    if upper_today == 0:
        return None
    over = (today["종가"] - upper_today) / upper_today * 100
    # 어제 뚫고 오늘 유지, 오늘 뚫음, 상단까지 눌렸다가 다시 오름 - 여기서는 오늘 +1% 이상으로 통일
    if over < 1:
        # 어제 뚫고 오늘 유지되는 경우도 허용
        yesterday = df.iloc[-2]
        upper_y = upper.iloc[-2]
        over_y = (yesterday["종가"] - upper_y) / upper_y * 100 if upper_y != 0 else 0
        if not (over_y >= 1 and today["종가"] >= upper_today):
            return None
    score_break = 30
    # 거래량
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
    # 캔들 마감 위치: 고가 근처 60% 이상에서 양봉으로 닫힘
    if today["종가"] <= today["시가"]:
        return None
    if today["고가"] == today["저가"]:
        return None
    pos = (today["종가"] - today["저가"]) / (today["고가"] - today["저가"]) * 100
    if pos < 60:
        return None
    score_candle = 15
    total = score_squeeze + score_break + score_vol + score_candle
    return {"pattern": "P4", "score": total, "detail": f"스퀴즈 30 + 돌파 30 + 거래량 {score_vol} + 캔들 15"}

def check_p5(df, is_kospi200):
    # P5 엔벨로프 하단 반등 - KOSPI200만
    if not is_kospi200:
        return None
    if len(df) < 70:
        return None
    close = df["종가"]
    ma20 = close.rolling(20).mean()
    # 엔벨로프 20, 15: 상단 +15%, 하단 -15%
    env_low = ma20 * 0.85
    today = df.iloc[-1]
    ma20_today = ma20.iloc[-1]
    low_today = env_low.iloc[-1]
    if ma20_today == 0:
        return None
    # 하단 2% 이내 근접 또는 터치
    diff = abs(today["저가"] - low_today) / low_today * 100 if low_today != 0 else 999
    if diff > 2 and today["저가"] > low_today:
        return None
    score_near = 30
    score_kospi = 20  # KOSPI200만이라서
    # RSI 40 이하만 통과
    rsi = calc_rsi(close)
    rsi_today = rsi.iloc[-1]
    if pd.isna(rsi_today) or rsi_today > 40:
        return None
    score_rsi = 20
    # 60일선 우상향, 평평한 건 0.5%까지 허용
    ma60 = close.rolling(60).mean()
    ma60_today = ma60.iloc[-1]
    ma60_prev = ma60.iloc[-6]  # 5일 전과 비교
    if pd.isna(ma60_today) or pd.isna(ma60_prev) or ma60_prev == 0:
        return None
    slope = (ma60_today - ma60_prev) / ma60_prev * 100
    if slope < -0.5:
        return None
    score_trend = 20
    # 반전 캔들 + 거래 진정: 양봉 + 고가 근처 50% 이상 + 거래가 5일 평균보다 20%까지만 많음
    if today["종가"] <= today["시가"]:
        return None
    if today["고가"] == today["저가"]:
        return None
    pos = (today["종가"] - today["저가"]) / (today["고가"] - today["저가"]) * 100
    if pos < 50:
        return None
    vol5_avg = df.tail(6).head(5)["거래량"].mean()
    if vol5_avg == 0:
        return None
    if today["거래량"] > vol5_avg * 1.2:
        return None
    score_rev = 10
    total = score_near + score_kospi + score_rsi + score_trend + score_rev
    return {"pattern": "P5", "score": total, "detail": f"하단 30 + KOSPI200 20 + RSI 20 + 추세 20 + 반전 10"}

# ============ 5. 메인 ============

def main():
    print("KOSPI / KOSDAQ 목록 가져오는 중...")
    kospi = get_ticker_list("KOSPI")
    kosdaq = get_ticker_list("KOSDAQ")
    all_stocks = kospi + kosdaq
    print(f"종목 수: {len(all_stocks)}")
    kospi200 = get_kospi200_set()
    print(f"KOSPI200 수: {len(kospi200)}")

    results = []
    dates_set = set()
    for item in all_stocks:
        code = item["code"]
        name = item["name"]
        df = get_ohlcv_naver(code, days=250)
        if len(df) < 60:
            continue
        # 날짜 목록용
        for d in df["날짜"].dt.strftime("%Y-%m-%d"):
            dates_set.add(d)
        is200 = code in kospi200
        for fn in [check_p1, check_p2, check_p3, check_p4]:
            r = fn(df)
            if r:
                r["code"] = code
                r["name"] = name
                r["close"] = float(df.iloc[-1]["종가"])
                r["date"] = df.iloc[-1]["날짜"].strftime("%Y-%m-%d")
                results.append(r)
        # P5는 따로
        r5 = check_p5(df, is200)
        if r5:
            r5["code"] = code
            r5["name"] = name
            r5["close"] = float(df.iloc[-1]["종가"])
            r5["date"] = df.iloc[-1]["날짜"].strftime("%Y-%m-%d")
            results.append(r5)

    # 최신일 = 가져온 날짜 중 가장 최신
    if dates_set:
        latest = sorted(dates_set)[-1]
    else:
        latest = datetime.now().strftime("%Y-%m-%d")
    # 최신일 기준으로만 결과 남기기 (오늘 데이터가 안 왔으면, 가장 최신 날짜로)
    results = [r for r in results if r["date"] == latest]

    print(f"날짜 목록 200개: {sorted(dates_set)[-5:]}")
    print(f"발견 {len(results)}개, 최신일 {latest}")
    # 날짜 목록 전체도 찍기 (디버깅용)
    all_dates = sorted(dates_set)
    print(f"날짜 목록 {len(all_dates)}개: {all_dates[-5:]}")

    os.makedirs("data", exist_ok=True)
    out = {"date": latest, "count": len(results), "results": results}
    with open("data/result.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    with open(f"data/{latest}.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"SAVED result.json {len(results)}개")

if __name__ == "__main__":
    main()
