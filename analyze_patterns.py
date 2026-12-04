import os, json, datetime, requests, re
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

# P3는 가변 85/100점이라서 여기는 참고용. 실제 점수는 check_patterns에서 계산해.
SCORE_MAP = {"P1": 72, "P2": 78, "P3": 85, "P4": 76, "P5": 70}
PATTERN_NAME = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

def get_tickers_naver():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Referer": "https://finance.naver.com/sise/sise_market_sum.naver",
        "Accept": "application/json, text/plain, */*",
    }
    urls_template = [
        "https://finance.naver.com/sise/siseMarketSum.naver?json=true&page={page}&pageSize=500&sosok={sosok}",
        "https://api.finance.naver.com/sise/siseMarketSum.naver?json=true&page={page}&pageSize=500&sosok={sosok}",
        "https://finance.naver.com/api/sise/siseMarketSum.naver?json=true&page={page}&pageSize=500&sosok={sosok}",
    ]
    for tpl in urls_template:
        tickers = []
        ok = True
        for sosok in [0, 1]:
            market = "KOSPI" if sosok == 0 else "KOSDAQ"
            page = 1
            while page <= 10:
                url = tpl.format(page=page, sosok=sosok)
                try:
                    r = requests.get(url, headers=headers, timeout=10)
                    if r.status_code != 200:
                        ok = False
                        break
                    j = r.json()
                    items = j.get("result", {}).get("itemList", [])
                    if not items:
                        break
                    for it in items:
                        code = it.get("cd")
                        name = it.get("nm")
                        if code and name:
                            tickers.append({"code": code, "name": name, "market": market, "marketCap": 0})
                    total = j.get("result", {}).get("totalCount", 0)
                    cnt = len([t for t in tickers if t["market"] == market])
                    if total and cnt >= total:
                        break
                    page += 1
                except:
                    ok = False
                    break
            if not ok:
                break
        print(f"네이버 시도 결과: {len(tickers)}개")
        if len(tickers) > 2000:
            return tickers
    return []

def get_tickers_yahoo():
    try:
        sess = requests.Session()
        sess.headers.update({"User-Agent": "Mozilla/5.0"})
        sess.get("https://fc.yahoo.com", timeout=10)
        crumb_resp = sess.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        crumb = crumb_resp.text.strip() if crumb_resp.status_code == 200 else ""
        print(f"야후 crumb: {'받음' if crumb else '못받음'}")
    except Exception as e:
        print(f"야후 crumb 실패: {e}")
        sess = requests.Session()
        crumb = ""
    headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Accept": "application/json"}
    tickers = []
    seen = set()
    for exch in ["KSC", "KOE", "KOS", "KQ"]:
        offset = 0
        exch_count = 0
        while True:
            payload = {"size": 250, "offset": offset, "sortField": "ticker", "sortType": "ASC", "quoteType": "EQUITY", "query": {"operator": "eq", "operands": ["exchange", exch]}}
            try:
                url = "https://query1.finance.yahoo.com/v1/finance/screener"
                if crumb:
                    url += f"?crumb={crumb}"
                r = sess.post(url, json=payload, headers=headers, timeout=15)
                if r.status_code != 200:
                    print(f"야후 {exch} 상태 {r.status_code}")
                    break
                j = r.json()
                res = j.get("finance", {}).get("result", [])
                if not res:
                    break
                quotes = res[0].get("quotes", [])
                total = res[0].get("total", 0)
                if exch_count == 0:
                    print(f"야후 {exch} 전체 {total}개")
                if not quotes:
                    break
                for q in quotes:
                    sym = q.get("symbol", "")
                    code = sym.split(".")[0] if "." in sym else sym
                    name = q.get("shortName") or q.get("longName") or code
                    mc = q.get("marketCap", 0)
                    if isinstance(mc, dict):
                        mc = mc.get("raw", 0) or 0
                    if len(code) == 6 and code.isdigit() and code not in seen:
                        seen.add(code)
                        tickers.append({"code": code, "name": str(name), "market": exch, "marketCap": int(mc) if mc else 0})
                        exch_count += 1
                offset += len(quotes)
                if offset >= total:
                    break
            except Exception as e:
                print(f"야후 스크리너 에러 {exch}: {e}")
                break
        print(f"야후 {exch} 가져옴 {exch_count}개, 누적 {len(tickers)}개")
    print(f"야후 스크리너 결과: {len(tickers)}개")
    return tickers

