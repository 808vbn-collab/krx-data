# collect.py - 디버그용 최종
import json, os, datetime, traceback, sys
TODAY = datetime.date.today().strftime("%Y-%m-%d")
YYYYMMDD = TODAY.replace("-", "")
os.makedirs("data", exist_ok=True)
logs = []
def log(m):
    print(m, flush=True)
    logs.append(str(m))
def save_log():
    try:
        open("data/debug_log.txt","w",encoding="utf-8").write("\n".join(logs))
    except Exception as e:
        print("log save fail", e)
try:
    log(f"START {TODAY} / {YYYYMMDD}")
    log("1) pandas import")
    import pandas as pd
    log("1) OK pandas")
    log("2) pykrx import")
    from pykrx import stock
    log("2) OK pykrx")
    log(f"3) OHLCV KOSPI {YYYYMMDD}")
    df = stock.get_market_ohlcv_by_date(YYYYMMDD, YYYYMMDD, "KOSPI")
    log(f"3) OK {len(df)} rows cols={list(df.columns)}")
    log(f"4) CAP KOSPI")
    cap = stock.get_market_cap_by_date(YYYYMMDD, YYYYMMDD, "KOSPI")
    log(f"4) OK {len(cap)} rows cols={list(cap.columns)}")
    log(f"5) ticker list KOSPI")
    tickers = stock.get_market_ticker_list(market="KOSPI")
    log(f"5) OK {len(tickers)} tickers")
    log("6) ALL TEST PASSED - real collect would work")
    # 진짜 수집: KOSPI+KOSDAQ 전체
    import pandas as pd
    def safe_int(x, d=0):
        try:
            if pd.isna(x): return d
            return int(float(x))
        except: return d
    def safe_float(x, d=0.0):
        try:
            if pd.isna(x): return d
            return float(x)
        except: return d
    rows=[]
    for market in ["KOSPI","KOSDAQ"]:
        log(f"REAL {market} OHLCV")
        d2 = stock.get_market_ohlcv_by_date(YYYYMMDD, YYYYMMDD, market).reset_index()
        log(f"REAL {market} {len(d2)} rows")
        cap2 = stock.get_market_cap_by_date(YYYYMMDD, YYYYMMDD, market).reset_index()
        cap_map={}
        for _, r in cap2.iterrows():
            code=str(r.iloc[0]).zfill(6)
            cap_map[code]={"mc": safe_int(r["시가총액"]) if "시가총액" in cap2.columns else 0, "sh": safe_int(r["상장주식수"]) if "상장주식수" in cap2.columns else 0}
        for _, r in d2.iterrows():
            code=str(r.iloc[0]).zfill(6)
            try: name=stock.get_market_ticker_name(code)
            except: name=code
            c=cap_map.get(code,{"mc":0,"sh":0})
            rows.append({"code":code,"name":name,"market":market,"is_kospi200":False,"open":safe_int(r["시가"]) if "시가" in r else 0,"high":safe_int(r["고가"]) if "고가" in r else 0,"low":safe_int(r["저가"]) if "저가" in r else 0,"close":safe_int(r["종가"]) if "종가" in r else 0,"volume":safe_int(r["거래량"]) if "거래량" in r else 0,"amount":safe_int(r["거래대금"]) if "거래대금" in r else 0,"change_rate":safe_float(r["등락률"]) if "등락률" in r else 0.0,"market_cap":c["mc"],"shares":c["sh"],"division":""})
    log(f"REAL total {len(rows)}")
    json.dump({"date":TODAY,"count":len(rows),"rows":rows}, open(f"data/{TODAY}.json","w",encoding="utf-8"), ensure_ascii=False)
    # 지수
    idx={}
    for nm, cd in [("KOSPI","1001"),("KOSDAQ","2001"),("KOSPI200","1028")]:
        try:
            d3=stock.get_index_ohlcv_by_date(YYYYMMDD,YYYYMMDD,cd)
            r=d3.iloc[0]
            idx[nm]={"open":safe_float(r["시가"]),"high":safe_float(r["고가"]),"low":safe_float(r["저가"]),"close":safe_float(r["종가"]),"volume":safe_int(r["거래량"]) if "거래량" in r else 0,"change_rate":safe_float(r["등락률"]) if "등락률" in r else 0.0}
            log(f"IDX {nm} OK")
        except Exception as e:
            log(f"IDX {nm} FAIL {e}")
    json.dump({"date":TODAY,"index":idx}, open(f"data/index_{TODAY}.json","w",encoding="utf-8"), ensure_ascii=False)
    m=[]
    if os.path.exists("data/manifest.json"):
        try: m=json.load(open("data/manifest.json",encoding="utf-8"))
        except: m=[]
    if TODAY not in m: m.append(TODAY)
    json.dump(sorted(m)[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(sorted(m)[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
    log(f"SAVED {TODAY} {len(rows)}")
except Exception as e:
    log(f"ERROR {e}")
    log(traceback.format_exc())
    traceback.print_exc()
finally:
    save_log()
    sys.exit(0)
