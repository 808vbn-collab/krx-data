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
HIST_PATH = os.path.join(DATA_DIR, "price_history.csv")
KST = ZoneInfo("Asia/Seoul")

PATTERN_NAMES = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

def clamp01(x):
    try:
        if pd.isna(x):
            return 0.0
    except:
        pass
    return max(0.0, min(1.0, float(x)))

def prev_trading_day(d):
    d = d - datetime.timedelta(days=1)
    while d.weekday() >= 5:
        d = d - datetime.timedelta(days=1)
    return d

def get_target_date():
    now = datetime.datetime.now(KST)
    today = now.date()
    if today.weekday() < 5:
        return today
    return prev_trading_day(today)

def fetch_market():
    def one(ticker):
        try:
            df = yf.download(ticker, period="5d", interval="1d", progress=False, auto_adjust=False, threads=False)
            if df is None or len(df) < 2:
                return None
            if isinstance(df.columns, pd.MultiIndex):
                try:
                    close = df[("Close", ticker)]
                except:
                    close = df["Close"].iloc[:, 0]
            else:
                close = df["Close"]
            close = close.dropna()
            if len(close) < 2:
                return None
            last = float(close.iloc[-1])
            prev = float(close.iloc[-2])
            chg = (last - prev) / prev * 100 if prev else 0
            return {"price": round(last, 2), "change": round(float(chg), 2)}
        except:
            return None
    return {
        "kospi": one("^KS11"),
        "kosdaq": one("^KQ11"),
        "usdkrw": one("KRW=X"),
        "dow": one("^DJI"),
        "nasdaq": one("^IXIC"),
    }

