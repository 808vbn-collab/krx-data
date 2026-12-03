import os, json, datetime, requests, traceback
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import FinanceDataReader as fdr
    HAS_FDR = True
except:
    HAS_FDR = False

KST = datetime.timezone(datetime.timedelta(hours=9))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

# 점수 - 패턴별 고정
SCORE_MAP = {"P1": 72, "P2": 78, "P3": 74, "P4": 76, "P5": 70}
PATTERN_NAME = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

def get_kst_today():
    return datetime.datetime.now(KST).date()

def get_tickers():
    # 방법 1: FinanceDataReader - 깃허브에서도 잘 됨
    if HAS_FDR:
        try:
            df = fdr.StockListing('KRX')
            # Code, Name, Market 컬럼 있음
            tickers = []
            for _, row in df.iterrows():
                code = str(row['Code']).zfill(6)
                name = str(row['Name'])
                market = str(row.get('Market', ''))
                # 스팩, 우선주, 채권 제외 - 이름에 스팩/우선주 있으면 빼기
                if '스팩' in name:
                    continue
                tickers.append({"code": code, "name": name, "market": market})
            if len(tickers) > 2000:
                print(f"종목목록 가져옴 FDR: {len(tickers)}개")
                return tickers
            else:
                print(f"FDR로 가져온 게 적음: {len(tickers)}개, 다음 방법 시도")
        except Exception as e:
            print(f"FDR 실패: {e}")
    # 방법 2: pykrx - 혹시 될 수도 있음
    try:
        from pykrx import stock
        codes = stock.get_market_ticker_list(market="ALL")
        tickers = []
        for code in codes:
            try:
                name = stock.get_market_ticker_name(code)
            except:
                name = code
            tickers.append({"code": code, "name": name, "market": ""})
        if len(tickers) > 2000:
            print(f"종목목록 가져옴 pykrx: {len(tickers)}개")
            return tickers
    except Exception as e:
        print(f"pykrx 실패: {e}")
    return []

def get_kospi200_set():
    s = set()
    if HAS_FDR:
        try:
            df = fdr.StockListing('KOSPI200')
            for _, row in df.iterrows():
                s.add(str(row['Code']).zfill(6))
            print(f"KOSPI200: {len(s)}개")
        except Exception as e:
            print(f"KOSPI200 가져오기 실패: {e}")
    return s