def get_tickers_krx():
    try:
        today = datetime.datetime.now(KST).date()
        trd = today
        while trd.weekday() >= 5:
            trd -= datetime.timedelta(days=1)
        trd_str = trd.strftime("%Y%m%d")
        url = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101",
        }
        data = {
            "bld": "DBMS/MDC/STAT/standard/MDCSTAT01501",
            "locale": "ko_KR",
            "mktId": "ALL",
            "trdDd": trd_str,
            "share": "1",
            "money": "1",
            "csvxls_isNo": "false",
        }
        r = requests.post(url, data=data, headers=headers, timeout=20)
        print(f"KRX 공식 시도 상태 {r.status_code}")
        if r.status_code != 200:
            return []
        j = r.json()
        out = j.get("output", [])
        tickers = []
        for it in out:
            code = it.get("ISU_CD")
            name = it.get("ISU_NM")
            mkt = it.get("MKT_NM", "")
            if code and name and len(str(code)) == 6:
                tickers.append({"code": str(code), "name": str(name), "market": mkt, "marketCap": 0})
        print(f"KRX 공식 결과: {len(tickers)}개")
        return tickers
    except Exception as e:
        print(f"KRX 공식 실패: {e}")
        return []

def get_tickers_fdr():
    if not HAS_FDR:
        return []
    try:
        df = fdr.StockListing('KRX')
        tickers = []
        for _, row in df.iterrows():
            code = str(row['Code']).zfill(6)
            name = str(row['Name'])
            if '스팩' in name:
                continue
            tickers.append({"code": code, "name": name, "market": str(row.get('Market', '')), "marketCap": 0})
        print(f"FDR 결과: {len(tickers)}개")
        return tickers
    except Exception as e:
        print(f"FDR 실패: {e}")
        return []

def get_tickers():
    t = get_tickers_naver()
    if len(t) > 2000:
        print(f"종목목록 가져옴 네이버: {len(t)}개")
        return t
    print("네이버 부족, 야후 시도")
    t2 = get_tickers_yahoo()
    if len(t2) > 2000:
        print(f"종목목록 가져옴 야후: {len(t2)}개")
        return t2
    print("야후 부족, KRX 공식 시도")
    t3 = get_tickers_krx()
    if len(t3) > 2000:
        print(f"종목목록 가져옴 KRX: {len(t3)}개")
        return t3
    print("KRX 부족, FDR 시도")
    t4 = get_tickers_fdr()
    if len(t4) > 2000:
        print(f"종목목록 가져옴 FDR: {len(t4)}개")
        return t4
    best = max([t, t2, t3, t4], key=len)
    print(f"제일 많은 걸로 사용: {len(best)}개")
    return best

