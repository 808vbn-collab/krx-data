# collect.py - KRX 응답이 비었는지 확인하고, 오늘 데이터 없으면 전 영업일로 넘어가는 버전
# 이번 에러: pykrx 안에서 df[["시가"...]] 가 없다고 뜸 -> KRX가 빈 데이터를 준 거
# 원인 후보: 1) 오늘이 아직 KRX에 안 올라옴 2) KRX가 쿠키 없이 400을 줌
# 해결: 쿠키 먼저 받고 POST, 응답을 그대로 로그에 찍고, 오늘 비면 어제(20261127)로 자동 재시도
import json, os, datetime, traceback, sys, time
TODAY = datetime.date.today().strftime("%Y-%m-%d")
YYYYMMDD = TODAY.replace("-", "")
os.makedirs("data", exist_ok=True)
logs=[]
def log(m):
    print(m, flush=True); logs.append(str(m))
def save_log():
    try: open("data/debug_log.txt","w",encoding="utf-8").write("\n".join(logs))
    except: pass
def clean_int(v,d=0):
    try:
        if v is None or v=="" or v=="-": return d
        return int(float(str(v).replace(",","").replace("+","").strip()))
    except: return d
def clean_float(v,d=0.0):
    try:
        if v is None or v=="": return d
        return float(str(v).replace(",","").replace("+","").strip())
    except: return d

def fetch_krx_one_day(date_yyyymmdd):
    import requests
    sess = requests.Session()
    sess.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"})
    # 1) 쿠키 먼저 받기 - 이걸 안 하면 400 뜸
    try:
        r0 = sess.get("https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101", timeout=20)
        log(f"쿠키 GET {r0.status_code} cookies={list(sess.cookies.keys())}")
    except Exception as e:
        log(f"쿠키 GET FAIL {e}")
    rows=[]
    for mkt_id, mkt_name in [("STK","KOSPI"),("KSQ","KOSDAQ")]:
        payload={"bld":"dbms/MDC/STAT/standard/MDCSTAT01501","locale":"ko_KR","mktId":mkt_id,"trdDd":date_yyyymmdd,"share":"1","money":"1","csvxls_isNo":"false"}
        headers={"Referer":"https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101","Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","User-Agent":"Mozilla/5.0"}
        try:
            r=sess.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", data=payload, headers=headers, timeout=30)
            log(f"KRX {mkt_name} {date_yyyymmdd} 응답 {r.status_code} len={len(r.text)} 앞100자={r.text[:100]!r}")
            if r.status_code!=200:
                log(f"KRX {mkt_name} 200 아님, 스킵")
                continue
            try:
                data=r.json()
            except Exception as e:
                log(f"KRX {mkt_name} JSON 파싱 실패 {e} 원문={r.text[:500]!r}")
                continue
            out=data.get("OutBlock_1",[])
            log(f"KRX {mkt_name} {len(out)}개")
            if out:
                log(f"KRX {mkt_name} 샘플 키={list(out[0].keys())} 샘플={out[0]}")
            for it in out:
                code=str(it.get("ISU_CD","")).strip()
                if not code: continue
                rows.append({"code":code,"name":it.get("ISU_NM",""),"market":mkt_name,"is_kospi200":False,
                    "open":clean_int(it.get("OPNPRC")),"high":clean_int(it.get("HGPRC")),"low":clean_int(it.get("LWPRC")),"close":clean_int(it.get("CLSPRC")),
                    "volume":clean_int(it.get("ACC_TRDVOL")),"amount":clean_int(it.get("ACC_TRDVAL")),"change_rate":clean_float(it.get("FLUC_RT")),
                    "market_cap":clean_int(it.get("MKTCAP")),"shares":clean_int(it.get("LIST_SHRS")),"division":it.get("SECT_TP_NM","") or ""})
        except Exception as e:
            log(f"KRX {mkt_name} 예외 {e}"); log(traceback.format_exc())
        time.sleep(0.5)
    return rows

