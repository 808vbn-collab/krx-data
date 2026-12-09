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

COMMON_TODAY_VALUE_MIN = 500_000_000
COMMON_TODAY_VOLUME_MIN = 30000
COMMON_AVG20_VOLUME_MIN = 30000
COMMON_AVG20_VALUE_MIN = 500_000_000
COMMON_MARCAP_MIN = 50_000_000_000

BATCH_SIZE = 150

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
    if d.weekday() == 5:
        d = d - datetime.timedelta(days=1)
    elif d.weekday() == 6:
        d = d - datetime.timedelta(days=2)
    return d.strftime("%Y-%m-%d")

def has_hangul(s):
    return any("\uac00" <= c <= "\ud7a3" for c in (s or ""))

def is_valid_code(code):
    if not code:
        return False
    code = str(code).strip().zfill(6)
    if code == "000000":
        return False
    if len(code) != 6:
        return False
    if not code.isdigit():
        return False
    return True

def normalize_market(m):
    s = str(m).upper() if m is not None else ""
    if "KOSDAQ" in s or "코스닥" in s or "KQ" in s:
        return "KOSDAQ"
    if "KONEX" in s or "코넥스" in s:
        return "KONEX"
    if "KOSPI" in s or "유가" in s or "STOCK" in s:
        return "KOSPI"
    return "KOSPI"

def yahoo_suffix(code, market):
    m = normalize_market(market)
    if m == "KOSDAQ":
        return ".KQ"
    if m == "KONEX":
        return ".KQ"
    return ".KS"

def _to_float(v):
    try:
        if pd.isna(v):
            return 0.0
        if isinstance(v, str):
            v = v.replace(",", "").strip()
            if v == "" or v == "-":
                return 0.0
        return float(v)
    except:
        return 0.0

def _parse_fdr_df(df):
    out = []
    if df is None or len(df) == 0:
        return out
    cols = list(df.columns)
    code_col = None
    for c in ["Code", "Symbol", "종목코드", "code"]:
        if c in cols:
            code_col = c
            break
    name_col = None
    for c in ["Name", "종목명", "회사명", "name"]:
        if c in cols:
            name_col = c
            break
    market_col = None
    for c in ["Market", "시장구분", "시장", "market", "MarketType"]:
        if c in cols:
            market_col = c
            break
    if code_col is None or name_col is None:
        print(f"fdr 컬럼을 못 찾았어: {cols}")
        return out
    marcap_col = "Marcap" if "Marcap" in cols else None
    stocks_col = "Stocks" if "Stocks" in cols else None
    close_col = "Close" if "Close" in cols else None
    for _, r in df.iterrows():
        raw = r.get(code_col, "")
        if pd.isna(raw):
            continue
        try:
            code = str(int(float(raw))).zfill(6) if str(raw).strip() != "" else ""
        except:
            code = str(raw).strip().zfill(6)
        if not is_valid_code(code):
            continue
        name = str(r.get(name_col, "")).strip()
        if not name or name == "nan":
            continue
        if "스팩" in name or "ETF" in name or "ETN" in name:
            continue
        market_raw = r.get(market_col, "KOSPI") if market_col else "KOSPI"
        market = normalize_market(market_raw)
        marcap = 0
        if stocks_col and close_col:
            stocks = _to_float(r.get(stocks_col, 0))
            close_v = _to_float(r.get(close_col, 0))
            if stocks > 0 and close_v > 0:
                marcap = int(stocks * close_v)
        if marcap == 0 and marcap_col:
            mc = _to_float(r.get(marcap_col, 0))
            if mc > 0:
                if mc < 1000000000:
                    marcap = int(mc * 100000000)
                else:
                    marcap = int(mc)
        out.append({"code": code, "name": name, "market": market, "marcap_fdr": marcap})
    return out

