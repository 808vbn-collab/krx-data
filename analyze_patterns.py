import os
import json
import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np
import FinanceDataReader as fdr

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
    # 평일 16시 이후면 오늘을 기준일로, 그 전이면 전 거래일을 기준일로
    if today.weekday() < 5 and now.hour >= 16:
        return today
    if today.weekday() < 5 and now.hour < 16:
        # 장중에는 아직 오늘 종가가 없으니 전 거래일
        return prev_trading_day(today)
    # 주말이면 금요일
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
    # 30일 박스: 고저 차 18% 이내로 횡보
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
    # 60일 고점
    high_60 = df.iloc[-65:-6]["High"].max()
    # 6~15일 전 어딘가에서 전고점 돌파했는지
    broke = False
    breakout_price = 0
    for i in range(len(df)-16, len(df)-5):
        if df.iloc[i]["Close"] > high_60:
            broke = True
            breakout_price = float(df.iloc[i]["Close"])
            break
    if not broke:
        return None
    # 눌림: 최근 5일 저점이 돌파가 근처에서 지지
    recent_low = df.iloc[-6:-1]["Low"].min()
    if recent_low < breakout_price * 0.97:
        return None
    # 오늘 다시 상승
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
    # 첫 바닥: 40~20일 전, 두번째 바닥: 20~1일 전
    first_window = df.iloc[-41:-21]
    second_window = df.iloc[-21:-1]
    low1 = first_window["Low"].min()
    low2 = second_window["Low"].min()
    if low1 <= 0 or low2 <= 0:
        return None
    # 두번째 바닥이 더 높고, 비슷해야 쌍바닥
    if low2 < low1 * 0.98:
        return None
    if low2 > low1 * 1.04:
        return None
    # 목선: 두 바닥 사이 고점
    mid = df.iloc[-41:-1]
    # 첫 바닥 이후 고점
    neck = mid["High"].max()
    # 오늘 목선 돌파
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
    # 스퀴즈: 최근 10일 밴드폭 평균이 좁아야 함
    bw = (upper - lower) / ma20
    if bw.iloc[-11:-1].mean() > 0.12:
        return None
    # 오늘 상단 돌파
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
    # 어제 저점이 하단 근처 터치
    if prev1["Low"] > lower_env * 1.02:
        return None
    # 오늘 반전 양봉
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
    start = (target - datetime.timedelta(days=120)).strftime("%Y-%m-%d")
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
        for _, row in listing.iterrows():
            try:
                code = str(row["Code"]).zfill(6)
                name = str(row["Name"])
                # 우선주, 스팩 등 제외는 최소로만
                if "스팩" in name:
                    continue
                df = fdr.DataReader(code, start, end)
                if df is None or len(df) < 31:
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
                # 여러 패턴 맞으면 점수 높은 걸로 하나만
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

    # 히스토리: 같은 날짜 있으면 덮어쓰기, 없으면 추가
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
