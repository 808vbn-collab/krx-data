# collect.py - pykrx 버그를 실행할 때 바로 고치는 최종본
# 원인 1: pykrx가 '4728.8' 같은 소수점을 int로 바꾸려다가 멈춤 -> 패치로 float 경유해서 고침
# 원인 2: KRX 직접 API는 GitHub에서 400으로 막힘 -> 그래서 KRX 직접 API 안 쓰고 Naver 경유 pykrx를 패치해서 씀
import json, os, datetime, traceback, sys, pathlib, re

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

def patch_pykrx():
    # 설치된 pykrx 파일에서 astype(int) 부분을 float 경유로 바꿔치기
    try:
        import pykrx, pathlib
        base = pathlib.Path(pykrx.__file__).parent
        log(f"pykrx 위치 {base}")
        patched = 0
        for p in base.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            orig = txt
            # df.astype(np.int64) -> df.astype(float).astype(np.int64)
            txt = txt.replace("astype(np.int64)", "astype(float).astype(np.int64)")
            txt = txt.replace("astype(int)", "astype(float).astype(int)")
            txt = txt.replace(".astype('int64')", ".astype(float).astype('int64')")
            if txt != orig:
                p.write_text(txt, encoding="utf-8")
                log(f"패치함 {p} ")
                patched += 1
        log(f"패치 완료 {patched}개 파일")
    except Exception as e:
        log(f"패치 실패 {e}")
        log(traceback.format_exc())

def safe_int(x, d=0):
    try:
        import pandas as pd
        if pd.isna(x): return d
        return int(float(str(x).replace(",", "")))
    except: return d
def safe_float(x, d=0.0):
    try:
        import pandas as pd
        if pd.isna(x): return d
        return float(str(x).replace(",", ""))
    except: return d

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD}")
        log("0) pykrx 패치 시작")
        patch_pykrx()
        log("1) pandas import")
        import pandas as pd
        log("1) OK pandas")
        log("2) pykrx import")
        from pykrx import stock
        log("2) OK pykrx")
        rows = []
        # KOSPI / KOSDAQ 따로
        for market in ["KOSPI", "KOSDAQ"]:
            log(f"3) OHLCV {market} {YYYYMMDD}")
            try:
                df = stock.get_market_ohlcv_by_date(YYYYMMDD, YYYYMMDD, market)
                log(f"3) {market} OK {len(df)} rows cols={list(df.columns)}")
            except Exception as e:
                log(f"3) {market} FAIL {e}")
                log(traceback.format_exc())
                continue
            df = df.reset_index()
            log(f"4) CAP {market}")
            cap_map = {}
            try:
                cap = stock.get_market_cap_by_date(YYYYMMDD, YYYYMMDD, market)
                cap = cap.reset_index()
                log(f"4) {market} CAP OK {len(cap)} rows cols={list(cap.columns)}")
                for _, r in cap.iterrows():
                    code = str(r.iloc[0]).zfill(6)
                    cap_map[code] = {
                        "mc": safe_int(r["시가총액"]) if "시가총액" in cap.columns else 0,
                        "sh": safe_int(r["상장주식수"]) if "상장주식수" in cap.columns else 0,
                    }
            except Exception as e:
                log(f"4) {market} CAP FAIL {e}")
            for _, r in df.iterrows():
                code = str(r.iloc[0]).zfill(6)
                try:
                    name = stock.get_market_ticker_name(code)
                except:
                    name = code
                c = cap_map.get(code, {"mc": 0, "sh": 0})
                rows.append({
                    "code": code, "name": name, "market": market, "is_kospi200": False,
                    "open": safe_int(r["시가"]) if "시가" in r else 0,
                    "high": safe_int(r["고가"]) if "고가" in r else 0,
                    "low": safe_int(r["저가"]) if "저가" in r else 0,
                    "close": safe_int(r["종가"]) if "종가" in r else 0,
                    "volume": safe_int(r["거래량"]) if "거래량" in r else 0,
                    "amount": safe_int(r["거래대금"]) if "거래대금" in r else 0,
                    "change_rate": safe_float(r["등락률"]) if "등락률" in r else 0.0,
                    "market_cap": c["mc"], "shares": c["sh"], "division": "",
                })
            log(f"5) {market} rows 누적 {len(rows)}")
        log(f"전종목 {len(rows)}개")
        if not rows:
            log("데이터 없음 - 휴장일 가능성")
            return
        # KOSPI200
        k200 = set()
        try:
            if hasattr(stock, "get_index_ticker_list"):
                lst = stock.get_index_ticker_list("1028")
                k200 = set(str(c).zfill(6) for c in lst)
                log(f"KOSPI200 {len(k200)}개")
        except Exception as e:
            log(f"KOSPI200 FAIL {e}")
        for r in rows:
            r["is_kospi200"] = r["code"] in k200
        # 지수
        idx = {}
        for nm, cd in [("KOSPI","1001"),("KOSDAQ","2001"),("KOSPI200","1028")]:
            try:
                d3 = stock.get_index_ohlcv_by_date(YYYYMMDD, YYYYMMDD, cd)
                if len(d3)==0: continue
                rr = d3.iloc[0]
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
        log(f"ERROR {e}")
        log(traceback.format_exc())
        traceback.print_exc()
    finally:
        save_log()
        sys.exit(0)

if __name__ == "__main__":
    main()