def get_kospi200_by_marketcap(tickers):
    try:
        kospi = [t for t in tickers if t.get("market") in ["KSC", "KOSPI"] and t.get("marketCap", 0) > 0]
        print(f"KOSPI200 시가총액 방식: KOSPI 중 시가총액 있는 종목 {len(kospi)}개")
        if len(kospi) >= 200:
            kospi_sorted = sorted(kospi, key=lambda x: x["marketCap"], reverse=True)[:200]
            s = set(t["code"] for t in kospi_sorted)
            print(f"KOSPI200 시가총액 방식 성공: {len(s)}개, 1위 {kospi_sorted[0]['name']} {kospi_sorted[0]['code']}")
            return s
        print("KOSPI200 시가총액이 tickers에 없어서 야후에서 다시 가져옴")
        sess = requests.Session()
        sess.headers.update({"User-Agent": "Mozilla/5.0"})
        sess.get("https://fc.yahoo.com", timeout=10)
        crumb_resp = sess.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        crumb = crumb_resp.text.strip() if crumb_resp.status_code == 200 else ""
        headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Accept": "application/json"}
        all_kospi = []
        offset = 0
        while offset < 1000:
            payload = {"size": 250, "offset": offset, "sortField": "ticker", "sortType": "ASC", "quoteType": "EQUITY", "query": {"operator": "eq", "operands": ["exchange", "KSC"]}}
            url = "https://query1.finance.yahoo.com/v1/finance/screener"
            if crumb:
                url += f"?crumb={crumb}"
            r = sess.post(url, json=payload, headers=headers, timeout=15)
            if r.status_code != 200:
                break
            j = r.json()
            res = j.get("finance", {}).get("result", [])
            if not res:
                break
            quotes = res[0].get("quotes", [])
            total = res[0].get("total", 0)
            if not quotes:
                break
            for q in quotes:
                sym = q.get("symbol", "")
                code = sym.split(".")[0] if "." in sym else sym
                mc = q.get("marketCap", 0)
                if isinstance(mc, dict):
                    mc = mc.get("raw", 0) or 0
                if len(code) == 6 and code.isdigit():
                    all_kospi.append({"code": code, "marketCap": int(mc) if mc else 0})
            offset += len(quotes)
            if offset >= total:
                break
        print(f"KOSPI200 야후 KSC 다시 가져옴 {len(all_kospi)}개")
        all_kospi = [x for x in all_kospi if x["marketCap"] > 0]
        all_kospi = sorted(all_kospi, key=lambda x: x["marketCap"], reverse=True)[:200]
        s = set(x["code"] for x in all_kospi)
        print(f"KOSPI200 시가총액 방식 2차 성공: {len(s)}개")
        return s
    except Exception as e:
        print(f"KOSPI200 시가총액 방식 실패: {e}")
        return set()

def get_kospi200_set(tickers):
    s = set()
    try:
        sess = requests.Session()
        sess.headers.update({"User-Agent": "Mozilla/5.0"})
        sess.get("https://fc.yahoo.com", timeout=10)
        crumb_resp = sess.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        crumb = crumb_resp.text.strip() if crumb_resp.status_code == 200 else ""
        for host in ["query1.finance.【entity-yahoo¦canonical_name=Yahoo】.com", "query2.finance.【entity-yahoo¦canonical_name=Yahoo】.com"]:
            for sym in ["%5EKS200", "^KS200"]:
                url = f"https://{host}/v10/finance/quoteSummary/{sym}?modules=components"
                if crumb:
                    url += f"&crumb={crumb}"
                try:
                    r = sess.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                    print(f"KOSPI200 야후 components {host} {sym} 상태 {r.status_code}")
                    if r.status_code != 200:
                        continue
                    j = r.json()
                    res = j.get("quoteSummary", {}).get("result", [])
                    if not res:
                        continue
                    comps = res[0].get("components", {}).get("components", [])
                    print(f"KOSPI200 야후 components 개수 {len(comps)}개")
                    for c in comps:
                        symbol = c.get("symbol", "")
                        code = symbol.split(".")[0] if "." in symbol else symbol
                        if len(code) == 6 and code.isdigit():
                            s.add(code)
                    if len(s) > 100:
                        print(f"KOSPI200 야후 성공: {len(s)}개")
                        return s
                except Exception as e:
                    print(f"KOSPI200 야후 components 실패: {e}")
                    continue
    except Exception as e:
        print(f"KOSPI200 야후 실패: {e}")
    s2 = get_kospi200_by_marketcap(tickers)
    if len(s2) >= 150:
        print(f"KOSPI200 최종 시가총액 방식: {len(s2)}개")
        return s2
    print(f"KOSPI200 최종: {len(s)}개")
    return s