def fetch_pykrx_one_day(date_yyyymmdd):
    # pykrx KRX 경로를 직접 찍어보기 - df 컬럼을 로그에 남김
    from pykrx.website.krx.market import wrap as krx_wrap
    import inspect
    log(f"pykrx KRX wrap 함수 확인")
    try:
        from pykrx import stock
        for market in ["KOSPI","KOSDAQ"]:
            try:
                df = stock.get_market_ohlcv_by_ticker(date_yyyymmdd, market)
                log(f"pykrx {market} OK {len(df)} cols={list(df.columns)} head={df.head(1).to_dict('records') if len(df)>0 else 'empty'}")
                return df
            except Exception as e:
                log(f"pykrx {market} FAIL {e}")
                log(traceback.format_exc())
    except Exception as e:
        log(f"pykrx 전체 FAIL {e}")
    return None

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD}")
        # 오늘 먼저 시도
        rows = fetch_krx_one_day(YYYYMMDD)
        use_date = TODAY
        use_yyyymmdd = YYYYMMDD
        if not rows:
            log("오늘 데이터 비었음 - 전 영업일로 재시도")
            # 20261130이 월요일이면 20261127 금요일
            # 7일 전까지 하루씩 뒤로 가면서 찾기
            for back in range(1,8):
                d = datetime.date.today() - datetime.timedelta(days=back)
                # 주말 스킵
                if d.weekday()>=5: continue
                ymd = d.strftime("%Y%m%d")
                log(f"재시도 {d} / {ymd}")
                rows = fetch_krx_one_day(ymd)
                if rows:
                    use_date = d.strftime("%Y-%m-%d"); use_yyyymmdd = ymd
                    log(f"재시도 성공 {use_date} {len(rows)}개")
                    break
        if not rows:
            log("KRX 직접 실패 - pykrx로 마지막 시도")
            fetch_pykrx_one_day(YYYYMMDD)
            log("데이터 없음 - 휴장일 가능성, 빈 파일 만들지 않음")
            return
        # KOSPI200
        k200=set()
        try:
            from pykrx import stock
            lst=stock.get_index_ticker_list("1028")
            k200=set(str(c).zfill(6) for c in lst)
            log(f"KOSPI200 {len(k200)}개")
        except Exception as e:
            log(f"KOSPI200 FAIL {e}")
        for r in rows: r["is_kospi200"]=r["code"] in k200
        # 지수
        idx={}
        try:
            from pykrx import stock
            for nm,cd in [("KOSPI","1001"),("KOSDAQ","2001"),("KOSPI200","1028")]:
                try:
                    d3=stock.get_index_ohlcv_by_date(use_yyyymmdd,use_yyyymmdd,cd)
                    if len(d3)==0: continue
                    rr=d3.iloc[0]
                    def sf(x,d=0.0):
                        try: return float(str(x).replace(",",""))
                        except: return d
                    def si(x,d=0):
                        try: return int(float(str(x).replace(",","")))
                        except: return d
                    idx[nm]={"open":sf(rr["시가"]),"high":sf(rr["고가"]),"low":sf(rr["저가"]),"close":sf(rr["종가"]),"volume":si(rr["거래량"]) if "거래량" in rr else 0,"change_rate":sf(rr["등락률"]) if "등락률" in rr else 0.0}
                    log(f"IDX {nm} OK {idx[nm]['close']}")
                except Exception as e: log(f"IDX {nm} FAIL {e}")
        except Exception as e: log(f"IDX 전체 FAIL {e}")
        json.dump({"date":use_date,"count":len(rows),"rows":rows}, open(f"data/{use_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        json.dump({"date":use_date,"index":idx}, open(f"data/index_{use_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        m=[]
        if os.path.exists("data/manifest.json"):
            try: m=json.load(open("data/manifest.json",encoding="utf-8"))
            except: m=[]
        if use_date not in m: m.append(use_date)
        json.dump(sorted(m)[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(sorted(m)[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        log(f"SAVED {use_date} {len(rows)}개 (요청 {TODAY})")
    except Exception as e:
        log(f"ERROR {e}"); log(traceback.format_exc()); traceback.print_exc()
    finally:
        save_log(); sys.exit(0)
if __name__=="__main__": main()