def _fetch_kind_market(market_type, market_name):
    url = f"https://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13&marketType={market_type}"
    try:
        dfs = pd.read_html(url, header=0)
        if not dfs:
            return []
        df = dfs[0]
        df.columns = [str(c).strip() for c in df.columns]
        out = []
        code_col = None
        name_col = None
        for c in df.columns:
            if "종목코드" in c or "코드" in c:
                code_col = c
            if "회사명" in c or "종목명" in c:
                name_col = c
        if code_col is None or name_col is None:
            return []
        for _, r in df.iterrows():
            raw = r.get(code_col, "")
            if pd.isna(raw):
                continue
            try:
                code = str(int(float(raw))).zfill(6)
            except:
                code = str(raw).strip().zfill(6)
            if not is_valid_code(code):
                continue
            name = str(r.get(name_col, "")).strip()
            if not name or name == "nan":
                continue
            out.append({"code": code, "name": name, "market": market_name, "marcap_fdr": 0})
        print(f"KIND {market_name}: {len(out)}개")
        return out
    except Exception as e:
        print(f"KIND {market_name} 실패: {e}")
        return []

def get_krx_list():
    if fdr is not None:
        try:
            df = fdr.StockListing("KRX")
            print(f"fdr KRX rows: {len(df)}, cols: {list(df.columns)}")
            out = _parse_fdr_df(df)
            print(f"fdr KRX 파싱 후: {len(out)}개")
            if len(out) > 1000:
                seen = set()
                uniq = []
                for x in out:
                    if x["code"] in seen:
                        continue
                    seen.add(x["code"])
                    uniq.append(x)
                return uniq
        except Exception as e:
            print(f"fdr KRX 실패: {e}")
        try:
            combined = []
            for mkt in ["KOSPI", "KOSDAQ", "KONEX"]:
                try:
                    df2 = fdr.StockListing(mkt)
                    part = _parse_fdr_df(df2)
                    print(f"fdr {mkt}: {len(part)}개")
                    combined.extend(part)
                except Exception as e2:
                    print(f"fdr {mkt} 실패: {e2}")
            if len(combined) > 1000:
                seen = set()
                uniq = []
                for x in combined:
                    if x["code"] in seen:
                        continue
                    seen.add(x["code"])
                    uniq.append(x)
                return uniq
        except Exception as e:
            print(f"fdr 분리 실패: {e}")
    print("KIND 직접 다운로드로 넘어갈게")
    all_out = []
    all_out.extend(_fetch_kind_market("stockMkt", "KOSPI"))
    all_out.extend(_fetch_kind_market("kosdaqMkt", "KOSDAQ"))
    all_out.extend(_fetch_kind_market("konexMkt", "KONEX"))
    seen = set()
    uniq = []
    for x in all_out:
        if x["code"] in seen:
            continue
        seen.add(x["code"])
        uniq.append(x)
    print(f"KIND 합계: {len(uniq)}개")
    return uniq

def get_kospi200_set():
    try:
        if fdr is not None:
            df = fdr.StockListing("KOSPI200")
            codes = set()
            for v in df["Symbol"].tolist():
                try:
                    c = str(int(v)).zfill(6)
                except:
                    c = str(v).strip().zfill(6)
                if is_valid_code(c):
                    codes.add(c)
            if len(codes) > 100:
                return codes
    except:
        pass
    return set()

