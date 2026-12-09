import os
import json
import datetime
import time
import requests
import pandas as pd
import numpy as np

try:
    import FinanceDataReader as fdr
except:
    fdr = None
import yfinance as yf

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

RESULT_PATH = os.path.join(DATA_DIR, "result.json")
HISTORY_PATH = os.path.join(DATA_DIR, "discovery_history.json")
DETAILS_PATH = os.path.join(DATA_DIR, "discovery_details.json")
PRICE_HISTORY_PATH = os.path.join(DATA_DIR, "price_history.csv")

YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0"}

# 공통 거래 조건, 패턴 통과해도 하나라도 미달이면 탈락
COMMON_TODAY_VALUE_MIN = 500_000_000
COMMON_TODAY_VOLUME_MIN = 30000
COMMON_AVG20_VOLUME_MIN = 30000
COMMON_AVG20_VALUE_MIN = 500_000_000
COMMON_MARCAP_MIN = 50_000_000_000

PATTERN_NAMES = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

def get_target_date():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    d = now.date()
    # 평일이면 오늘, 주말이면 금요일이 기준일
    if d.weekday() == 5:
        d = d - datetime.timedelta(days=1)
    elif d.weekday() == 6:
        d = d - datetime.timedelta(days=2)
    return d.strftime("%Y-%m-%d")

def has_hangul(s):
    return any("\uac00" <= c <= "\ud7a3" for c in (s or ""))

def yahoo_suffix(code, market):
    if market and "KOSDAQ" in str(market).upper():
        return ".KQ"
    if market and "KOSPI" in str(market).upper():
        return ".KS"
    return ".KS"

def get_krx_list():
    if fdr is None:
        raise RuntimeError("FinanceDataReader가 없어")
    df = fdr.StockListing("KRX")
    # 우선주, 스팩, 리츠, ETF 등은 제외하고 일반 보통주 위주로
    out = []
    for _, r in df.iterrows():
        code = str(r.get("Symbol", "")).strip().zfill(6)
        name = str(r.get("Name", "")).strip()
        market = str(r.get("Market", "")).strip()
        if not code.isdigit():
            continue
        if "스팩" in name or "ETF" in name or "ETN" in name:
            continue
        out.append({"code": code, "name": name, "market": market})
    return out

def get_kospi200_set():
    try:
        if fdr is None:
            return set()
        df = fdr.StockListing("KOSPI200")
        return set(str(x).strip().zfill(6) for x in df["Symbol"].tolist())
    except:
        pass
    try:
        # 대체 경로, KRX KIND에서 가져오기
        url = "https://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13"
        df = pd.read_html(url, header=0)[0]
        df.columns = [c.strip() for c in df.columns]
        if "종목코드" in df.columns:
            return set(str(x).strip().zfill(6) for x in df["종목코드"].tolist())
    except:
        pass
    return set()

def fetch_market_caps_batch(codes_suffix_list):
    # codes_suffix_list: [(code, yahoo_symbol), ...] -> {code: marcap}
    result = {}
    for i in range(0, len(codes_suffix_list), 100):
        chunk = codes_suffix_list[i:i+100]
        syms = ",".join([s for _, s in chunk])
        try:
            url = f"https://query1.finance.yahoo.com/v6/finance/quote?symbols={syms}&lang=ko-KR"
            r = requests.get(url, headers=YAHOO_HEADERS, timeout=10)
            j = r.json()
            res = j.get("quoteResponse", {}).get("result", [])
            sym_to_cap = {}
            for item in res:
                sym = item.get("symbol", "")
                cap = item.get("marketCap", 0) or 0
                sym_to_cap[sym] = int(cap)
            for code, sym in chunk:
                result[code] = sym_to_cap.get(sym, 0)
        except:
            for code, _ in chunk:
                if code not in result:
                    result[code] = 0
        time.sleep(0.2)
    return result

def fetch_korean_name_batch(codes):
    # 최종 선정된 종목만 한글 이름으로 고쳐, 전체를 다 부르면 느려져
    out = {}
    for code in codes:
        try:
            for suffix in [".KS", ".KQ"]:
                sym = f"{code}{suffix}"
                url = f"https://query1.finance.yahoo.com/v6/finance/quote?symbols={sym}&lang=ko-KR"
                r = requests.get(url, headers=YAHOO_HEADERS, timeout=5)
                j = r.json()
                res = j.get("quoteResponse", {}).get("result", [])
                if res:
                    nm = res[0].get("shortName") or res[0].get("longName") or ""
                    if nm and has_hangul(nm):
                        out[code] = nm
                        break
        except:
            continue
    return out

