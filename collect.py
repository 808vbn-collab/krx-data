# collect.py - PREOPEN 문제 우회, aikstockdata + Naver siseJson
# 지난 로그 핵심:
# {"totalCount":0,"stocks":[],"marketStatus":"PREOPEN","localOpenTimeDesc":"오전 9시에 주식시장이 시작될 예정입니다."}
# -> Naver marketValue API는 "오늘 장 시작 전"이면 종목 0개를 줌. GitHub 서버 시간이 KST 9시 전이면 이렇게 됨.
# -> 그래서 marketValue의 "오늘 스냅샷"에 의존하면 안 됨.
# 해결:
# 1) 종목 목록은 aikstockdata의 quotes_en.csv에서 가져옴. 이건 T+1 확정 종가 파일이라 PREOPEN이 없음. Cloudflare 정적 파일이라 GitHub에서도 잘 됨.
# 2) 시가/고가/저가/종가/거래량은 종목별 siseJson으로 가져옴. siseJson은 지난 거래일 히스토리를 주니까 PREOPEN이어도 됨.
# 3) 날짜는 TODAY가 아니라, siseJson 마지막 행의 날짜(실제 거래일)로 저장함. 오늘이 PREOPEN이면 어제 날짜로 저장됨.
import json, os, datetime, traceback, sys, time, re, csv, io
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
        if v is None or v=="": return d
        return int(float(str(v).replace(",","").replace("+","").strip()))
    except: return d
def clean_float(v,d=0.0):
    try:
        if v is None or v=="": return d
        return float(str(v).replace(",","").replace("+","").strip())
    except: return d

def fetch_tickers_aik():
    import requests
    # aikstockdata quotes_en.csv - 전체 종목, 확정 종가, 시가총액, 거래량
    urls=[
        "https://aikstockdata.com/data/public/quotes_en.csv",
        "https://aikstockdata.com/data/public/quotes.csv",
    ]
    for url in urls:
        try:
            r=requests.get(url, timeout=30)
            log(f"aikstockdata {url} {r.status_code} len={len(r.text)} 앞300={r.text[:300]!r}")
            if r.status_code!=200: continue
            # CSV 파싱
            text=r.text
            # BOM 제거
            if text.startswith("\ufeff"): text=text[1:]
            reader=csv.DictReader(io.StringIO(text))
            log(f"aikstockdata 컬럼={reader.fieldnames}")
            tickers={}
            for row in reader:
                # 코드 키 찾기: code / ticker / stock_code 등
                code=""
                for k in ["code","ticker","stock_code","종목코드","Code"]:
                    if k in row and row[k]:
                        code=str(row[k]).strip(); break
                if not code: continue
                code=code.zfill(6) if code.isdigit() else code
                if len(code)!=6 or not code.isdigit(): continue
                name=""
                for k in ["name","stock_name","종목명","Name"]:
                    if k in row and row[k]:
                        name=str(row[k]).strip(); break
                # 시장: market / exchange / mkt
                mkt=""
                for k in ["market","exchange","mkt","시장"]:
                    if k in row and row[k]:
                        mkt=str(row[k]).strip(); break
                # KOSPI/KOSDAQ 구분: aik 파일에 market이 없으면 코드로 추정 불가, 일단 KOSPI로 두고 나중에 siseJson으로 확인
                # 실제로 aik 파일은 KOSPI/KOSDAQ/KONEX를 구분해줌
                if "KOSDAQ" in mkt.upper() or "KOSDAQ" in str(row.values()):
                    market="KOSDAQ"
                elif "KOSPI" in mkt.upper():
                    market="KOSPI"
                else:
                    # market 컬럼이 없으면 일단 KOSPI로, 나중에 앱에서 수정 가능
                    market="KOSPI"
                    # KONEX는 제외
                    if "KONEX" in str(row.values()): continue
                cap=0
                for k in ["market_cap","marketCap","시가총액","MarketCap"]:
                    if k in row and row[k]:
                        cap=clean_int(row[k]); break
                close=0
                for k in ["close","Close","종가","price"]:
                    if k in row and row[k]:
                        close=clean_int(row[k]); break
                vol=0
                for k in ["volume","Volume","거래량","trqu"]:
                    if k in row and row[k]:
                        vol=clean_int(row[k]); break
                tickers[code]={"name":name,"market":market,"cap":cap,"close":close,"volume":vol}
            log(f"aikstockdata 종목 {len(tickers)}개")
            if tickers:
                # KOSPI/KOSDAQ 카운트
                from collections import Counter
                log(f"aikstockdata 시장별 {Counter([v['market'] for v in tickers.values()])}")
                return tickers
        except Exception as e:
            log(f"aikstockdata {url} FAIL {e}"); log(traceback.format_exc())
    return {}

