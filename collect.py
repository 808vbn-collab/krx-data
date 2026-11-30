# collect.py - 실패 안 나게 방어코드 넣은 최종 수정본
# 1) KOSPI200 리스트가 없어도 멈추지 않음
# 2) 시가총액이 없어도 멈추지 않음
# 3) 휴장일이면 빈 파일 안 만들고 스킵이라고 찍음
import json, os, datetime, traceback
import pandas as pd
from pykrx import stock

TODAY = datetime.date.today().strftime("%Y-%m-%d")
YYYYMMDD = TODAY.replace("-", "")
os.makedirs("data", exist_ok=True)

def safe_int(x, default=0):
    try:
        if pd.isna(x):
            return default
        return int(float(x))
    except Exception:
        return default

def safe_float(x, default=0.0):
    try:
        if pd.isna(x):
            return default
        return float(x)
    except Exception:
        return default

def get_kospi200_set():
    # 방법 1: pykrx index ticker
    try:
        # pykrx 버전에 따라 함수 이름이 다름, 있는 거부터 시도
        if hasattr(stock, "get_index_ticker_list"):
            lst = stock.get_index_ticker_list("1028")
            print(f"KOSPI200 via get_index_ticker_list: {len(lst)}")
            return set(str(c).zfill(6) for c in lst)
    except Exception as e:
        print("KOSPI200 방법1 실패", e)
    try:
        if hasattr(stock, "get_index_portfolio_deposit_file"):
            df = stock.get_index_portfolio_deposit_file("1028")
            print(f"KOSPI200 via deposit file: {len(df)}")
            return set(str(c).zfill(6) for c in df.index.tolist())
    except Exception as e:
        print("KOSPI200 방법2 실패", e)
    # 방법 3: market="KOSPI200" 시도 (안 되는 버전 많음)
    try:
        lst = stock.get_market_ticker_list(market="KOSPI200")
        print(f"KOSPI200 via market: {len(lst)}")
        return set(str(c).zfill(6) for c in lst)
    except Exception as e:
        print("KOSPI200 방법3 실패 - 빈칸으로 진행, 패턴4는 앱에서 나중에 채움", e)
    return set()

def get_stocks(date_yyyymmdd):
    print(f"수집 시작 {date_yyyymmdd}")
    # KOSPI / KOSDAQ 따로 가져오면 ALL이 안 되는 버전에서도 됨
    frames = []
    for market in ["KOSPI", "KOSDAQ"]:
        try:
            df = stock.get_market_ohlcv_by_date(date_yyyymmdd, date_yyyymmdd, market)
            df = df.reset_index()
            df["__market"] = market
            print(f"{market} OHLCV {len(df)}개")
            frames.append(df)
        except Exception as e:
            print(f"{market} OHLCV 실패", e)
            traceback.print_exc()
    if not frames:
        # 마지막 수단: ALL로 한 번 더
        try:
            df = stock.get_market_ohlcv_by_date(date_yyyymmdd, date_yyyymmdd, "ALL")
            df = df.reset_index()
            df["__market"] = ""
            frames.append(df)
            print(f"ALL OHLCV {len(df)}개")
        except Exception as e:
            print("ALL OHLCV도 실패", e)
            traceback.print_exc()
            return []
    ohlcv = pd.concat(frames, ignore_index=True)
    print(f"OHLCV 합계 {len(ohlcv)}개, 컬럼 {list(ohlcv.columns)}")

    # 시가총액 / 상장주식수
    cap_map = {}
    for market in ["KOSPI", "KOSDAQ"]:
        try:
            cap = stock.get_market_cap_by_date(date_yyyymmdd, date_yyyymmdd, market)
            cap = cap.reset_index()
            print(f"{market} CAP {len(cap)}개, 컬럼 {list(cap.columns)}")
            for _, r in cap.iterrows():
                code = str(r.iloc[0]).zfill(6)
                # 컬럼 이름이 버전마다 달라서 위치가 아니라 이름으로 찾기
                cap_map[code] = {
                    "market_cap": safe_int(r["시가총액"]) if "시가총액" in cap.columns else 0,
                    "shares": safe_int(r["상장주식수"]) if "상장주식수" in cap.columns else 0,
                }
        except Exception as e:
            print(f"{market} CAP 실패 - 0으로 진행", e)

    kospi200_set = get_kospi200_set()
    kospi_set = set()
    try:
        kospi_set = set(stock.get_market_ticker_list(market="KOSPI"))
    except Exception:
        pass

    rows = []
    for _, r in ohlcv.iterrows():
        # 첫 컬럼이 티커
        code = str(r.iloc[0]).zfill(6)
        try:
            name = stock.get_market_ticker_name(code)
        except Exception:
            name = code
        market = r["__market"] if "__market" in r and r["__market"] else ("KOSPI" if code in kospi_set else "KOSDAQ")
        c = cap_map.get(code, {"market_cap": 0, "shares": 0})
        rows.append({
            "code": code, "name": name, "market": market,
            "is_kospi200": code in kospi200_set,
            "open": safe_int(r["시가"]) if "시가" in r else 0,
            "high": safe_int(r["고가"]) if "고가" in r else 0,
            "low": safe_int(r["저가"]) if "저가" in r else 0,
            "close": safe_int(r["종가"]) if "종가" in r else 0,
            "volume": safe_int(r["거래량"]) if "거래량" in r else 0,
            "amount": safe_int(r["거래대금"]) if "거래대금" in r else 0,
            "change_rate": safe_float(r["등락률"]) if "등락률" in r else 0.0,
            "market_cap": c["market_cap"], "shares": c["shares"],
            "division": "",
        })
    return rows

def get_index(date_yyyymmdd):
    out = {}
    for name, code in [("KOSPI", "1001"), ("KOSDAQ", "2001"), ("KOSPI200", "1028")]:
        try:
            df = stock.get_index_ohlcv_by_date(date_yyyymmdd, date_yyyymmdd, code)
            if len(df) == 0:
                continue
            r = df.iloc[0]
            out[name] = {
                "open": safe_float(r["시가"]), "high": safe_float(r["고가"]),
                "low": safe_float(r["저가"]), "close": safe_float(r["종가"]),
                "volume": safe_int(r["거래량"]) if "거래량" in r else 0,
                "change_rate": safe_float(r["등락률"]) if "등락률" in r else 0.0,
            }
        except Exception as e:
            print(name, "지수 실패", e)
    return out

def main():
    try:
        stocks = get_stocks(YYYYMMDD)
    except Exception as e:
        print("get_stocks 전체 실패", e)
        traceback.print_exc()
        stocks = []
    if not stocks:
        print(f"{TODAY} 휴장일이거나 데이터 없음, 스킵")
        return
    index = get_index(YYYYMMDD)
    with open(f"data/{TODAY}.json", "w", encoding="utf-8") as f:
        json.dump({"date": TODAY, "count": len(stocks), "rows": stocks}, f, ensure_ascii=False)
    with open(f"data/index_{TODAY}.json", "w", encoding="utf-8") as f:
        json.dump({"date": TODAY, "index": index}, f, ensure_ascii=False)
    for path, val in [("data/manifest.json", TODAY), ("data/index_manifest.json", TODAY)]:
        m = []
        if os.path.exists(path):
            try:
                m = json.load(open(path, encoding="utf-8"))
            except Exception:
                m = []
        if val not in m:
            m.append(val)
        m = sorted(m)[-200:]
        json.dump(m, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"saved {TODAY}: stocks {len(stocks)}, index {list(index.keys())}")

if __name__ == "__main__":
    main()