def check_p1(df):
    if len(df) < 31:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-31:-1]
    box_high = prev["High"].max()
    box_low = prev["Low"].min()
    if box_low <= 0:
        return None
    box_range = box_high / box_low - 1
    if box_range > 0.18:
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
    breakout_rate = (last["Close"] - box_high) / box_high
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    box_score = 20 * clamp01(1 - box_range / 0.18)
    vol_score = 20 * clamp01((vol_ratio - 1.8) / 3.2)
    body_score = 10 * clamp01((body_rate - 0.03) / 0.07)
    breakout_score = 10 * clamp01(breakout_rate / 0.05)
    score = int(round(40 + box_score + vol_score + body_score + breakout_score))
    score = max(40, min(100, score))
    reason = f"30일 박스 {int(box_low):,}~{int(box_high):,} 돌파, 거래량 {vol_ratio:.1f}배, 장대양봉 {body_rate*100:.1f}%"
    return {"score": score, "volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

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
    change_dec = change / 100
    vol_score = 20 * clamp01((vol_ratio - 0.8) / 2.2)
    change_score = 20 * clamp01(change_dec / 0.05)
    support_score = 20 * clamp01((recent_low / breakout_price - 0.97) / 0.03)
    score = int(round(40 + vol_score + change_score + support_score))
    score = max(40, min(100, score))
    reason = f"전고점 {int(high_60):,} 돌파 후 눌림 지지, 오늘 재상승 {change:.1f}%"
    return {"score": score, "volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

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
    if low2 < low1 * 0.99:
        return None
    if low2 > low1 * 1.02:
        return None
    low2_pos = second_window["Low"].idxmin()
    if low2_pos < len(df) - 12:
        return None
    low1_pos = first_window["Low"].idxmin()
    if low2_pos <= low1_pos:
        return None
    middle = df.iloc[low1_pos:low2_pos+1]
    neck = middle["High"].max()
    # 가운데 봉우리가 저점보다 15% 이상 높아야 함
    if neck < low1 * 1.15:
        return None
    if last["Close"] <= neck * 1.03:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    if vol_ratio < 1.5:
        return None
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    if change < 1.0:
        return None
    diff = abs(low2 / low1 - 1)
    symmetry_score = 20 * clamp01(1 - diff / 0.02)
    neck_break = (last["Close"] - neck) / neck
    neck_score = 20 * clamp01(neck_break / 0.05)
    vol_score = 20 * clamp01((vol_ratio - 1.5) / 2.5)
    score = int(round(40 + symmetry_score + neck_score + vol_score))
    score = max(40, min(100, score))
    reason = f"쌍바닥 {int(low1):,} -> {int(low2):,} 형성 후 목선 {int(neck):,} 3% 돌파, 거래량 {vol_ratio:.1f}배"
    return {"score": score, "volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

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
    bw_mean = bw.iloc[-11:-1].mean()
    bw_now = bw.iloc[-1]
    if bw_mean > 0.08:
        return None
    if bw_now > 0.07:
        return None
    if (bw.iloc[-11:-1] < 0.10).sum() < 5:
        return None
    if last["Close"] <= upper.iloc[-1] * 1.01:
        return None
    if last["Close"] <= last["Open"]:
        return None
    if last["Close"] <= ma20.iloc[-1]:
        return None
    avg_vol = df.iloc[-21:-1]["Volume"].mean()
    vol_ratio = last["Volume"] / avg_vol if avg_vol else 0
    if vol_ratio < 1.5:
        return None
    change = (last["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100 if df.iloc[-2]["Close"] else 0
    if change < 1.0:
        return None
    squeeze_score = 25 * clamp01((0.08 - bw_mean) / 0.08)
    breakout = (last["Close"] - upper.iloc[-1]) / upper.iloc[-1]
    breakout_score = 20 * clamp01(breakout / 0.03)
    vol_score = 15 * clamp01((vol_ratio - 1.5) / 2.5)
    score = int(round(40 + squeeze_score + breakout_score + vol_score))
    score = max(40, min(100, score))
    reason = f"볼린저 밴드 축소 후 상단 {int(upper.iloc[-1]):,} 1% 돌파, 거래량 {vol_ratio:.1f}배"
    return {"score": score, "volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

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
    change_dec = change / 100
    reversal_score = 25 * clamp01(change_dec / 0.04)
    touch_ratio = prev1["Low"] / lower_env if lower_env else 1.02
    if touch_ratio <= 1.0:
        touch_score = 20
    elif touch_ratio >= 1.02:
        touch_score = 0
    else:
        touch_score = 20 * (1.02 - touch_ratio) / 0.02
    vol_score = 15 * clamp01((vol_ratio - 0.8) / 2.2)
    score = int(round(40 + reversal_score + touch_score + vol_score))
    score = max(40, min(100, score))
    reason = f"KOSPI200, 엔벨로프 하단 {int(lower_env):,} 터치 후 반전 양봉"
    return {"score": score, "volume_ratio": round(float(vol_ratio), 2), "change_rate": round(float(change), 2), "reason": reason}

def main():
    target = get_target_date()
    target_str = target.strftime("%Y-%m-%d")
    print(f"기준일: {target_str}")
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
    old_hist = None
    last_hist_date = None
    if os.path.exists(HIST_PATH):
        try:
            old_hist = pd.read_csv(HIST_PATH, parse_dates=["date"])
            if not old_hist.empty:
                last_hist_date = old_hist["date"].max().date()
                print(f"기존 기록 마지막 날짜: {last_hist_date}")
        except Exception as e:
            print(f"기존 기록 불러오기 실패: {e}")
            old_hist = None
    if old_hist is not None and last_hist_date is not None and last_hist_date < target and (target - last_hist_date).days <= 5:
        fetch_start = (last_hist_date + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        print(f"오늘 것만 추가: {fetch_start} ~ {target_str}")
    elif old_hist is not None and last_hist_date is not None and last_hist_date >= target:
        fetch_start = None
        print("오늘 기록 이미 있음, 새로 안 받아")
    else:
        fetch_start = (target - datetime.timedelta(days=130)).strftime("%Y-%m-%d")
        print(f"처음이라 130일치 한 번만 받기: {fetch_start} ~ {target_str}")
    fetch_end = (target + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    new_rows = []
    if fetch_start is not None and not listing.empty:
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
        CHUNK = 150
        for ci in range(0, len(items), CHUNK):
            chunk = items[ci:ci+CHUNK]
            tickers = [x["ticker"] for x in chunk]
            print(f"묶음 {ci//CHUNK+1} 받기 중: {len(tickers)}개")
            try:
                data = yf.download(tickers, start=fetch_start, end=fetch_end, group_by="ticker", auto_adjust=False, threads=True, progress=False)
            except Exception as e:
                print(f"묶음 받기 실패: {e}")
                continue
            for it in chunk:
                try:
                    code = it["code"]
                    ticker = it["ticker"]
                    if len(tickers) == 1:
                        df = data.copy()
                    else:
                        if ticker not in data.columns.get_level_values(0):
                            continue
                        df = data[ticker].copy()
                    if df is None or len(df) == 0:
                        continue
                    df = df.dropna(subset=["Close"])
                    for d, r in df.iterrows():
                        new_rows.append({"date": pd.to_datetime(d).strftime("%Y-%m-%d"), "code": code, "Open": float(r.get("Open", 0)), "High": float(r.get("High", 0)), "Low": float(r.get("Low", 0)), "Close": float(r.get("Close", 0)), "Volume": float(r.get("Volume", 0))})
                except:
                    continue
    if new_rows:
        new_df = pd.DataFrame(new_rows)
        if old_hist is not None and not old_hist.empty:
            old_hist["date"] = pd.to_datetime(old_hist["date"]).dt.strftime("%Y-%m-%d")
            combined = pd.concat([old_hist, new_df], ignore_index=True)
        else:
            combined = new_df
    else:
        combined = old_hist if old_hist is not None else pd.DataFrame(columns=["date", "code", "Open", "High", "Low", "Close", "Volume"])
    if not combined.empty:
        combined = combined.drop_duplicates(subset=["date", "code"], keep="last")
        combined["date"] = pd.to_datetime(combined["date"])
        combined = combined.sort_values(["code", "date"])
        combined = combined.groupby("code").tail(130).reset_index(drop=True)
        combined["date"] = pd.to_datetime(combined["date"]).dt.strftime("%Y-%m-%d")
        combined.to_csv(HIST_PATH, index=False, encoding="utf-8")
        print(f"가격 기록 저장: {len(combined)}행")
    else:
        print("가격 기록 없음")
        return
    grouped = {c: g.sort_values("date") for c, g in combined.groupby("code")}
    stocks = []
    scanned = 0
    if not listing.empty:
        name_map = {str(r["Code"]).zfill(6): str(r["Name"]) for _, r in listing.iterrows()}
        for code, df_code in grouped.items():
            try:
                if len(df_code) < 31:
                    continue
                last_d = pd.to_datetime(df_code.iloc[-1]["date"]).date()
                if (target - last_d).days > 3:
                    continue
                df = df_code[["Open", "High", "Low", "Close", "Volume"]].copy().reset_index(drop=True)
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
                candidates.sort(key=lambda x: x[1]["score"], reverse=True)
                pat, info = candidates[0]
                last_close = int(df.iloc[-1]["Close"])
                stocks.append({"name": name_map.get(code, code), "code": code, "pattern": pat, "pattern_name": PATTERN_NAMES[pat], "score": info["score"], "close": last_close, "change_rate": info["change_rate"], "volume_ratio": info["volume_ratio"], "reason": info["reason"], "is_kospi200": bool(is_k200)})
            except:
                continue
    stocks = sorted(stocks, key=lambda x: x.get("score", 0), reverse=True)
    counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1", "P2", "P3", "P4", "P5"]}
    market = fetch_market()
    result = {"date": target_str, "stocks": stocks, "total": len(stocks), "counts": counts, "market": market}
    print(f"스캔 {scanned}개, 발굴 {len(stocks)}개, {counts}, 시장 {market}")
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
