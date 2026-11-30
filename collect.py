# collect.py - pykrx 버그 우회, KRX 직접 API 사용 최종본
# 원인: pykrx가 Naver에서 가져오면서 '4728.8' 같은 소수점을 int로 바꾸려다가 멈춤
# 해결: KRX 공식 API(data.krx.co.kr)에서 직접 가져오면 소수점도 안전하게 처리됨
import json, os, datetime, traceback, sys, time
import requests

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

def clean_int(v, default=0):
    try:
        if v is None or v == "" or v == "-":
            return default
        s = str(v).replace(",", "").replace("+", "").strip()
        if s == "" or s == "-":
            return default
        return int(float(s))
    except Exception:
        return default

def clean_float(v, default=0.0):
    try:
        if v is None or v == "":
            return default
        s = str(v).replace(",", "").replace("+", "").strip()
        if s == "" or s == "-":
            return default
        return float(s)
    except Exception:
        return default

def get_stocks_krx(date_yyyymmdd):
    # KRX 전종목 시세 API: MDCSTAT01501
    url = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    }
    rows = []
    # KOSPI, KOSDAQ 따로 가져오면 더 안정적
    for mkt_id, mkt_name in [("STK", "KOSPI"), ("KSQ", "KOSDAQ")]:
        payload = {
            "bld": "dbms/MDC/STAT/standard/MDCSTAT01501",
            "locale": "ko_KR",
            "mktId": mkt_id,
            "trdDd": date_yyyymmdd,
            "share": "1",
            "money": "1",
            "csvxls_isNo": "false",
        }
        log(f"KRX API {mkt_name} 요청 {date_yyyymmdd}")
        r = requests.post(url, data=payload, headers=headers, timeout=30)
        log(f"KRX API {mkt_name} 응답 {r.status_code} len={len(r.text)}")
        data = r.json()
        out = data.get("OutBlock_1", [])
        log(f"KRX API {mkt_name} {len(out)}개")
        for item in out:
            code = str(item.get("ISU_CD", "")).strip()
            if not code:
                continue
            rows.append({
                "code": code,
                "name": item.get("ISU_NM", ""),
                "market": mkt_name,
                "is_kospi200": False,  # 아래에서 채움
                "open": clean_int(item.get("OPNPRC")),
                "high": clean_int(item.get("HGPRC")),
                "low": clean_int(item.get("LWPRC")),
                "close": clean_int(item.get("CLSPRC")),
                "volume": clean_int(item.get("ACC_TRDVOL")),
                "amount": clean_int(item.get("ACC_TRDVAL")),
                "change_rate": clean_float(item.get("FLUC_RT")),
                "market_cap": clean_int(item.get("MKTCAP")),
                "shares": clean_int(item.get("LIST_SHRS")),
                "division": item.get("SECT_TP_NM", "") or "",
            })
        time.sleep(0.5)
    return rows

def get_kospi200_set():
    # 방법 1: pykrx index ticker (KRX 기반이라 Naver 버그 없음)
    try:
        from pykrx import stock
        if hasattr(stock, "get_index_ticker_list"):
            lst = stock.get_index_ticker_list("1028")
            log(f"KOSPI200 via pykrx index list {len(lst)}")
            return set(str(c).zfill(6) for c in lst)
    except Exception as e:
        log(f"KOSPI200 방법1 실패 {e}")
    # 방법 2: KRX 지수 구성종목 API
    try:
        url = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/"}
        payload = {
            "bld": "dbms/MDC/STAT/standard/MDCSTAT00601",
            "locale": "ko_KR",
            "idxIndMidclssCd": "01",
            "idxCd": "1028",
            "trdDd": YYYYMMDD,
        }
        r = requests.post(url, data=payload, headers=headers, timeout=20)
        data = r.json()
        out = data.get("OutBlock_1", [])
        if out:
            s = set(str(x.get("ISU_CD","")).strip() for x in out if x.get("ISU_CD"))
            log(f"KOSPI200 via KRX API {len(s)}")
            return s
    except Exception as e:
        log(f"KOSPI200 방법2 실패 {e}")
    log("KOSPI200 못 가져옴 - False로 진행, 패턴4는 나중에 채움")
    return set()

def get_index_krx(date_yyyymmdd):
    # KRX 지수 시세 API
    idx = {}
    try:
        from pykrx import stock
        for name, code in [("KOSPI","1001"),("KOSDAQ","2001"),("KOSPI200","1028")]:
            try:
                df = stock.get_index_ohlcv_by_date(date_yyyymmdd, date_yyyymmdd, code)
                if len(df)==0:
                    continue
                r = df.iloc[0]
                def f(v, d=0.0):
                    try:
                        import pandas as pd
                        if pd.isna(v): return d
                        return float(v)
                    except: return d
                idx[name]={"open":f(r["시가"]),"high":f(r["고가"]),"low":f(r["저가"]),"close":f(r["종가"]),"volume":clean_int(r["거래량"]) if "거래량" in r else 0,"change_rate":f(r["등락률"]) if "등락률" in r else 0.0}
                log(f"IDX {name} OK {idx[name]['close']}")
            except Exception as e:
                log(f"IDX {name} FAIL {e}")
    except Exception as e:
        log(f"IDX 전체 실패 {e}")
    return idx

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD}")
        rows = get_stocks_krx(YYYYMMDD)
        log(f"전종목 {len(rows)}개 수집 완료")
        if not rows:
            log("데이터 없음 - 휴장일 가능성, 스킵")
            return
        k200 = get_kospi200_set()
        for r in rows:
            r["is_kospi200"] = r["code"] in k200
        log(f"KOSPI200 표시 완료 {sum(1 for r in rows if r['is_kospi200'])}개")
        idx = get_index_krx(YYYYMMDD)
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
