import json
import os
import time
from datetime import datetime, timedelta
import pandas as pd
from pykrx import stock

# 깃허브 서버는 UTC라서, 한국 시간으로 맞추기 위해 9시간을 더해
KST_NOW = datetime.utcnow() + timedelta(hours=9)
TODAY = KST_NOW.strftime("%Y%m%d")
FROMDATE = (KST_NOW - timedelta(days=70)).strftime("%Y%m%d")

def get_kospi200_set():
    try:
        codes = stock.get_index_ticker_list("1001")
        return set(codes)
    except Exception as e:
        print(f"KOSPI200 목록 가져오기 실패: {e}")
        return set()

def get_target_codes():
    kospi200 = list(get_kospi200_set())
    try:
        kosdaq150 = stock.get_index_ticker_list("2001")
    except Exception:
        kosdaq150 = []
    codes = list(dict.fromkeys(kospi200 + list(kosdaq150)))
    print(f"스캔 대상: {len(codes)}개")
    return codes, set(kospi200)

def calc_rsi(df, period=14):
    delta = df["종가"].diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1] if len(rsi) > 0 else 50

def is_p1(df):
    if len(df) < 35:
        return False
    recent = df.iloc[-31:-1]
    box_high = recent["고가"].max()
    box_low = recent["저가"].min()
    if box_low == 0:
        return False
    if (box_high - box_low) / box_low > 0.12:
        return False
    last = df.iloc[-1]
    prev_vol = df.iloc[-21:-1]["거래량"].mean()
    if prev_vol == 0:
        return False
    if last["거래량"] < prev_vol * 2:
        return False
    if last["종가"] <= box_high:
        return False
    if last["시가"] == 0:
        return False
    if (last["종가"] - last["시가"]) / last["시가"] < 0.03:
        return False
    return True

def is_p2(df):
    if len(df) < 40:
        return False
    prev_high = df.iloc[-40:-10]["고가"].max()
    breakout_day = df.iloc[-10]
    if breakout_day["종가"] <= prev_high:
        return False
    pullback = df.iloc[-9:-1]
    if len(pullback) == 0:
        return False
    if pullback["저가"].min() < prev_high * 0.98:
        return False
    last = df.iloc[-1]
    if last["종가"] <= last["시가"]:
        return False
    if last["종가"] <= df.iloc[-2]["종가"]:
        return False
    return True

def is_p3(df):
    if len(df) < 40:
        return False
    window = df.iloc[-35:]
    low1_idx = window["저가"].idxmin()
    # 두 번째 바닥 찾기, 첫 바닥보다 뒤에 있고 더 높은 저가
    after_first = window.loc[low1_idx:].iloc[5:]
    if len(after_first) < 5:
        return False
    low2 = after_first["저가"].min()
    low1 = window.loc[low1_idx, "저가"]
    if low2 <= low1:
        return False
    mid_high = window.loc[low1_idx:]["고가"].max()
    last = df.iloc[-1]
    if last["종가"] <= mid_high:
        return False
    return True

def is_p4(df):
    if len(df) < 30:
        return False
    close = df["종가"]
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    upper = ma20 + (std20 * 2)
    lower = ma20 - (std20 * 2)
    bandwidth = (upper - lower) / ma20
    recent_bw = bandwidth.iloc[-20:-1]
    if len(recent_bw) == 0:
        return False
    if bandwidth.iloc[-1] > recent_bw.min():
        return False
    last = df.iloc[-1]
    if last["종가"] <= upper.iloc[-1]:
        return False
    if last["종가"] < last["고가"] * 0.98:
        return False
    return True

def is_p5(df):
    if len(df) < 30:
        return False
    ma20 = df["종가"].rolling(20).mean()
    envelope_low = ma20 * 0.90
    last = df.iloc[-1]
    low_touch = df.iloc[-3:]["저가"].min() <= envelope_low.iloc[-3]
    if not low_touch:
        return False
    if last["종가"] <= last["시가"]:
        return False
    rsi = calc_rsi(df)
    if rsi > 35:
        return False
    return True