def get_korean_name(code, fallback):
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        for url in [
            f"https://m.stock.naver.com/api/stock/{code}/basic",
            f"https://api.stock.naver.com/stock/{code}/basic",
        ]:
            try:
                r = requests.get(url, headers=headers, timeout=5)
                if r.status_code == 200:
                    j = r.json()
                    name = None
                    if isinstance(j, dict):
                        name = j.get("stockName") or j.get("name")
                        if not name and isinstance(j.get("result"), dict):
                            name = j["result"].get("stockName") or j["result"].get("name")
                        if not name and isinstance(j.get("stock"), dict):
                            name = j["stock"].get("stockName")
                    if name and len(str(name)) < 30:
                        return str(name).strip()
            except:
                continue
        r = requests.get(f"https://finance.naver.com/item/main.naver?code={code}", headers=headers, timeout=5)
        if r.status_code == 200:
            m = re.search(r'<title>(.*?) : 네이버', r.text)
            if m:
                name = m.group(1).strip()
                if name and len(name) < 30 and "네이버" not in name:
                    return name
            m2 = re.search(r'\"stockName\"\s*:\s*\"([^\"]+)\"', r.text)
            if m2:
                return m2.group(1).strip()
    except:
        pass
    return fallback

def get_price_df(code):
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
    if len(df) < 35:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-2]
    close = float(last["close"])
    open_p = float(last["open"])
    high = float(last["high"])
    low = float(last["low"])
    vol = float(last["volume"]) if not pd.isna(last["volume"]) else 0
    prev_close = float(prev["close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close != 0 else 0
    avg_vol20 = df["volume"].iloc[-21:-1].mean() if len(df) >= 22 else 0
    vol_ratio = round(vol / avg_vol20, 2) if avg_vol20 and avg_vol20 > 0 else 0

    try:
        box = df.iloc[-31:-1]
        box_high = box["high"].max()
        box_low = box["low"].min()
        box_range = (box_high - box_low) / box_low * 100 if box_low else 999
        is_long = (close - open_p) / close * 100 >= 3 and close >= high - (high - low) * 0.2
        if box_range <= 15 and prev_close <= box_high and close > box_high and vol_ratio >= 2 and is_long and change_rate >= 3:
            return {"pattern": "P1", "score": SCORE_MAP["P1"], "reason": f"30일 박스 {box_range:.1f}% 횡보 후 거래량 {vol_ratio}배 장대양봉 돌파", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass
    try:
        high60 = df["high"].iloc[-61:-21].max() if len(df) >= 61 else None
        if high60:
            mid = df.iloc[-21:-1]
            broke = (mid["close"] > high60).any()
            if broke:
                after_low = df["low"].iloc[-10:].min()
                if after_low >= high60 * 0.97 and change_rate >= 1 and close > prev_close and close > high60 and prev_close <= high60 * 1.02:
                    return {"pattern": "P2", "score": SCORE_MAP["P2"], "reason": f"전고점 {int(high60)}원 돌파 후 눌림 지지, 오늘 재상승", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass
    try:
        # P3: 쌍바닥 7조건 100점 만점
        # 1번 20점 + 2번 10점 + 3번 10점 + 4번 20점 + 5번 10점 + 6번 15점 + 7번 15점 = 100점
        # 돌파 당일은 7번을 아직 모르니까 최대 85점, 다음날 확인되면 100점
        window = df.iloc[-61:]
        window_vals = window["low"].values
        low1_rel = int(np.argmin(window_vals))
        if low1_rel < len(window_vals) - 22:
            after_vals = window_vals[low1_rel+1:]
            low2_rel = int(np.argmin(after_vals)) + low1_rel + 1
            gap = low2_rel - low1_rel
            if gap >= 20:
                low1 = float(window_vals[low1_rel])
                low2 = float(window_vals[low2_rel])
                mid_high = float(window["high"].values[low1_rel:low2_rel+1].max())
                # 1번 하락추세: 첫 바닥 찍을 때 60 > 20 > 10
                low1_idx = len(df) - 61 + low1_rel
                cond1 = False
                if low1_idx >= 59:
                    ma10_low = float(df["close"].iloc[low1_idx-9:low1_idx+1].mean())
                    ma20_low = float(df["close"].iloc[low1_idx-19:low1_idx+1].mean())
                    ma60_low = float(df["close"].iloc[low1_idx-59:low1_idx+1].mean())
                    cond1 = ma60_low > ma20_low > ma10_low
                cond2 = gap >= 20
                cond3 = low2 > low1 * 1.01
                if cond1 and cond2 and cond3:
                    # B: 돌파 어제 + 오늘 확인 = 100점
                    close_2ago = float(df.iloc[-3]["close"])
                    close_yesterday = float(df.iloc[-2]["close"])
                    close_today = float(df.iloc[-1]["close"])
                    vol_yesterday = float(df.iloc[-2]["volume"]) if not pd.isna(df.iloc[-2]["volume"]) else 0
                    avg_vol20_before = df["volume"].iloc[-23:-3].mean() if len(df) >= 24 else 0
                    breakout_vol_ratio = round(vol_yesterday / avg_vol20_before, 2) if avg_vol20_before and avg_vol20_before > 0 else 0
                    breakout_change = (close_yesterday - close_2ago) / close_2ago * 100 if close_2ago != 0 else 0
                    cond4_yest = close_2ago <= mid_high and close_yesterday > mid_high
                    cond5_yest = breakout_change >= 3
                    cond6_yest = breakout_vol_ratio >= 1.5
                    cond7 = close_today > mid_high
                    if cond4_yest and cond5_yest and cond6_yest and cond7:
                        return {"pattern": "P3", "score": 100, "reason": f"쌍바닥 100점, 돌파+다음날 확인 완료, 간격 {gap}일, 돌파 +{breakout_change:.1f}%, 거래량 {breakout_vol_ratio}배", "change_rate": round(breakout_change, 2), "vol_ratio": breakout_vol_ratio, "close": int(close_today)}
                    # A: 돌파 오늘 = 85점, 내일 확인 필요
                    cond4_today = prev_close <= mid_high and close > mid_high
                    cond5_today = change_rate >= 3
                    cond6_today = vol_ratio >= 1.5
                    if cond4_today and cond5_today and cond6_today:
                        return {"pattern": "P3", "score": 85, "reason": f"쌍바닥 85점, 돌파 당일, 내일 확인 필요, 간격 {gap}일, 돌파 +{change_rate:.1f}%, 거래량 {vol_ratio}배", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass
    try:
        closes = df["close"]
        ma20 = closes.rolling(20).mean()
        std20 = closes.rolling(20).std()
        upper = ma20 + std20 * 2
        lower = ma20 - std20 * 2
        band_width = (upper - lower) / ma20 * 100
        recent_narrow = (band_width.iloc[-4:-1] < 8).any()
        inside_count = (closes.iloc[-4:-1] <= upper.iloc[-4:-1]).sum()
        if recent_narrow and inside_count >= 2 and prev_close <= float(upper.iloc[-1]) and close > float(upper.iloc[-1]) and close > open_p and close >= high - (high - low) * 0.3 and vol_ratio >= 1.5 and change_rate >= 2:
            return {"pattern": "P4", "score": SCORE_MAP["P4"], "reason": f"볼린저 밴드 축소 후 오늘 상단 돌파, 거래량 {vol_ratio}배", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass
    if is_kospi200:
        try:
            closes = df["close"]
            ma20 = closes.rolling(20).mean()
            env_low = ma20 * 0.90
            rsi14 = rsi(closes, 14)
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
    kospi200_set = get_kospi200_set(tickers)
    today = datetime.datetime.now(KST).date()
    base_date = today
    while base_date.weekday() >= 5:
        base_date -= datetime.timedelta(days=1)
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
            except:
                pass
    stocks = sorted(stocks, key=lambda x: x["score"], reverse=True)
    for s in stocks:
        ko = get_korean_name(s["code"], s["name"])
        print(f"이름 변환 {s['code']} {s['name']} -> {ko}")
        s["name"] = ko
    counts = {p: sum(1 for s in stocks if s["pattern"] == p) for p in ["P1","P2","P3","P4","P5"]}
    print(f"완료: {base_str} {len(stocks)}개, {counts}")
    result = {"date": base_str, "count": len(stocks), "stocks": stocks}
    with open(os.path.join(DATA_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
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