def load_price_history():
    if os.path.exists(PRICE_HISTORY_PATH):
        try:
            df = pd.read_csv(PRICE_HISTORY_PATH)
            return df
        except:
            return pd.DataFrame(columns=["date", "code", "close", "volume", "open", "high", "low"])
    return pd.DataFrame(columns=["date", "code", "close", "volume", "open", "high", "low"])

def update_price_history(krx_list, target_date):
    # 첫날은 120일치, 그 다음부터는 오늘 하루만 추가
    hist = load_price_history()
    if len(hist) > 0 and target_date in set(hist["date"].astype(str).tolist()):
        return hist
    # 오늘 데이터가 없으면 150개씩 배치로 받아서 오늘 하루만 추가
    all_rows = []
    codes = [x["code"] for x in krx_list]
    code_to_market = {x["code"]: x["market"] for x in krx_list}
    for i in range(0, len(codes), 150):
        chunk = codes[i:i+150]
        syms = [f"{c}{yahoo_suffix(c, code_to_market.get(c, ''))}" for c in chunk]
        try:
            data = yf.download(syms, period="5d", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            for code, sym in zip(chunk, syms):
                try:
                    if len(syms) == 1:
                        sub = data
                    else:
                        if sym not in data.columns.get_level_values(0):
                            continue
                        sub = data[sym]
                    if sub is None or len(sub) == 0:
                        continue
                    # 마지막 거래일 행
                    last = sub.dropna(subset=["Close"]).tail(1)
                    if len(last) == 0:
                        continue
                    row = last.iloc[0]
                    close = float(row["Close"])
                    volume = int(row["Volume"]) if not pd.isna(row["Volume"]) else 0
                    open_p = float(row["Open"]) if not pd.isna(row["Open"]) else close
                    high = float(row["High"]) if not pd.isna(row["High"]) else close
                    low = float(row["Low"]) if not pd.isna(row["Low"]) else close
                    if close <= 0:
                        continue
                    all_rows.append({"date": target_date, "code": code, "close": close, "volume": volume, "open": open_p, "high": high, "low": low})
                except:
                    continue
        except:
            continue
        time.sleep(0.3)
    if all_rows:
        new_df = pd.DataFrame(all_rows)
        if len(hist) == 0:
            # 첫날은 120일치가 필요하지만, 오늘 하루만 있어도 패턴 계산용으로는 120일 히스토리를 별도로 다운로드
            # 여기서는 오늘치만 저장하고, 패턴 계산용 120일 히스토리는 fetch_120d_history에서 따로 처리
            hist = new_df
        else:
            hist = pd.concat([hist, new_df], ignore_index=True)
        hist.to_csv(PRICE_HISTORY_PATH, index=False)
    return hist

def fetch_120d_history(krx_list):
    # 패턴 계산용 120일치, 150개씩 배치
    out = {}
    codes = [x["code"] for x in krx_list]
    code_to_market = {x["code"]: x["market"] for x in krx_list}
    for i in range(0, len(codes), 150):
        chunk = codes[i:i+150]
        syms = [f"{c}{yahoo_suffix(c, code_to_market.get(c, ''))}" for c in chunk]
        try:
            data = yf.download(syms, period="120d", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            for code, sym in zip(chunk, syms):
                try:
                    if len(syms) == 1:
                        sub = data
                    else:
                        if sym not in data.columns.get_level_values(0):
                            continue
                        sub = data[sym]
                    if sub is None or len(sub) == 0:
                        continue
                    sub = sub.dropna(subset=["Close"])
                    if len(sub) < 30:
                        continue
                    df = pd.DataFrame({
                        "Close": sub["Close"].astype(float),
                        "Volume": sub["Volume"].fillna(0).astype(float),
                        "Open": sub["Open"].astype(float),
                        "High": sub["High"].astype(float),
                        "Low": sub["Low"].astype(float),
                    })
                    df.index = pd.to_datetime(sub.index).date
                    out[code] = df
                except:
                    continue
        except:
            continue
    return out

def check_common_conditions(df, close, volume, market_cap):
    # 패턴 통과해도 아래 5개 중 하나라도 미달이면 탈락
    today_value = close * volume
    if today_value < COMMON_TODAY_VALUE_MIN:
        return False, f"당일 거래대금 {int(today_value/100000000)}억 미달"
    if volume < COMMON_TODAY_VOLUME_MIN:
        return False, f"당일 거래량 {int(volume)}주 미달"
    if len(df) < 20:
        return False, "20일 데이터 부족"
    last20 = df.tail(20)
    avg20_vol = float(last20["Volume"].mean())
    avg20_val = float((last20["Close"] * last20["Volume"]).mean())
    if avg20_vol < COMMON_AVG20_VOLUME_MIN:
        return False, f"20일 평균 거래량 {int(avg20_vol)}주 미달"
    if avg20_val < COMMON_AVG20_VALUE_MIN:
        return False, f"20일 평균 거래대금 {int(avg20_val/100000000)}억 미달"
    if market_cap < COMMON_MARCAP_MIN:
        return False, f"시가총액 {int(market_cap/100000000)}억 미달"
    return True, "공통 통과"

def calc_score_base(volume_ratio, change_rate):
    # 기본 40점 + 거래량, 등락률로 최대 60점, 종목마다 다르게
    s = 40
    # 거래량 배수, 최대 25점
    if volume_ratio >= 5:
        s += 25
    elif volume_ratio >= 3:
        s += 20
    elif volume_ratio >= 2:
        s += 15
    elif volume_ratio >= 1.5:
        s += 10
    elif volume_ratio >= 1.2:
        s += 5
    # 등락률, 최대 20점
    if change_rate >= 10:
        s += 20
    elif change_rate >= 7:
        s += 15
    elif change_rate >= 5:
        s += 10
    elif change_rate >= 3:
        s += 7
    elif change_rate >= 1:
        s += 4
    return s

def check_p1(df):
    # 횡보 후 장대양봉
    if len(df) < 31:
        return None
    today = df.iloc[-1]
    prev30 = df.iloc[-31:-1]
    close = float(today["Close"])
    open_p = float(today["Open"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    # 30일 박스, 고저폭 20% 이내로 횡보
    box_high = float(prev30["High"].max())
    box_low = float(prev30["Low"].min())
    if box_low <= 0:
        return None
    box_range = (box_high - box_low) / box_low * 100
    if box_range > 20:
        return None
    if close <= box_high:
        return None
    # 장대양봉, 양봉, 3% 이상 상승
    if close <= open_p:
        return None
    if change_rate < 3:
        return None
    # 거래량 1.8배 이상
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    if avg20_vol <= 0:
        return None
    vol_ratio = volume / avg20_vol
    if vol_ratio < 1.8:
        return None
    body = (close - open_p) / open_p * 100 if open_p else 0
    score = calc_score_base(vol_ratio, change_rate)
    score += 5 if body >= 5 else 0
    score += 5 if box_range <= 12 else 0
    score = min(100, int(score))
    reason = f"30일 박스 {box_range:.1f}% 횡보 후 장대양봉 돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P1", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p2(df):
    # 전고점 돌파 후 N자형 상승
    if len(df) < 61:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if change_rate < 1:
        return None
    # 60일 전고점
    high60 = float(df.iloc[-61:-1]["High"].max())
    if close <= high60 * 1.0:
        # 오늘 전고점 돌파해야 함, 1% 이상은 아니어도 돌파 자체는 필요
        if close <= high60:
            return None
    # N자, 직전 5일 중 눌림이 있었는지
    last5_low = float(df.iloc[-6:-1]["Low"].min())
    last5_high = float(df.iloc[-6:-1]["High"].max())
    if last5_low <= 0:
        return None
    # 눌림 후 재상승, 최근 저점 대비 오늘 3% 이상
    if close < last5_low * 1.03:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.0:
        return None
    score = calc_score_base(vol_ratio, change_rate)
    score += 8 if close > high60 * 1.03 else 3
    score = min(100, int(score))
    reason = f"전고점 {int(high60)}원 돌파 후 N자형 재상승, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P2", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p3(df):
    # 쌍바닥 형성 후 상승, 가운데 봉우리 15% 이상이 핵심
    if len(df) < 41:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if change_rate < 1:
        return None
    # 최근 40일에서 저점1, 봉우리, 저점2 찾기
    window = df.iloc[-41:-1].copy()
    # 저점1은 앞 20일 중 최저, 저점2는 뒤 20일 중 최저
    low1_idx = window.iloc[:20]["Low"].idxmin()
    low1 = float(window.loc[low1_idx, "Low"])
    low2_idx = window.iloc[20:]["Low"].idxmin()
    low2 = float(window.loc[low2_idx, "Low"])
    if low1 <= 0 or low2 <= 0:
        return None
    # 저점 차이 2% 이내
    diff = abs(low2 - low1) / low1 * 100
    if diff > 2:
        return None
    # 가운데 봉우리, low1과 low2 사이 최고가
    try:
        pos1 = window.index.get_loc(low1_idx)
        pos2 = window.index.get_loc(low2_idx)
        if pos1 > pos2:
            pos1, pos2 = pos2, pos1
        peak = float(window.iloc[pos1:pos2+1]["High"].max())
    except:
        peak = float(window["High"].max())
    base_low = max(low1, low2)
    peak_rate = (peak - base_low) / base_low * 100 if base_low else 0
    if peak_rate < 15:
        return None
    # 목선 3% 돌파, 목선 = 봉우리
    if close < peak * 1.03:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.5:
        return None
    score = calc_score_base(vol_ratio, change_rate)
    score += 10 if peak_rate >= 20 else 5
    score += 5 if diff <= 1 else 0
    score = min(100, int(score))
    reason = f"쌍바닥 저점 차이 {diff:.2f}%, 봉우리 {peak_rate:.1f}% 상승 후 목선 3% 돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P3", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p4(df):
    # 볼린저 스퀴즈
    if len(df) < 31:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    open_p = float(today["Open"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if change_rate < 1:
        return None
    if close <= open_p:
        return None
    # 20일 이동평균, 볼린저 밴드
    closes = df["Close"].astype(float)
    ma20 = closes.rolling(20).mean()
    std20 = closes.rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
    # 밴드폭 = (상단 - 하단) / 중간
    width = (upper - lower) / ma20
    if len(width) < 11:
        return None
    last10_width = width.tail(10)
    avg_width = float(width.tail(10).mean())
    today_width = float(width.iloc[-1])
    count_narrow = int((last10_width < 0.10).sum())
    if avg_width > 0.08:
        return None
    if today_width > 0.07:
        return None
    if count_narrow < 5:
        return None
    # 상단 1% 돌파
    upper_today = float(upper.iloc[-1])
    if close < upper_today * 1.01:
        return None
    # 20일선 위
    ma20_today = float(ma20.iloc[-1])
    if close < ma20_today:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.5:
        return None
    score = calc_score_base(vol_ratio, change_rate)
    score += 8 if today_width <= 0.05 else 3
    score += 5 if count_narrow >= 7 else 0
    score = min(100, int(score))
    reason = f"볼린저 밴드폭 평균 {avg_width:.3f}, 오늘 {today_width:.3f}, 상단 1% 돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P4", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p5(df, is_kospi200):
    # 엔벨로프 하단 반등, KOSPI200만
    if not is_kospi200:
        return None
    if len(df) < 31:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    open_p = float(today["Open"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if change_rate < 1:
        return None
    if close <= open_p:
        return None
    closes = df["Close"].astype(float)
    ma20 = closes.rolling(20).mean()
    ma20_today = float(ma20.iloc[-1])
    lower_env = ma20_today * 0.90
    upper_env = ma20_today * 1.10
    # 최근 3일 중 하단 터치
    touched = False
    for i in range(-4, -1):
        low_i = float(df.iloc[i]["Low"])
        if low_i <= lower_env * 1.02:
            touched = True
            break
    if not touched:
        # 오늘 저점이 하단 근처여도 인정
        if float(today["Low"]) > lower_env * 1.02:
            return None
    if close < lower_env:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.0:
        return None
    score = calc_score_base(vol_ratio, change_rate)
    score += 5
    score = min(100, int(score))
    reason = f"KOSPI200 엔벨로프 하단 {int(lower_env)}원 터치 후 반전 양봉, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P5", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def main():
    target_date = get_target_date()
    print(f"기준일: {target_date}")
    krx_list = get_krx_list()
    print(f"전체 종목: {len(krx_list)}")
    kospi200 = get_kospi200_set()
    print(f"KOSPI200: {len(kospi200)}")
    # 가격 히스토리, 오늘 하루만 추가
    update_price_history(krx_list, target_date)
    # 패턴 계산용 120일 히스토리
    hist_map = fetch_120d_history(krx_list)
    print(f"히스토리 확보: {len(hist_map)}")
    # 시가총액, 배치로
    codes_suffix = []
    code_to_market = {x["code"]: x["market"] for x in krx_list}
    for x in krx_list:
        code = x["code"]
        sym = f"{code}{yahoo_suffix(code, x['market'])}"
        codes_suffix.append((code, sym))
    marcap_map = fetch_market_caps_batch(codes_suffix)
    print("시가총액 확보 완료")
    results = []
    excluded_common = 0
    for item in krx_list:
        code = item["code"]
        name = item["name"]
        df = hist_map.get(code)
        if df is None or len(df) < 30:
            continue
        today = df.iloc[-1]
        close = float(today["Close"])
        volume = float(today["Volume"])
        # 패턴 검사, 하나라도 통과하면
        found = None
        for fn, is_p5 in [
            (check_p1, False),
            (check_p2, False),
            (check_p3, False),
            (check_p4, False),
        ]:
            r = fn(df)
            if r is not None:
                found = r
                break
        if found is None:
            r5 = check_p5(df, code in kospi200)
            if r5 is not None:
                found = r5
        if found is None:
            continue
        # 공통 거래 조건, 패턴 통과해도 미달이면 탈락
        marcap = marcap_map.get(code, 0)
        ok, why = check_common_conditions(df, close, volume, marcap)
        if not ok:
            excluded_common += 1
            continue
        prev_close = float(df.iloc[-2]["Close"])
        change_rate = found["change_rate"]
        results.append({
            "code": code,
            "name": name,
            "pattern": found["pattern"],
            "pattern_name": PATTERN_NAMES[found["pattern"]],
            "score": int(found["score"]),
            "reason": found["reason"],
            "close": int(close),
            "change_rate": round(change_rate, 2),
            "volume_ratio": found["volume_ratio"],
            "is_kospi200": code in kospi200,
            "today_value": int(close * volume),
            "today_volume": int(volume),
            "marcap": int(marcap),
        })
    # 점수 높은 순
    results = sorted(results, key=lambda x: x["score"], reverse=True)
    # 최종 종목만 한글 이름 고치기
    final_codes = [r["code"] for r in results]
    name_fix = fetch_korean_name_batch(final_codes)
    for r in results:
        if r["code"] in name_fix:
            r["name"] = name_fix[r["code"]]
    counts = {p: sum(1 for r in results if r["pattern"] == p) for p in ["P1", "P2", "P3", "P4", "P5"]}
    print(f"최종: {len(results)}개, {counts}, 공통 탈락: {excluded_common}개")
    out = {"date": target_date, "total": len(krx_list), "stocks": results, "counts": counts}
    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    # 히스토리 누적
    hist_list = []
    if os.path.exists(HISTORY_PATH):
        try:
            with open(HISTORY_PATH, encoding="utf-8") as f:
                hist_list = json.load(f)
        except:
            hist_list = []
    hist_list = [h for h in hist_list if h.get("date") != target_date]
    hist_list.append({"date": target_date, "counts": counts, "stocks": results})
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(hist_list, f, ensure_ascii=False, indent=2)
    details_list = []
    if os.path.exists(DETAILS_PATH):
        try:
            with open(DETAILS_PATH, encoding="utf-8") as f:
                details_list = json.load(f)
        except:
            details_list = []
    details_list = [d for d in details_list if d.get("date") != target_date]
    details_list.append({"date": target_date, "stocks": results})
    with open(DETAILS_PATH, "w", encoding="utf-8") as f:
        json.dump(details_list, f, ensure_ascii=False, indent=2)
    print("저장 완료")

if __name__ == "__main__":
    main()
