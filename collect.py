# collect.py - aikstockdata CSV를 그대로 쓰는 버전 (siseJson 버림)
# 지난 로그 핵심:
# aikstockdata 종목 2676개까지는 성공했는데, per-ticker siseJson이 0/2676
# -> Naver siseJson도 GitHub에서 전부 막힘. 2676번 물어봐도 0개.
# 그런데! aikstockdata CSV 안에 이미 다 있어:
# base_date,code,name_ko,market,close,change,change_pct,open,high,low,volume,value_traded,shares_outstanding,market_cap_krw
# -> 종목 1개씩 물어볼 필요 없이, CSV 1개로 끝. 20~30분 -> 1~2분으로 빨라짐.
import json, os, datetime, traceback, sys, time, re, csv, io
TODAY = datetime.date.today().strftime("%Y-%m-%d")
os.makedirs("data", exist_ok=True)
logs=[]
def log(m):
    print(m, flush=True); logs.append(str(m))
def save_log():
    try: open("data/debug_log.txt","w",encoding="utf-8").write("\n".join(logs))
    except: pass
def clean_int(v,d=0):
    try:
        if v is None or v=="": return d
        return int(float(str(v).replace(",","").replace("+","").strip()))
    except: return d
def clean_float(v,d=0.0):
    try:
        if v is None or v=="": return d
        return float(str(v).replace(",","").replace("+","").strip())
    except: return d

def fetch_kospi200():
    import requests
    try:
        r=requests.get("https://api.stock.naver.com/index/KPI200/constituents?isDesktop=true", headers={"User-Agent":"Mozilla/5.0"}, timeout=15)
        log(f"KOSPI200 {r.status_code} len={len(r.text)} 앞200={r.text[:200]!r}")
        if r.status_code==200:
            codes=set(re.findall(r'"(?:itemCode|code)"\s*:\s*"(\d{6})"', r.text))
            if 150 <= len(codes) <= 300: return codes
            log(f"KOSPI200 코드 {len(codes)}개 - 범위를 벗어나서 무시")
    except Exception as e: log(f"KOSPI200 FAIL {e}")
    return set()

def fetch_index_aik():
    # aikstockdata today.json에 KOSPI/KOSDAQ 지수 있음
    import requests
    idx={}
    try:
        r=requests.get("https://aikstockdata.com/data/public/today.json", timeout=15)
        log(f"aik today.json {r.status_code} len={len(r.text)} 앞500={r.text[:500]!r}")
        if r.status_code==200:
            d=r.json()
            # 구조를 로그에 남김
            log(f"today.json keys={list(d.keys())[:20] if isinstance(d, dict) else type(d)}")
            # index / indices / kospi 등 찾기 - 여러 키 시도
            # 대충: d에 'index'나 'indices'가 있으면 파싱
            cand=None
            if isinstance(d, dict):
                for k in ["index","indices","indexes","market","kospi"]:
                    if k in d: cand=d[k]; log(f"today.json {k}={str(d[k])[:500]}")
            # 만약 직접 kospi/kosdaq 키가 있으면
            for nm in ["KOSPI","KOSDAQ","KOSPI200"]:
                # 대소문자 변형 시도
                for key in [nm, nm.lower(), "kospi" if nm=="KOSPI" else "kosdaq" if nm=="KOSDAQ" else "kospi200"]:
                    if isinstance(d, dict) and key in d and isinstance(d[key], dict):
                        v=d[key]
                        idx[nm]={"open":float(v.get("open", v.get("close",0))), "high":float(v.get("high", v.get("close",0))), "low":float(v.get("low", v.get("close",0))), "close":float(v.get("close",0)), "volume":clean_int(v.get("volume",0)), "change_rate":clean_float(v.get("change_pct", v.get("changeRate", v.get("change_rate",0))))}
                        log(f"IDX {nm} OK {idx[nm]['close']}")
    except Exception as e:
        log(f"IDX aik FAIL {e}"); log(traceback.format_exc())
    return idx

def main():
    try:
        log(f"START {TODAY} - aikstockdata CSV 그대로 저장, siseJson 안 씀")
        import requests
        r=requests.get("https://aikstockdata.com/data/public/quotes_en.csv", timeout=30)
        log(f"aikstockdata {r.status_code} len={len(r.text)} 앞300={r.text[:300]!r}")
        if r.status_code!=200:
            log("aikstockdata 실패")
            return
        text=r.text
        if text.startswith("\ufeff"): text=text[1:]
        reader=csv.DictReader(io.StringIO(text))
        log(f"컬럼={reader.fieldnames}")
        rows=[]
        base_date=None
        for row in reader:
            code=str(row.get("code","")).strip().zfill(6)
            if len(code)!=6 or not code.isdigit(): continue
            if base_date is None:
                base_date=str(row.get("base_date","")).strip()
                log(f"base_date={base_date}")
            name=str(row.get("name_ko","")).strip()
            market=str(row.get("market","")).strip().upper()
            if market not in ["KOSPI","KOSDAQ"]:
                # KONEX 등은 제외
                continue
            # CSV에 이미 OHLCV 전부 있음
            o=clean_int(row.get("open")); h=clean_int(row.get("high")); l=clean_int(row.get("low")); c=clean_int(row.get("close"))
            v=clean_int(row.get("volume")); amt=clean_int(row.get("value_traded")); cap=clean_int(row.get("market_cap_krw")); shares=clean_int(row.get("shares_outstanding"))
            chg=clean_float(row.get("change_pct"))
            # change는 대비 (전일대비 금액)
            rows.append({"code":code,"name":name,"market":market,"is_kospi200":False,
                "open":o,"high":h,"low":l,"close":c,"volume":v,"amount":amt,"change_rate":chg,
                "market_cap":cap,"shares":shares,"division":""})
        log(f"전종목 {len(rows)}개, base_date {base_date}")
        if not rows:
            log("데이터 없음")
            return
        # base_date 20261126 -> 2026-11-26
        if base_date and len(base_date)==8:
            actual_date=f"{base_date[:4]}-{base_date[4:6]}-{base_date[6:]}"
        else:
            actual_date=TODAY
        log(f"실제 거래일 {actual_date}")
        k200=fetch_kospi200()
        log(f"KOSPI200 {len(k200)}개")
        for rr in rows: rr["is_kospi200"]=rr["code"] in k200
        idx=fetch_index_aik()
        # 지수가 없으면 빈 dict로 저장해도 앱은 동작함 (패턴4 시장판단은 앱에서 평균 등락률로 대체 가능)
        json.dump({"date":actual_date,"count":len(rows),"rows":rows}, open(f"data/{actual_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        json.dump({"date":actual_date,"index":idx}, open(f"data/index_{actual_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        m=[]
        if os.path.exists("data/manifest.json"):
            try: m=json.load(open("data/manifest.json",encoding="utf-8"))
            except: m=[]
        if actual_date not in m: m.append(actual_date)
        json.dump(sorted(m)[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(sorted(m)[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        log(f"SAVED {actual_date} {len(rows)}개 - CSV 1개로 끝, siseJson 안 씀")
    except Exception as e:
        log(f"ERROR {e}"); log(traceback.format_exc()); traceback.print_exc()
    finally:
        save_log(); sys.exit(0)
if __name__=="__main__": main()
