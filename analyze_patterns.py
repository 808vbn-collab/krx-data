import json, os, argparse, datetime, requests
import pandas as pd
import numpy as np
import yfinance as yf

DATA_DIR = "data"
RESULT_FILE = os.path.join(DATA_DIR, "result.json")
HISTORY_FILE = os.path.join(DATA_DIR, "discovery_history.json")
DETAILS_FILE = os.path.join(DATA_DIR, "discovery_details.json")
YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0"}

def load_json(path):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except:
            return []
    return []

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def yahoo_symbol(code, market=""):
    code = str(code).strip().zfill(6)
    if market == "KOSDAQ":
        return f"{code}.KQ"
    if market == "KOSPI":
        return f"{code}.KS"
    return f"{code}.KS"

def get_korean_name_yahoo(code, symbol):
    try:
        url = f"https://query1.finance.yahoo.com/v6/finance/quote?symbols={symbol}&lang=ko-KR"
        r = requests.get(url, headers=YAHOO_HEADERS, timeout=5)
        j = r.json()
        res = j.get("quoteResponse", {}).get("result", [])
        if res:
            nm = res[0].get("shortName") or res[0].get("longName") or res[0].get("displayName") or ""
            if nm:
                return nm
    except:
        pass
    return code

def load_tickers():
    tickers = []
    p1 = os.path.join(DATA_DIR, "krx_list.csv")
    p2 = os.path.join(DATA_DIR, "tickers.json")
    if os.path.exists(p1):
        try:
            df = pd.read_csv(p1, dtype=str)
            for _, row in df.iterrows():
                code = str(row.get("code", "")).strip().zfill(6)
                market = str(row.get("market", "")).strip()
                if code and code != "nan":
                    tickers.append((code, market))
            if tickers:
                return tickers
        except:
            pass
    if os.path.exists(p2):
        try:
            data = load_json(p2)
            for e in data:
                if isinstance(e, dict):
                    tickers.append((str(e.get("code","")).zfill(6), e.get("market","")))
                elif isinstance(e, str):
                    tickers.append((e.zfill(6), ""))
            if tickers:
                return tickers
        except:
            pass
    print("data/krx_list.csv가 없어. 종목 리스트 파일을 먼저 넣어줘.")
    return []

def load_kospi200_set():
    p = os.path.join(DATA_DIR, "kospi200.json")
    if os.path.exists(p):
        try:
            data = load_json(p)
            if isinstance(data, list):
                return set(str(x).zfill(6) for x in data)
        except:
            pass
    return set()

def check_p1(df):
    if len(df) < 35:
        return None
    recent = df.iloc[-30:]
    high_low_range = (recent["High"].max() - recent["Low"].min()) / recent["Low"].min() * 100
    if high_low_range > 15:
        return None
    today = df.iloc[-1]
    vol_ratio = today["Volume"] / max(1, df.iloc[-21:-1]["Volume"].mean())
    candle = (today["Close"] - today["Open"]) / today["Open"] * 100 if today["Open"] else 0
    if vol_ratio >= 2.0 and candle >= 5.0 and today["Close"] > recent["High"].max() * 0.99:
        return (72, f"30일 박스 {high_low_range:.1f}% 횡보 후 거래량 {vol_ratio:.1f}배 장대양봉 {candle:.1f}% 돌파")
    return None

def check_p2(df):
    if len(df) < 60:
        return None
    closes = df["Close"].values
    prev_high = np.max(closes[-60:-10])
    today = df.iloc[-1]
    if today["Close"] > prev_high:
        return None
    recent_low = np.min(closes[-10:])
    if recent_low >= prev_high * 0.97 and today["Close"] > recent_low * 1.02:
        return (78, "전고점 돌파 후 눌림 지지 재상승")
    return None

def check_p3(df, df_next=None):
    if len(df) < 60:
        return None
    closes = df["Close"].values
    lows = df["Low"].values
    highs = df["High"].values
    volumes = df["Volume"].values
    ma10 = pd.Series(closes).rolling(10).mean().values
    ma20 = pd.Series(closes).rolling(20).mean().values
    ma60 = pd.Series(closes).rolling(60).mean().values
    first_idx = int(np.argmin(lows[-60:-20])) + (len(df) - 60)
    second_idx = int(np.argmin(lows[-20:])) + (len(df) - 20)
    if second_idx - first_idx < 20:
        return None
    first_bottom = lows[first_idx]
    second_bottom = lows[second_idx]
    if second_bottom < first_bottom * 1.01:
        return None
    mid_start = first_idx + 1
    mid_end = second_idx
    if mid_end <= mid_start:
        return None
    mid_high = np.max(highs[mid_start:mid_end])
    today = df.iloc[-1]
    score = 0
    reasons = []
    if ma60[first_idx] > ma20[first_idx] > ma10[first_idx]:
        score += 20
        reasons.append("하락추세 60>20>10")
    score += 10
    reasons.append(f"이중바닥 간격 {second_idx-first_idx}일")
    score += 10
    reasons.append(f"2번째 바닥 {((second_bottom-first_bottom)/first_bottom*100):.1f}% 높음")
    if today["Close"] > mid_high:
        score += 20
        reasons.append("중간고점 돌파")
    else:
        return None
    candle = (today["Close"] - today["Open"]) / today["Open"] * 100 if today["Open"] else 0
    if candle >= 3.0:
        score += 10
        reasons.append(f"돌파 양봉 {candle:.1f}%")
    else:
        return None
    avg_vol = np.mean(volumes[-21:-1]) if len(volumes) >= 22 else 0
    vol_ratio = today["Volume"] / max(1, avg_vol)
    if vol_ratio >= 1.5:
        score += 15
        reasons.append(f"거래량 {vol_ratio:.1f}배")
    else:
        return None
    if score >= 85:
        score = 85
    if df_next is not None and len(df_next) > 0:
        next_close = df_next.iloc[0]["Close"]
        if next_close >= mid_high:
            score = 100
            reasons.append("다음날 중고점 위 유지")
    return (score, " · ".join(reasons))

