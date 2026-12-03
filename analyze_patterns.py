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

SCORE_MAP = {"P1": 72, "P2": 78, "P3": 74, "P4": 76, "P5": 70}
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
                            tickers.append({"code": code, "name": name, "market": market})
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
                    if len(code) == 6 and code.isdigit() and code not in seen:
                        seen.add(code)
                        tickers.append({"code": code, "name": str(name), "market": exch})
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
                tickers.append({"code": str(code), "name": str(name), "market": mkt})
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
            tickers.append({"code": code, "name": name, "market": str(row.get('Market', ''))})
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

def get_kospi200_set():
    s = set()
    # 방법 1: 야후 스크리너로 KOSPI200 지수에 속한 종목만 달라고 해
    try:
        sess = requests.Session()
        sess.headers.update({"User-Agent": "Mozilla/5.0"})
        sess.get("https://fc.yahoo.com", timeout=10)
        crumb_resp = sess.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        crumb = crumb_resp.text.strip() if crumb_resp.status_code == 200 else ""
        headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Accept": "application/json"}
        # 야후 지수 필터: index가 ^KS200인 종목
        for idx_code in ["^KS200", "KS200"]:
            offset = 0
            while offset < 500:
                payload = {"size": 250, "offset": offset, "sortField": "ticker", "sortType": "ASC", "quoteType": "EQUITY", "query": {"operator": "eq", "operands": ["index", idx_code]}}
                url = "https://query1.finance.yahoo.com/v1/finance/screener"
                if crumb:
                    url += f"?crumb={crumb}"
                r = sess.post(url, json=payload, headers=headers, timeout=15)
                print(f"KOSPI200 야후 {idx_code} 상태 {r.status_code}")
                if r.status_code != 200:
                    break
                j = r.json()
                res = j.get("finance", {}).get("result", [])
                if not res:
                    break
                quotes = res[0].get("quotes", [])
                total = res[0].get("total", 0)
                print(f"KOSPI200 야후 {idx_code} 전체 {total}개, 이번 {len(quotes)}개")
                if not quotes:
                    break
                for q in quotes:
                    sym = q.get("symbol", "")
                    code = sym.split(".")[0] if "." in sym else sym
                    if len(code) == 6 and code.isdigit():
                        s.add(code)
                offset += len(quotes)
                if offset >= total:
                    break
            if len(s) > 100:
                print(f"KOSPI200 야후 성공: {len(s)}개")
                return s
    except Exception as e:
        print(f"KOSPI200 야후 실패: {e}")
    # 방법 2: 네이버 KOSPI200 페이지 긁어오기 - itemCode 6자리만 뽑아
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        for url in [
            "https://finance.naver.com/sise/sise_index.naver?code=KPI200",
            "https://finance.naver.com/sise/entry.naver?code=KPI200",
        ]:
            r = requests.get(url, headers=headers, timeout=10)
            print(f"KOSPI200 네이버 페이지 {url} 상태 {r.status_code}")
            if r.status_code == 200:
                codes = re.findall(r'code=(\d{6})', r.text)
                # 중복 제거, 6자리 종목코드만
                uniq = set(codes)
                # KPI200 자체 코드 1028 같은 건 빼고, 200개 근처면 성공
                uniq.discard("KPI200")
                if len(uniq) > 100:
                    s.update(uniq)
                    print(f"KOSPI200 네이버 페이지 성공: {len(s)}개")
                    return s
    except Exception as e:
        print(f"KOSPI200 네이버 페이지 실패: {e}")
    # 방법 3: KRX 공식
    try:
        today = datetime.datetime.now(KST).date()
        trd = today
        while trd.weekday() >= 5:
            trd -= datetime.timedelta(days=1)
        trd_str = trd.strftime("%Y%m%d")
        url = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/"}
        for bld, extra in [
            ("DBMS/MDC/STAT/standard/MDCSTAT00601", {"idxCd": "1028"}),
        ]:
            data = {"bld": bld, "locale": "ko_KR", "trdDd": trd_str, "share": "1", "money": "1", "csvxls_isNo": "false"}
            data.update(extra)
            r = requests.post(url, data=data, headers=headers, timeout=15)
            print(f"KOSPI200 KRX 시도 상태 {r.status_code}")
            if r.status_code == 200:
                try:
                    j = r.json()
                    out = j.get("output", [])
                    for it in out:
                        code = it.get("ISU_CD") or it.get("code")
                        if code and len(str(code)) == 6:
                            s.add(str(code).zfill(6))
                    if len(s) > 100:
                        print(f"KOSPI200 KRX: {len(s)}개")
                        return s
                except:
                    pass
    except Exception as e:
        print(f"KOSPI200 KRX 실패: {e}")
    # 방법 4: 모바일 네이버
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        for page in [1, 2]:
            url = f"https://m.stock.naver.com/api/index/KPI200/constituents?format=json&page={page}&pageSize=200"
            r = requests.get(url, headers=headers, timeout=10)
            print(f"KOSPI200 모바일 page {page} 상태 {r.status_code} 내용 {r.text[:100]}")
            if r.status_code != 200:
                break
            j = r.json()
            # 구조가 여러 가지라서 다 뒤져봐
            stocks = []
            if isinstance(j, dict):
                stocks = j.get("stocks", []) or j.get("result", {}).get("stocks", []) or j.get("items", []) or j.get("result", {}).get("items", [])
                if not stocks and "result" in j and isinstance(j["result"], list):
                    stocks = j["result"]
            for it in stocks:
                if isinstance(it, dict):
                    code = it.get("itemCode") or it.get("code") or it.get("cd") or it.get("stockCode")
                    if code:
                        s.add(str(code).zfill(6))
            if len(stocks) < 200:
                break
        print(f"KOSPI200 모바일: {len(s)}개")
    except Exception as e:
        print(f"KOSPI200 모바일 실패: {e}")
    if len(s) == 0 and HAS_FDR:
        try:
            df = fdr.StockListing('KOSPI200')
            for _, row in df.iterrows():
                s.add(str(row['Code']).zfill(6))
            print(f"KOSPI200 FDR: {len(s)}개")
        except:
            pass
    print(f"KOSPI200 최종: {len(s)}개")
    return s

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
        window = df.iloc[-61:]
        window_vals = window["low"].values
        low1_rel = int(np.argmin(window_vals))
        if low1_rel < len(window_vals) - 10:
            after_vals = window_vals[low1_rel+1:]
            low2_rel = int(np.argmin(after_vals)) + low1_rel + 1
            if low2_rel - low1_rel >= 10:
                low1 = float(window_vals[low1_rel])
                low2 = float(window_vals[low2_rel])
                mid_high = float(window["high"].values[low1_rel:low2_rel+1].max())
                if low2 > low1 * 1.01 and prev_close <= mid_high and close > mid_high and change_rate >= 2 and vol_ratio >= 1.2:
                    return {"pattern": "P3", "score": SCORE_MAP["P3"], "reason": f"쌍바닥 형성, 두번째 바닥이 더 높고 오늘 중간고점 돌파", "change_rate": round(change_rate, 2), "vol_ratio": vol_ratio, "close": int(close)}
    except:
        pass
    # P4 고쳤어: 어제는 밴드 안에 있어야 하고, 오늘 처음 뚫어야 하고, 거래량 1.5배 + 상승률 2% 이상이어야 해
    try:
        closes = df["close"]
        ma20 = closes.rolling(20).mean()
        std20 = closes.rolling(20).std()
        upper = ma20 + std20 * 2
        lower = ma20 - std20 * 2
        band_width = (upper - lower) / ma20 * 100
        # 최근 3일 안에 밴드가 좁았던 적이 있고 (8% 이하로 더 빡세게)
        recent_narrow = (band_width.iloc[-4:-1] < 8).any()
        # 어제까지 3일 중 2일 이상은 밴드 안에 있었어야 해 (이미 위에 있던 거 제외)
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
    kospi200_set = get_kospi200_set()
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