def get_price_df(code):
    # 야후 차트 API로 90일치 가져오기
    for suffix in [".KS", ".KQ"]:
        try:
            end_ts = int(datetime.datetime.now(KST).timestamp()) + 86400
            start_ts = end_ts - 120 * 86400
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}{suffix}?period1={start_ts}&period2={end_ts}&interval=1d"
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
            if r.status_code != 200:
                continue
            j = r.json()
            res = j["chart"]["result"][0]
            ts = res["timestamp"]
            q = res["indicators"]["quote"][0]
            df = pd.DataFrame({
                "date": [datetime.datetime.fromtimestamp(t, tz=KST).date() for t in ts],
                "open": q["open"],
                "high": q["high"],
                "low": q["low"],
                "close": q["close"],
                "volume": q["volume"],
            })
            df = df.dropna().reset_index(drop=True)
            if len(df) >= 40:
                return df
        except:
            continue
    return None

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = -delta.where(delta < 0, 0).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def check_patterns(df, code, name, is_kospi200):
    # df는 날짜순 정렬, 마지막 행이 오늘
    if len(df) < 35:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-2]
    close = float(last["close"])
    open_p = float(last["open"])
    high = float(last["high"])
    low = float(last["low"])
    vol = float(last["volume"]) if not pd.isna(last["volume"]) else 0
    change_rate = (close - float(prev["close"])) / float(prev["close"]) * 100 if float(prev["close"]) != 0 else 0

    # 20일 평균 거래량
    avg_vol20 = df["volume"].iloc[-21:-1].mean() if len(df) >= 22 else 0
    vol_ratio = round(vol / avg_vol20, 2) if avg_vol20 and avg_vol20 > 0 else 0

    # === P1: 횡보 후 장대양봉 ===
    # 30일 박스: 29일전~1일전 고저폭 15% 이내, 오늘 종가가 박스상단 돌파, 거래량 2배, 장대양봉
    try:
        box = df.iloc[-31:-1]
        box_high = box["high"].max()
        box_low = box["low"].min()
        box_range = (box_high - box_low) / box_low * 100 if box_low else 999
        is_long = (close - open_p) / close * 100 >= 3 and close >= high - (high - low) * 0.2
        if box_range <= 15 and close > box_high and vol_ratio >= 2 and is_long and change_rate >= 3:
            return {"pattern": "P1", "score": SCORE_MAP["P1"], "reason": f"30일 박스 {box_range:.1f}% 횡보 후 거래량 {vol_ratio}배 장대양봉 돌파", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass

    # === P2: 전고점 돌파 후 N자 ===
    try:
        # 60일 고점
        high60 = df["high"].iloc[-61:-21].max() if len(df) >= 61 else None
        if high60:
            # 20일 전~10일 전에 고점 돌파한 적이 있고, 그 후 눌림이 돌파가를 지킴, 오늘 재상승
            mid = df.iloc[-21:-1]
            broke = (mid["close"] > high60).any()
            if broke:
                after_low = df["low"].iloc[-10:].min()
                if after_low >= high60 * 0.97 and change_rate >= 1 and close > float(prev["close"]) and close > high60:
                    return {"pattern": "P2", "score": SCORE_MAP["P2"], "reason": f"전고점 {int(high60)}원 돌파 후 눌림 지지, 오늘 재상승", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass

    # === P3: 쌍바닥 ===
    try:
        window = df.iloc[-61:]
        # 두 개의 저점 찾기: 전체 저점과 그 이후 저점
        low1_idx = window["low"].idxmin()
        # low1 이후 구간
        after = window.loc[low1_idx+1:]
        if len(after) >= 10:
            low2_idx = after["low"].idxmin()
            low1 = float(window.loc[low1_idx, "low"])
            low2 = float(after.loc[low2_idx, "low"])
            # 두 번째 바닥이 더 높고, 사이 고점 돌파
            mid_high = window.loc[low1_idx:low2_idx, "high"].max() if low2_idx > low1_idx else 0
            if low2 > low1 * 1.01 and close > mid_high and change_rate >= 1:
                return {"pattern": "P3", "score": SCORE_MAP["P3"], "reason": f"쌍바닥 형성, 두번째 바닥이 더 높고 중간고점 돌파", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass

    # === P4: 볼린저 스퀴즈 ===
    try:
        closes = df["close"]
        ma20 = closes.rolling(20).mean()
        std20 = closes.rolling(20).std()
        upper = ma20 + std20 * 2
        lower = ma20 - std20 * 2
        # 최근 5일 중 밴드폭이 좁았던 적이 있음
        band_width = (upper - lower) / ma20 * 100
        recent_narrow = (band_width.iloc[-6:-1] < 10).any()
        if recent_narrow and close > float(upper.iloc[-1]) and close > open_p and close >= high - (high - low) * 0.3:
            return {"pattern": "P4", "score": SCORE_MAP["P4"], "reason": f"볼린저 밴드 축소 후 상단 돌파, 고가 근처 마감", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass

    # === P5: 엔벨로프 하단 반등 (KOSPI200만) ===
    if is_kospi200:
        try:
            closes = df["close"]
            ma20 = closes.rolling(20).mean()
            env_low = ma20 * 0.90
            rsi14 = rsi(closes, 14)
            # 최근 3일 중 엔벨로프 하단 터치 + RSI 30 이하 + 오늘 양봉
            touched = (df["low"].iloc[-4:-1] <= env_low.iloc[-4:-1]).any()
            if touched and float(rsi14.iloc[-2]) < 35 and close > open_p and change_rate >= 1:
                return {"pattern": "P5", "score": SCORE_MAP["P5"], "reason": f"KOSPI200, 엔벨로프 하단 터치 후 반전 양봉, RSI 과매도", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
        except:
            pass

    return None

def process_one(item, kospi200_set):
    code = item["code"]
    name = item["name"]
    is_kospi200 = code in kospi200_set
    df = get_price_df(code)
    if df is None:
        return None
    res = check_patterns(df, code, name, is_kospi200)
    if res is None:
        return None
    res.update({"code": code, "name": name, "pattern_name": PATTERN_NAME[res["pattern"]], "is_kospi200": is_kospi200, "volume_ratio": res["vol_ratio"]})
    return res

def main():
    tickers = get_tickers()
    print(f"기준일 계산 중...")
    if len(tickers) == 0:
        print("전종목 0개 - 종목 목록을 못 가져왔어요. 저장 안 하고 끝냅니다. (가짜 0개 방지)")
        return
    kospi200_set = get_kospi200_set()
    # 기준일: 오늘 KST 기준 가장 최근 거래일 - 야후에서 005930으로 확인
    # 간단히: 오늘에서 주말 빼기
    today = get_kst_today()
    # 기준일은 오늘에서 가장 가까운 평일 (토/일이면 금요일)
    base_date = today
    while base_date.weekday() >= 5:
        base_date -= datetime.timedelta(days=1)
    # 장 마감 전(15:40 전)에 돌면 전날로
    now_kst = datetime.datetime.now(KST)
    if now_kst.hour < 16:
        base_date -= datetime.timedelta(days=1)
        while base_date.weekday() >= 5:
            base_date -= datetime.timedelta(days=1)
    base_str = base_date.strftime("%Y-%m-%d")
    print(f"기준일 {base_str}, 전종목 {len(tickers)}개")

    stocks = []
    with ThreadPoolExecutor(max_workers=20) as ex:
        futures = {ex.submit(process_one, it, kospi200_set): it for it in tickers}
        for fut in as_completed(futures):
            try:
                r = fut.result()
                if r:
                    stocks.append(r)
            except Exception as e:
                pass
    # 점수 순 정렬
    stocks = sorted(stocks, key=lambda x: x["score"], reverse=True)
    counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1","P2","P3","P4","P5"]}
    print(f"완료: {base_str} {len(stocks)}개, {counts}")

    # result.json 저장
    result = {"date": base_str, "count": len(stocks), "stocks": stocks}
    with open(os.path.join(DATA_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    # history / details - 날짜별로 누적
    hist_path = os.path.join(DATA_DIR, "discovery_history.json")
    det_path = os.path.join(DATA_DIR, "discovery_details.json")
    try:
        hist = json.load(open(hist_path, encoding="utf-8")) if os.path.exists(hist_path) else []
    except:
        hist = []
    try:
        det = json.load(open(det_path, encoding="utf-8")) if os.path.exists(det_path) else []
    except:
        det = []
    # 같은 날짜 있으면 교체
    hist = [h for h in hist if h.get("date") != base_str]
    det = [d for d in det if d.get("date") != base_str]
    hist.append({"date": base_str, "counts": counts, "total": len(stocks)})
    for s in stocks:
        det.append({"date": base_str, "code": s["code"], "name": s["name"], "pattern": s["pattern"], "score": s["score"]})
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)
    with open(det_path, "w", encoding="utf-8") as f:
        json.dump(det, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