def fetch_one_ticker(code):
    import requests
    url=f"https://api.finance.naver.com/siseJson.naver?symbol={code}&timeframe=day&count=2&requestType=0"
    headers={"User-Agent":"Mozilla/5.0","Referer":"https://finance.naver.com/"}
    r=requests.get(url, headers=headers, timeout=15)
    if r.status_code!=200: return None
    txt=r.text.strip()
    try:
        data=json.loads(txt)
    except:
        try:
            s=txt[txt.find("[["):txt.rfind("]]")+2]
            data=json.loads(s)
        except: return None
    if not data: return None
    rows=[x for x in data if isinstance(x, list) and len(x)>=6 and isinstance(x[0], str) and x[0].isdigit()]
    if not rows: return None
    last=rows[-1]; prev=rows[-2] if len(rows)>=2 else None
    try:
        o=clean_int(last[1]); h=clean_int(last[2]); l=clean_int(last[3]); c=clean_int(last[4]); v=clean_int(last[5])
        chg=0.0
        if prev:
            pc=clean_int(prev[4])
            if pc: chg=(c-pc)/pc*100
        # last[0]은 YYYYMMDD, 예: 20261127
        dstr=str(last[0])
        yyyymmdd=dstr
        # YYYY-MM-DD로 변환
        if len(dstr)==8:
            date_fmt=f"{dstr[:4]}-{dstr[4:6]}-{dstr[6:]}"
        else:
            date_fmt=TODAY
        return {"date":date_fmt,"yyyymmdd":yyyymmdd,"open":o,"high":h,"low":l,"close":c,"volume":v,"change_rate":chg}
    except: return None

def fetch_kospi200():
    import requests
    try:
        r=requests.get("https://api.stock.naver.com/index/KPI200/constituents?isDesktop=true", headers={"User-Agent":"Mozilla/5.0"}, timeout=15)
        log(f"KOSPI200 {r.status_code} len={len(r.text)} 앞200={r.text[:200]!r}")
        if r.status_code==200:
            codes=set(re.findall(r'"(?:itemCode|code)"\s*:\s*"(\d{6})"', r.text))
            if 150 <= len(codes) <= 300: return codes
    except Exception as e: log(f"KOSPI200 FAIL {e}")
    return set()

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD} - aikstockdata + Naver siseJson, PREOPEN 우회")
        tickers=fetch_tickers_aik()
        if not tickers:
            log("aikstockdata 실패 - Naver marketValue로 재시도 (PREOPEN이면 0개일 수 있음)")
            # Naver marketValue는 PREOPEN이면 0개라서, 여기서는 실패로 간주
            log("데이터 없음 - aikstockdata도 안 됨")
            return
        rows=[]
        # 날짜는 siseJson에서 오는 실제 거래일로 통일 - 첫 20개로 날짜 확인
        actual_date=None
        cnt=0; ok=0
        for code, info in tickers.items():
            cnt+=1
            if cnt%200==0: log(f"{cnt}/{len(tickers)} 진행, 성공 {ok}개")
            ohlcv=fetch_one_ticker(code)
            if not ohlcv: continue
            if actual_date is None:
                actual_date=ohlcv["date"]
                log(f"실제 거래일 확정 {actual_date} (TODAY {TODAY}와 다를 수 있음 - PREOPEN이면 어제 날짜)")
            rows.append({"code":code,"name":info["name"],"market":info["market"],"is_kospi200":False,
                "open":ohlcv["open"],"high":ohlcv["high"],"low":ohlcv["low"],"close":ohlcv["close"],
                "volume":ohlcv["volume"],"amount":ohlcv["close"]*ohlcv["volume"],"change_rate":ohlcv["change_rate"],
                "market_cap":info.get("cap",0),"shares":0,"division":""})
            ok+=1
            if cnt%50==0: time.sleep(0.05)
        log(f"전종목 {len(rows)}개, 실제 거래일 {actual_date}")
        if not rows:
            log("데이터 없음")
            return
        if not actual_date: actual_date=TODAY
        k200=fetch_kospi200()
        for r in rows: r["is_kospi200"]=r["code"] in k200
        idx={}
        for nm, sym in [("KOSPI","KOSPI"),("KOSDAQ","KOSDAQ"),("KOSPI200","KPI200")]:
            try:
                o=fetch_one_ticker(sym)
                if o:
                    idx[nm]={"open":float(o["open"]),"high":float(o["high"]),"low":float(o["low"]),"close":float(o["close"]),"volume":o["volume"],"change_rate":o["change_rate"]}
                    log(f"IDX {nm} OK {o['close']} {o['date']}")
            except Exception as e: log(f"IDX {nm} FAIL {e}")
        json.dump({"date":actual_date,"count":len(rows),"rows":rows}, open(f"data/{actual_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        json.dump({"date":actual_date,"index":idx}, open(f"data/index_{actual_date}.json","w",encoding="utf-8"), ensure_ascii=False)
        m=[]
        if os.path.exists("data/manifest.json"):
            try: m=json.load(open("data/manifest.json",encoding="utf-8"))
            except: m=[]
        if actual_date not in m: m.append(actual_date)
        json.dump(sorted(m)[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(sorted(m)[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
        log(f"SAVED {actual_date} {len(rows)}개 (요청 {TODAY}, PREOPEN이면 어제 날짜로 저장됨)")
    except Exception as e:
        log(f"ERROR {e}"); log(traceback.format_exc()); traceback.print_exc()
    finally:
        save_log(); sys.exit(0)
if __name__=="__main__": main()
