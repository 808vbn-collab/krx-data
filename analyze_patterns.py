import os
import json
import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np
import FinanceDataReader as fdr
import yfinance as yf

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

KST = ZoneInfo("Asia/Seoul")

SCORES = {"P1": 72, "P2": 78, "P3": 74, "P4": 76, "P5": 70}
PATTERN_NAMES = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

def prev_trading_day(d):
    d = d - datetime.timedelta(days=1)
    while d.weekday() >= 5:
        d = d - datetime.timedelta(days=1)
    return d

def get_target_date():
    now = datetime.datetime.now(KST)
    today = now.date()
    if today.weekday() < 5 and now.hour >= 16:
        return today
    if today.weekday() < 5 and now.hour < 16:
        return prev_trading_day(today)
    return prev_trading_day(today)

def check_p1(df):
    if len(df) < 31:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-31:-1]
    box_high = prev["High"].max()
    box_low = prev["Low"].min()
    if box_low <= 0:
        return None
    if box_high / box_low - 1 > 0.18:
        return None
    avg_vol = prev["Volume"].mean()
    if avg_vol == 0:
        return None
    vol_ratio = last["Volume"] / avg_vol
    if vol_ratio < 1.8:
        return None
    body_rate = (last["Close"] - last["Open"]) / last["Open"] if last["Open"] else 0
    if body_rate < 0.03:
        return None
    if last["Close"] <= box_high:
        return None
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    reason = f"30일 박스 {int(box_low):,}~{int(box_high):,} 돌파, 거래량 {vol_ratio:.1f}배, 장대양봉 {body_rate*100:.1f}%"
    return {"volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def check_p2(df):
    if len(df) < 65:
        return None
    last = df.iloc[-1]
    prev1 = df.iloc[-2]
    high_60 = df.iloc[-65:-6]["High"].max()
    broke = False
    breakout_price = 0
    for i in range(len(df)-16, len(df)-5):
        if df.iloc[i]["Close"] > high_60:
            broke = True
            breakout_price = float(df.iloc[i]["Close"])
            break
    if not broke:
        return None
    recent_low = df.iloc[-6:-1]["Low"].min()
    if recent_low < breakout_price * 0.97:
        return None
    if last["Close"] <= prev1["Close"]:
        return None
    if last["Close"] <= breakout_price:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    change = (last["Close"] - prev1["Close"]) / prev1["Close"] * 100 if prev1["Close"] else 0
    reason = f"전고점 {int(high_60):,} 돌파 후 눌림 지지, 오늘 재상승 {change:.1f}%"
    return {"volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def check_p3(df):
    if len(df) < 41:
        return None
    last = df.iloc[-1]
    first_window = df.iloc[-41:-21]
    second_window = df.iloc[-21:-1]
    low1 = first_window["Low"].min()
    low2 = second_window["Low"].min()
    if low1 <= 0 or low2 <= 0:
        return None
    if low2 < low1 * 0.98:
        return None
    if low2 > low1 * 1.04:
        return None
    mid = df.iloc[-41:-1]
    neck = mid["High"].max()
    if last["Close"] <= neck * 0.99:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    reason = f"쌍바닥 {int(low1):,} -> {int(low2):,} 형성 후 목선 {int(neck):,} 돌파"
    return {"volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def check_p4(df):
    if len(df) < 31:
        return None
    last = df.iloc[-1]
    close = df["Close"]
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    if pd.isna(upper.iloc[-1]) or pd.isna(ma20.iloc[-1]):
        return None
    bw = (upper - lower) / ma20
    if bw.iloc[-11:-1].mean() > 0.12:
        return None
    if last["Close"] <= upper.iloc[-1]:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    reason = f"볼린저 밴드 축소 후 상단 {int(upper.iloc[-1]):,} 돌파"
    return {"volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def check_p5(df, is_kospi200):
    if not is_kospi200:
        return None
    if len(df) < 31:
        return None
    last = df.iloc[-1]
    prev1 = df.iloc[-2]
    close = df["Close"]
    ma20 = close.rolling(20).mean()
    if pd.isna(ma20.iloc[-1]):
        return None
    lower_env = ma20.iloc[-1] * 0.90
    if prev1["Low"] > lower_env * 1.02:
        return None
    if last["Close"] <= prev1["Close"]:
        return None
    if last["Close"] <= last["Open"]:
        return None
    if last["Close"] <= lower_env:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    change = (last["Close"] - prev1["Close"]) / prev1["Close"] * 100 if prev1["Close"] else 0
    reason = f"KOSPI200, 엔벨로프 하단 {int(lower_env):,} 터치 후 반전 양봉"
    return {"volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def main():
    target = get_target_date()
    target_str = target.strftime("%Y-%m-%d")
    print(f"기준일(달력 기준): {target_str}")
    start = (target - datetime.timedelta(days=130)).strftime("%Y-%m-%d")
    end = (target + datetime.timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        listing = fdr.StockListing("KRX")
    except Exception as e:
        print(f"상장목록 실패: {e}")
        listing = pd.DataFrame()

    kospi200_codes = set()
    if not listing.empty and "Marcap" in listing.columns:
        try:
            top200 = listing.sort_values("Marcap", ascending=False).head(200)
            kospi200_codes = set(top200["Code"].astype(str).str.zfill(6).tolist())
        except Exception as e:
            print(f"KOSPI200 계산 실패: {e}")

    stocks = []
    scanned = 0
    if not listing.empty:
        # 종목 -> 야후 티커로 변환, 묶어서 받기 위해 준비
        items = []
        for _, row in listing.iterrows():
            try:
                code = str(row["Code"]).zfill(6)
                name = str(row["Name"])
                market = str(row.get("Market", ""))
                if "스팩" in name:
                    continue
                if "KOSDAQ" in market or "코스닥" in market:
                    suffix = ".KQ"
                else:
                    suffix = ".KS"
                items.append({"code": code, "name": name, "ticker": f"{code}{suffix}"})
            except:
                continue

        # 150개씩 묶어서 한 번에 받기
        CHUNK = 150
        for ci in range(0, len(items), CHUNK):
            chunk = items[ci:ci+CHUNK]
            tickers = [x["ticker"] for x in chunk]
            print(f"묶음 {ci//CHUNK+1} / {(len(items)+CHUNK-1)//CHUNK} 받기 중: {len(tickers)}개")
            try:
                data = yf.download(tickers, start=start, end=end, group_by="ticker", auto_adjust=False, threads=True, progress=False)
            except Exception as e:
                print(f"묶음 받기 실패: {e}")
                continue
            for it in chunk:
                try:
                    code = it["code"]
                    name = it["name"]
                    ticker = it["ticker"]
                    if len(tickers) == 1:
                        df = data.copy()
                    else:
                        if ticker not in data.columns.get_level_values(0):
                            continue
                        df = data[ticker].copy()
                    if df is None or len(df) < 31:
                        continue
                    df = df.dropna(subset=["Close", "Open", "High", "Low"])
                    if len(df) < 31:
                        continue
                    scanned += 1
                    is_k200 = code in kospi200_codes
                    candidates = []
                    r1 = check_p1(df)
                    if r1:
                        candidates.append(("P1", r1))
                    r2 = check_p2(df)
                    if r2:
                        candidates.append(("P2", r2))
                    r3 = check_p3(df)
                    if r3:
                        candidates.append(("P3", r3))
                    r4 = check_p4(df)
                    if r4:
                        candidates.append(("P4", r4))
                    r5 = check_p5(df, is_k200)
                    if r5:
                        candidates.append(("P5", r5))
                    if not candidates:
                        continue
                    candidates.sort(key=lambda x: SCORES[x[0]], reverse=True)
                    pat, info = candidates[0]
                    last_close = int(df.iloc[-1]["Close"])
                    stocks.append({
                        "name": name,
                        "code": code,
                        "pattern": pat,
                        "pattern_name": PATTERN_NAMES[pat],
                        "score": SCORES[pat],
                        "close": last_close,
                        "change_rate": info["change_rate"],
                        "volume_ratio": info["volume_ratio"],
                        "reason": info["reason"],
                        "is_kospi200": bool(is_k200),
                    })
                except Exception:
                    continue

    counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1", "P2", "P3", "P4", "P5"]}
    result = {"date": target_str, "stocks": stocks, "total": len(stocks), "counts": counts}
    print(f"스캔 {scanned}개, 발굴 {len(stocks)}개, {counts}")

    with open(os.path.join(DATA_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    hist_path = os.path.join(DATA_DIR, "discovery_history.json")
    hist = []
    if os.path.exists(hist_path):
        try:
            with open(hist_path, encoding="utf-8") as f:
                hist = json.load(f)
        except:
            hist = []
    hist = [h for h in hist if h.get("date") != target_str]
    hist.append({"date": target_str, "counts": counts, "total": len(stocks)})
    hist = sorted(hist, key=lambda x: x.get("date", ""))
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)

    det_path = os.path.join(DATA_DIR, "discovery_details.json")
    det = []
    if os.path.exists(det_path):
        try:
            with open(det_path, encoding="utf-8") as f:
                det = json.load(f)
        except:
            det = []
    det = [d for d in det if d.get("date") != target_str]
    det.append({"date": target_str, "stocks": stocks})
    det = sorted(det, key=lambda x: x.get("date", ""))
    with open(det_path, "w", encoding="utf-8") as f:
        json.dump(det, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