def fetch_market_caps_batch(codes_suffix_list):
    result = {}
    codes_suffix_list = [(c, s) for c, s in codes_suffix_list if is_valid_code(c)]
    for i in range(0, len(codes_suffix_list), BATCH_SIZE):
        chunk = codes_suffix_list[i:i+BATCH_SIZE]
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
    out = {}
    for code in codes:
        if not is_valid_code(code):
            continue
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
    hist = load_price_history()
    if len(hist) > 0 and target_date in set(hist["date"].astype(str).tolist()):
        return hist
    all_rows = []
    codes = [x["code"] for x in krx_list if is_valid_code(x["code"])]
    code_to_market = {x["code"]: x["market"] for x in krx_list}
    for i in range(0, len(codes), BATCH_SIZE):
        chunk = codes[i:i+BATCH_SIZE]
        syms = [f"{c}{yahoo_suffix(c, code_to_market.get(c, ''))}" for c in chunk]
        try:
            data = yf.download(syms, period="5d", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            if data is None or len(data) == 0:
                continue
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
                    if len(sub) == 0:
                        continue
                    last = sub.tail(1)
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
        time.sleep(0.2)
    if all_rows:
        new_df = pd.DataFrame(all_rows)
        if len(hist) == 0:
            hist = new_df
        else:
            hist = pd.concat([hist, new_df], ignore_index=True)
        hist.to_csv(PRICE_HISTORY_PATH, index=False)
    return hist

def fetch_120d_history(krx_list):
    out = {}
    codes = [x["code"] for x in krx_list if is_valid_code(x["code"])]
    code_to_market = {x["code"]: x["market"] for x in krx_list}
    total_batches = (len(codes) + BATCH_SIZE - 1) // BATCH_SIZE
    for bi in range(total_batches):
        i = bi * BATCH_SIZE
        chunk = codes[i:i+BATCH_SIZE]
        syms = [f"{c}{yahoo_suffix(c, code_to_market.get(c, ''))}" for c in chunk]
        print(f"히스토리 {bi+1}/{total_batches} 받는 중, 150개씩, 지금까지 {len(out)}개")
        try:
            data = yf.download(syms, period="120d", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            if data is None or len(data) == 0:
                continue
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
        time.sleep(0.2)
    return out

def check_common_conditions(df, close, volume, market_cap):
    today_value = close * volume
    if today_value < COMMON_TODAY_VALUE_MIN:
        return False, "당일 거래대금"
    if volume < COMMON_TODAY_VOLUME_MIN:
        return False, "당일 거래량"
    if len(df) < 20:
        return False, "20일 데이터 부족"
    last20 = df.tail(20)
    avg20_vol = float(last20["Volume"].mean())
    avg20_val = float((last20["Close"] * last20["Volume"]).mean())
    if avg20_vol < COMMON_AVG20_VOLUME_MIN:
        return False, "20일 평균 거래량"
    if avg20_val < COMMON_AVG20_VALUE_MIN:
        return False, "20일 평균 거래대금"
    if market_cap < COMMON_MARCAP_MIN:
        return False, "시가총액"
    return True, "공통 통과"

def calc_score_base(volume_ratio, change_rate):
    vol_score = min(25.0, max(0.0, (volume_ratio - 1.0) * 8.0))
    chg_score = min(20.0, max(0.0, change_rate * 2.0))
    return 40 + vol_score + chg_score

def check_p1(df):
    if len(df) < 31:
        return None
    today = df.iloc[-1]
    prev30 = df.iloc[-31:-1]
    close = float(today["Close"])
    open_p = float(today["Open"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    box_high = float(prev30["High"].max())
    box_low = float(prev30["Low"].min())
    if box_low <= 0:
        return None
    box_range = (box_high - box_low) / box_low * 100
    if box_range > 20:
        return None
    if close <= box_high:
        return None
    if close <= open_p:
        return None
    if change_rate < 3:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    if avg20_vol <= 0:
        return None
    vol_ratio = volume / avg20_vol
    if vol_ratio < 1.8:
        return None
    box_score = min(35.0, max(0.0, (20 - box_range) * 1.75))
    body = (close - open_p) / open_p * 100 if open_p else 0
    body_score = min(35.0, max(0.0, body * 3.5))
    vol_score_p1 = min(30.0, max(0.0, (vol_ratio - 1.8) * 9.375))
    score = int(box_score + body_score + vol_score_p1)
    score = min(100, max(0, score))
    reason = f"30일 박스 {box_range:.1f}% 횡보 후 장대양봉 돌파, 거래량 {vol_ratio:.2f}배 (횡보 {int(box_score)} + 양봉 {int(body_score)} + 거래량 {int(vol_score_p1)})"
    return {"pattern": "P1", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p2(df):
    # P2 네가 정한 3개 규칙 그대로
    # 1. 돌파 후 3~5일 눌림
    # 2. 눌림 때 5일선 터치 또는 10일선 터치 둘 중 하나
    # 3. 10일선 지지 0~3% 안에 들어와야 인정
    # + 눌림 저가 돌파가격 아래로 빠지면 탈락, 2% 봐주기 없음
    # 돌파 25 + 눌림 25(지지 15 + 터치 10) + 재상승 50(거래량 25 + 5일선 15 + 상승 10) = 100
    if len(df) < 37:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    open_p = float(today["Open"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if close <= open_p:
        return None
    closes = df["Close"].astype(float)
    ma5 = closes.rolling(5).mean()
    ma10 = closes.rolling(10).mean()
    ma5_today = float(ma5.iloc[-1])
    if close <= ma5_today:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.5:
        return None
    found = None
    # 돌파일이 4~6일 전이어야 눌림이 3~5일이 돼
    for offset in range(4, 7):
        idx = len(df) - 1 - offset
        if idx < 30:
            continue
        breakout_price = float(df.iloc[idx-30:idx]["High"].max())
        close_break = float(df.iloc[idx]["Close"])
        if close_break <= breakout_price:
            continue
        pull = df.iloc[idx+1:-1]
        # 1. 눌림 3~5일
        if len(pull) < 3 or len(pull) > 5:
            continue
        pull_low = float(pull["Low"].min())
        # 눌림 저가 돌파가격 딱 지켜야 함
        if pull_low < breakout_price:
            continue
        # 눌림 구간에서 5일선 / 10일선 체크
        touched_ma5 = False
        touched_ma10 = False
        min_gap_ma5 = 999
        min_gap_ma10 = 999
        ma10_support_gap = 999
        for j in range(idx+1, len(df)-1):
            low_j = float(df.iloc[j]["Low"])
            ma5_j = float(ma5.iloc[j])
            ma10_j = float(ma10.iloc[j])
            close_j = float(df.iloc[j]["Close"])
            # 5일선 터치: 저가가 5일선에 닿거나 아래
            if low_j <= ma5_j * 1.01 or close_j <= ma5_j:
                touched_ma5 = True
            # 10일선 지지: 저가가 10일선보다 0~3% 위에 있어야 인정
            if ma10_j > 0:
                gap10 = (low_j - ma10_j) / ma10_j * 100
                if 0 <= gap10 <= 3:
                    touched_ma10 = True
                ma10_support_gap = min(ma10_support_gap, abs(gap10) if gap10 >= 0 else 999)
                gap10_abs = abs(low_j - ma10_j) / ma10_j * 100
                min_gap_ma10 = min(min_gap_ma10, gap10_abs)
            if ma5_j > 0:
                gap5 = abs(low_j - ma5_j) / ma5_j * 100
                min_gap_ma5 = min(min_gap_ma5, gap5)
        # 2. 둘 중 하나만 닿아도 통과
        if not (touched_ma5 or touched_ma10):
            continue
        if close <= breakout_price:
            continue
        found = (breakout_price, pull_low, close_break, min_gap_ma5, min_gap_ma10, touched_ma5, touched_ma10)
        break
    if found is None:
        return None
    breakout_price, pull_low, close_break, min_gap_ma5, min_gap_ma10, touched_ma5, touched_ma10 = found
    break_strength = (close_break - breakout_price) / breakout_price * 100 if breakout_price else 0
    if break_strength >= 5:
        break_score = 25
    elif break_strength >= 3:
        break_score = 23
    elif break_strength >= 1:
        break_score = 20
    else:
        break_score = 15
    support_gap = (pull_low - breakout_price) / breakout_price * 100 if breakout_price else 0
    if support_gap >= 4:
        support_score = 15
    elif support_gap >= 2:
        support_score = 13
    elif support_gap >= 0.5:
        support_score = 11
    else:
        support_score = 9
    def touch_score(gap):
        if gap <= 0.5:
            return 5
        elif gap <= 1.0:
            return 4
        elif gap <= 2.0:
            return 3
        elif gap <= 3.0:
            return 2
        else:
            return 1
    # 둘 중 하나만 닿아도 통과지만, 둘 다 닿으면 만점
    if touched_ma5 and touched_ma10:
        touch_score_val = touch_score(min_gap_ma5) + touch_score(min_gap_ma10)
    elif touched_ma5:
        touch_score_val = touch_score(min_gap_ma5) + 2
    else:
        touch_score_val = touch_score(min_gap_ma10) + 2
    if vol_ratio >= 3.0:
        vol_score = 25
    elif vol_ratio >= 2.5:
        vol_score = 23
    elif vol_ratio >= 2.0:
        vol_score = 20
    elif vol_ratio >= 1.8:
        vol_score = 16
    else:
        vol_score = 12
    ma5_gap = (close - ma5_today) / ma5_today * 100 if ma5_today else 0
    if ma5_gap >= 3:
        ma5_score = 15
    elif ma5_gap >= 2:
        ma5_score = 13
    elif ma5_gap >= 1:
        ma5_score = 10
    else:
        ma5_score = 7
    if change_rate >= 5:
        chg_score = 10
    elif change_rate >= 3:
        chg_score = 9
    elif change_rate >= 2:
        chg_score = 7
    elif change_rate >= 1:
        chg_score = 5
    else:
        chg_score = 3
    score = int(break_score + support_score + touch_score_val + vol_score + ma5_score + chg_score)
    score = min(100, max(0, score))
    touch_txt = "5일선+10일선" if (touched_ma5 and touched_ma10) else ("5일선" if touched_ma5 else "10일선")
    reason = f"30일 고점 {int(breakout_price)}원 돌파 후 3~5일 눌림 저가 {int(pull_low)}원 지지, {touch_txt} 터치, 5일선 재돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P2", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p3(df):
    if len(df) < 41:
        return None
    today = df.iloc[-1]
    close = float(today["Close"])
    volume = float(today["Volume"])
    prev_close = float(df.iloc[-2]["Close"])
    change_rate = (close - prev_close) / prev_close * 100 if prev_close else 0
    if change_rate < 1:
        return None
    window = df.iloc[-41:-1].copy()
    low1_idx = window.iloc[:20]["Low"].idxmin()
    low1 = float(window.loc[low1_idx, "Low"])
    low2_idx = window.iloc[20:]["Low"].idxmin()
    low2 = float(window.loc[low2_idx, "Low"])
    if low1 <= 0 or low2 <= 0:
        return None
    diff = abs(low2 - low1) / low1 * 100
    if diff > 2:
        return None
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
    if close < peak * 1.03:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.5:
        return None
    diff_score = min(20.0, max(0.0, (2 - diff) * 10))
    peak_score = min(30.0, max(0.0, (peak_rate - 15) * 2))
    base = calc_score_base(vol_ratio, change_rate)
    score = int(diff_score + peak_score + base * 0.5)
    score = min(100, max(0, score))
    reason = f"쌍바닥 저점 차이 {diff:.2f}%, 봉우리 {peak_rate:.1f}% 상승 후 목선 3% 돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P3", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p4(df):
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
    std20 = closes.rolling(20).std()
    upper = ma20 + 2 * std20
    lower = ma20 - 2 * std20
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
    upper_today = float(upper.iloc[-1])
    if close < upper_today * 1.01:
        return None
    ma20_today = float(ma20.iloc[-1])
    if close < ma20_today:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.5:
        return None
    width_score = min(35.0, max(0.0, (0.08 - avg_width) * 437.5))
    narrow_score = min(15.0, max(0.0, count_narrow * 1.5))
    base = calc_score_base(vol_ratio, change_rate)
    score = int(width_score + narrow_score + base * 0.5)
    score = min(100, max(0, score))
    reason = f"볼린저 밴드폭 평균 {avg_width:.3f}, 오늘 {today_width:.3f}, 상단 1% 돌파, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P4", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def check_p5(df, is_kospi200):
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
    touched = False
    for i in range(-4, -1):
        low_i = float(df.iloc[i]["Low"])
        if low_i <= lower_env * 1.02:
            touched = True
            break
    if not touched:
        if float(today["Low"]) > lower_env * 1.02:
            return None
    if close < lower_env:
        return None
    avg20_vol = float(df.iloc[-21:-1]["Volume"].mean())
    vol_ratio = volume / avg20_vol if avg20_vol else 0
    if vol_ratio < 1.0:
        return None
    base = calc_score_base(vol_ratio, change_rate)
    touch_gap = abs(float(df.iloc[-2]["Low"]) - lower_env) / lower_env * 100 if lower_env else 0
    touch_score = max(0.0, 15 - touch_gap * 2)
    score = int(base + touch_score)
    score = min(100, max(0, score))
    reason = f"KOSPI200 엔벨로프 하단 {int(lower_env)}원 터치 후 반전 양봉, 거래량 {vol_ratio:.2f}배"
    return {"pattern": "P5", "score": score, "reason": reason, "volume_ratio": round(vol_ratio, 2), "change_rate": round(change_rate, 2)}

def main():
    target_date = get_target_date()
    print(f"기준일: {target_date}")
    krx_list = get_krx_list()
    print(f"전체 종목: {len(krx_list)}개, 000000 제외 완료")
    kospi200 = get_kospi200_set()
    print(f"KOSPI200 공식 목록: {len(kospi200)}개")
    update_price_history(krx_list, target_date)
    hist_map = fetch_120d_history(krx_list)
    print(f"히스토리 확보: {len(hist_map)}개")
    if len(hist_map) < 1000:
        print("히스토리가 너무 적어. 야후가 막았을 수 있어. 5분 뒤 다시 돌려봐.")
    marcap_map = {x["code"]: x.get("marcap_fdr", 0) for x in krx_list}
    need_yahoo = [x for x in krx_list if marcap_map.get(x["code"], 0) == 0]
    print(f"fdr 시총 0인 종목: {len(need_yahoo)}개, 야후로 보충 중")
    if need_yahoo:
        codes_suffix = [(x["code"], f"{x['code']}{yahoo_suffix(x['code'], x['market'])}") for x in need_yahoo]
        yahoo_map = fetch_market_caps_batch(codes_suffix)
        for code, cap in yahoo_map.items():
            if cap > 0:
                marcap_map[code] = cap
    print("시가총액 확보 완료")
    if len(kospi200) < 100:
        kospi_codes = [x["code"] for x in krx_list if x["market"] == "KOSPI"]
        kospi_codes_sorted = sorted(kospi_codes, key=lambda c: marcap_map.get(c, 0), reverse=True)[:200]
        kospi200 = set(kospi_codes_sorted)
        print(f"KOSPI200 대체: 시총 상위 200개 KOSPI로 잡았어, {len(kospi200)}개")
    results = []
    excluded_common = 0
    fail_reasons = {}
    fail_examples = []
    pattern_pass = 0
    for item in krx_list:
        code = item["code"]
        name = item["name"]
        df = hist_map.get(code)
        if df is None or len(df) < 30:
            continue
        today = df.iloc[-1]
        close = float(today["Close"])
        volume = float(today["Volume"])
        found = None
        for fn in [check_p1, check_p2, check_p3, check_p4]:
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
        pattern_pass += 1
        marcap = marcap_map.get(code, 0)
        ok, why = check_common_conditions(df, close, volume, marcap)
        if not ok:
            excluded_common += 1
            fail_reasons[why] = fail_reasons.get(why, 0) + 1
            if len(fail_examples) < 5:
                last20 = df.tail(20)
                avg20_vol = float(last20["Volume"].mean())
                avg20_val = float((last20["Close"] * last20["Volume"]).mean())
                fail_examples.append(f"{name} ({code}) {found['pattern']} 탈락:{why} 오늘대금 {int(close*volume/100000000)}억 오늘량 {int(volume)}주 20일량 {int(avg20_vol)}주 20일대금 {int(avg20_val/100000000)}억 시총 {int(marcap/100000000)}억")
            continue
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
    print(f"패턴 통과: {pattern_pass}개")
    print(f"공통 탈락 사유: {fail_reasons}")
    for ex in fail_examples:
        print(f"탈락 예시: {ex}")
    results = sorted(results, key=lambda x: x["score"], reverse=True)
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
