# collect.py - 진짜 원인 수정본
# 진짜 원인: get_market_ohlcv_by_date(날짜,날짜,"KOSPI") 로 호출했더니
# pykrx가 "KOSPI"를 종목코드로 착각해서 KOSPI 지수(4728.8)를 가져왔고,
# 지수는 소수점이 있어서 int 변환에서 멈춘 거
# 올바른 함수: get_market_ohlcv_by_ticker(날짜,"KOSPI") = 그 날짜 전종목 시세
#               get_market_cap_by_ticker(날짜,"KOSPI") = 그 날짜 시가총액
import json, os, datetime, traceback, sys
TODAY = datetime.date.today().strftime("%Y-%m-%d")
YYYYMMDD = TODAY.replace("-", "")
os.makedirs("data", exist_ok=True)
logs=[]
def log(m):
    print(m, flush=True); logs.append(str(m))
def save_log():
    try: open("data/debug_log.txt","w",encoding="utf-8").write("\n".join(logs))
    except Exception as e: print("log fail",e)
def safe_int(x,d=0):
    try:
        import pandas as pd
        if pd.isna(x): return d
        return int(float(str(x).replace(",","")))
    except: return d
def safe_float(x,d=0.0):
    try:
        import pandas as pd
        if pd.isna(x): return d
        return float(str(x).replace(",",""))
    except: return d

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD}")
        import pandas as pd
        from pykrx import stock
        log("OK pandas + pykrx")
        rows=[]
        for market in ["KOSPI","KOSDAQ"]:
            log(f"3) 전종목 OHLCV {market} {YYYYMMDD} - get_market_ohlcv_by_ticker 사용")
            try:
                df = stock.get_market_ohlcv_by_ticker(YYYYMMDD, market)
                log(f"3) {market} OHLCV OK {len(df)} rows cols={list(df.columns)}")
            except Exception as e:
                log(f"3) {market} OHLCV FAIL {e}")
                log(traceback.format_exc())
                continue
            log(f"4) 시가총액 {market}")
            cap_map={}
            try:
                cap = stock.get_market_cap_by_ticker(YYYYMMDD, market)
                log(f"4) {market} CAP OK {len(cap)} rows cols={list(cap.columns)}")
                for code, r in cap.iterrows():
                    c = str(code).zfill(6)
                    cap_map[c]={"mc": safe_int(r["시가총액"]) if "시가총액" in cap.columns else 0,
                                "sh": safe_int(r["상장주식수"]) if "상장주식수" in cap.columns else 0}
            except Exception as e:
                log(f"4) {market} CAP FAIL {e}")
            # 종목명 맵은 한 번만 가져오기
            log(f"5) 종목명 {market}")
            name_map={}
            try:
                tickers = stock.get_market_ticker_list(market)
                for code in tickers:
                    c=str(code).zfill(6)
                    try: name_map[c]=stock.get_market_ticker_name(c)
                    except: name_map[c]=c
                log(f"5) {market} 종목명 {len(name_map)}개")
            except Exception as e:
                log(f"5) {market} 종목명 FAIL {e}")
            for code, r in df.iterrows():
                c=str(code).zfill(6)
                cap = cap_map.get(c, {"mc":0,"sh":0})
                rows.append({
                    "code":c,"name":name_map.get(c,c),"market":market,"is_kospi200":False,
                    "open":safe_int(r["시가"]) if "시가" in r else 0,
                    "high":safe_int(r["고가"]) if "고가" in r else 0,
                    "low":safe_int(r["저가"]) if "저가" in r else 0,
                    "close":safe_int(r["종가"]) if "종가" in r else 0,
                    "volume":safe_int(r["거래량"]) if "거래량" in r else 0,
                    "amount":safe_int(r["거래대금"]) if "거래대금" in r else 0,
                    "change_rate":safe_float(r["등락률"]) if "등락률" in r else 0.0,
                    "market_cap":cap["mc"],"shares":cap["sh"],"division":"",
                })
            log(f"6) {market} 누적 {len(rows)}개")
        log(f"전종목 {len(rows)}개")
        if not rows:
            log("데이터 없음 - 휴장일 가능성")
            return
        # KOSPI200
        k200=set()
        try:
            lst=stock.get_index_ticker_list("1028")
            k200=set(str(c).zfill(6) for c in lst)
            log(f"KOSPI200 {len(k200)}개")
        except Exception as e:
            log(f"KOSPI200 FAIL {e}")
        for r in rows: r["is_kospi200"]=r["code"] in k200
        # 지수는 get_index_ohlcv_by_date 가 맞음 (지수 전용 함수)
        idx={}
        for nm,cd in [("KOSPI","1001"),("KOSDAQ","2001"),("KOSPI200","1028")]:
            try:
                d3=stock.get_index_ohlcv_by_date(YYYYMMDD,YYYYMMDD,cd)
                if len(d3)==0: continue
                rr=d3.iloc[0]
                idx[nm]={"open":safe_float(rr["시가"]),"high":safe_float(rr["고가"]),"low":safe_float(rr["저가"]),"close":safe_float(rr["종가"]),"volume":safe_int(rr["거래량"]) if "거래량" in rr else 0,"change_rate":safe_float(rr["등락률"]) if "등락률" in rr else 0.0}
                log(f"IDX {nm} OK {idx[nm]['close']}")
            except Exception as e:
                log(f"IDX {nm} FAIL {e}")
        json.dump({"date":TODAY,"count":len(rows),"rows":rows}, open(f"data/{TODAY}.json","w",encoding="utf-8"), ensure_ascii=False)
        json.dump({"date":TODAY,"index":idx}, open(f"data/index_{TODAY}.json","w",encoding="utf-8"), ensure_ascii=False)
        m=[]
        if os.path.exists("data/manifest.json"):
            try: m=json.load(open("data/manifest.json",encoding="utf-8"))
            except: m=[]
        if TODAY not in m: m.append(TODAY)
        json.dump(sorted(m)[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(sorted(m)[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        log(f"SAVED {TODAY} {len(rows)}개")
    except Exception as e:
        log(f"ERROR {e}"); log(traceback.format_exc()); traceback.print_exc()
    finally:
        save_log(); sys.exit(0)
if __name__=="__main__": main()