def main():
    codes, kospi200_set = get_target_codes()
    results = []
    for i, code in enumerate(codes):
        try:
            df = stock.get_market_ohlcv_by_date(fromdate=FROMDATE, todate=TODAY, ticker=code)
        except Exception as e:
            print(f"{code} 가져오기 실패: {e}")
            continue
        if df is None or len(df) < 35:
            continue
        try:
            name = stock.get_market_ticker_name(code)
        except Exception:
            name = code
        try:
            market = stock.get_market_ticker_list(market="KOSPI")
            market_name = "KOSPI" if code in market else "KOSDAQ"
        except Exception:
            market_name = "KOSPI"
        is_kospi200 = code in kospi200_set
        last = df.iloc[-1]
        prev_vol = df.iloc[-21:-1]["거래량"].mean()
        vol_ratio = float(last["거래량"] / prev_vol) if prev_vol and prev_vol != 0 else 0
        prev_close = df.iloc[-2]["종가"] if len(df) >= 2 else last["종가"]
        change_rate = float((last["종가"] - prev_close) / prev_close * 100) if prev_close != 0 else 0

        pattern = None
        pattern_name = ""
        reason = ""
        if is_p1(df):
            pattern, pattern_name = "P1", "횡보 후 장대양봉"
            reason = "30일 횡보 후 거래량 동반 장대양봉으로 박스 상단 돌파"
        elif is_p2(df):
            pattern, pattern_name = "P2", "전고점 돌파 후 N자형 상승"
            reason = "전고점 돌파 후 눌림이 돌파가를 지키고 오늘 양봉으로 재상승"
        elif is_p3(df):
            pattern, pattern_name = "P3", "쌍바닥 형성 후 상승"
            reason = "두 번째 바닥이 첫 번째보다 높고, 쌍바닥 사이 고점 돌파"
        elif is_p4(df):
            pattern, pattern_name = "P4", "볼린저 스퀴즈"
            reason = "밴드폭 축소 후 상단 밴드 돌파, 고가 근처 양봉 마감"
        elif is_p5(df):
            if not is_kospi200:
                continue
            pattern, pattern_name = "P5", "엔벨로프 하단 반등"
            reason = "엔벨로프 하단 터치 후 반전 양봉, RSI 과매도 구간"

        if pattern is None:
            continue

        score = 70
        if vol_ratio >= 2:
            score += 5
        if change_rate >= 3:
            score += 5
        if last["종가"] >= last["고가"] * 0.98:
            score += 5
        score = min(score, 85)

        results.append({
            "code": code,
            "name": name,
            "market": market_name,
            "is_kospi200": is_kospi200,
            "pattern": pattern,
            "pattern_name": pattern_name,
            "score": score,
            "reason": reason,
            "close": int(last["종가"]),
            "change_rate": round(change_rate, 2),
            "volume_ratio": round(vol_ratio, 2)
        })
        if i % 50 == 0:
            print(f"{i}개 처리, 발견 {len(results)}개")
        time.sleep(0.02)

    results = sorted(results, key=lambda x: x["score"], reverse=True)
    os.makedirs("data", exist_ok=True)
    output = {"date": f"{TODAY[:4]}-{TODAY[4:6]}-{TODAY[6:8]}", "count": len(results), "stocks": results}
    with open("data/result.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # 발굴 기록 쌓기, 백테스트에서 발굴 횟수 세는 데 씀
    history_path = "data/discovery_history.json"
    history = []
    if os.path.exists(history_path):
        try:
            with open(history_path, encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []
    counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for r in results:
        counts[r["pattern"]] += 1
    history.append({"date": output["date"], "total": len(results), "counts": counts})
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    print(f"완료: {output['date']} {len(results)}개")

if __name__ == "__main__":
    main()