def check_p4(df):
    if len(df) < 30:
        return None
    closes = pd.Series(df["Close"].values)
    ma20 = closes.rolling(20).mean().iloc[-1]
    std = closes.rolling(20).std().iloc[-1]
    upper = ma20 + 2 * std
    lower = ma20 - 2 * std
    band_width = (upper - lower) / ma20 * 100 if ma20 else 100
    today = df.iloc[-1]
    if band_width < 8 and today["Close"] > upper:
        return (76, f"볼린저 밴드 {band_width:.1f}% 축소 후 상단 돌파")
    return None

def check_p5(df, is_kospi200):
    if not is_kospi200:
        return None
    if len(df) < 30:
        return None
    closes = pd.Series(df["Close"].values)
    ma20 = closes.rolling(20).mean().iloc[-1]
    lower = ma20 * 0.94
    today = df.iloc[-1]
    prev = df.iloc[-2]
    if prev["Low"] <= lower and today["Close"] > today["Open"] and today["Close"] > prev["Close"]:
        return (70, "엔벨로프 하단 터치 후 반전 양봉")
    return None

def update_history_and_details(discoveries, date_str):
    hist = load_json(HISTORY_FILE)
    if not isinstance(hist, list):
        hist = []
    details = load_json(DETAILS_FILE)
    if not isinstance(details, list):
        details = []
    hist = [h for h in hist if isinstance(h, dict) and h.get("date") != date_str]
    details = [d for d in details if isinstance(d, dict) and d.get("date") != date_str]
    counts = {"P1":0, "P2":0, "P3":0, "P4":0, "P5":0}
    for s in discoveries:
        if s["pattern"] in counts:
            counts[s["pattern"]] += 1
    total = sum(counts.values())
    if total == 0:
        print(f"{date_str} 발굴 0개 - 기존 기록을 덮지 않음.")
        return
    hist.append({"date": date_str, "total": total, "counts": counts})
    hist = sorted(hist, key=lambda x: x["date"])
    details.append({"date": date_str, "total": total, "counts": counts, "stocks": discoveries})
    details = sorted(details, key=lambda x: x["date"])
    save_json(HISTORY_FILE, hist)
    save_json(DETAILS_FILE, details)
    print(f"{date_str} 저장 완료: 총 {total}개 {counts}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="", help="예: 2026-12-03, 비우면 오늘")
    args = parser.parse_args()
    if args.date:
        target_date = args.date
    else:
        target_date = datetime.date.today().isoformat()
    tickers = load_tickers()
    if not tickers:
        return
    kospi200 = load_kospi200_set()
    start = (datetime.date.fromisoformat(target_date) - datetime.timedelta(days=90)).strftime("%Y-%m-%d")
    end = (datetime.date.fromisoformat(target_date) + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    discoveries = []
    for code, market in tickers:
        try:
            symbol = yahoo_symbol(code, market)
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start, end=end, auto_adjust=False)
            if df is None or len(df) < 60:
                continue
            df = df.rename(columns={"Open":"Open", "High":"High", "Low":"Low", "Close":"Close", "Volume":"Volume"})
            if "Close" not in df.columns:
                continue
            df = df[df.index.strftime("%Y-%m-%d") <= target_date]
            if len(df) < 60:
                continue
            is_k200 = code in kospi200
            found = None
            r = check_p3(df)
            if r:
                found = ("P3", r)
            else:
                for fn, pat in [(check_p1, "P1"), (check_p2, "P2"), (check_p4, "P4")]:
                    rr = fn(df)
                    if rr:
                        found = (pat, rr)
                        break
                if not found:
                    rr = check_p5(df, is_k200)
                    if rr:
                        found = ("P5", rr)
            if found:
                pat, (score, reason) = found
                today = df.iloc[-1]
                avg_vol = df.iloc[-21:-1]["Volume"].mean() if len(df) >= 22 else 1
                vol_ratio = float(today["Volume"] / max(1, avg_vol))
                chg = float((today["Close"] - df.iloc[-2]["Close"]) / df.iloc[-2]["Close"] * 100) if len(df) >= 2 else 0
                discoveries.append({
                    "code": code,
                    "name": get_korean_name_yahoo(code, symbol),
                    "pattern": pat,
                    "pattern_name": {"P1":"횡보 후 장대양봉","P2":"전고점 돌파 후 N자형 상승","P3":"쌍바닥 형성 후 상승","P4":"볼린저 스퀴즈","P5":"엔벨로프 하단 반등"}[pat],
                    "score": int(score),
                    "close": int(today["Close"]),
                    "change_rate": round(chg, 2),
                    "volume_ratio": round(vol_ratio, 2),
                    "reason": reason,
                    "is_kospi200": bool(is_k200),
                })
        except Exception as e:
            continue
    discoveries = sorted(discoveries, key=lambda x: (x["pattern"], -x["score"]))
    save_json(RESULT_FILE, {"date": target_date, "stocks": discoveries})
    update_history_and_details(discoveries, target_date)
    print(f"완료 {target_date} {len(discoveries)}개")

if __name__ == "__main__":
    main()
