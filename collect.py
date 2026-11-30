# collect.py - Naver HTML 버리고, Naver JSON API만 쓰는 버전
# 지난 실패 원인: finance.naver.com/sise_market_sum.naver 는 HTML인데, GitHub에서 요청하면
# len=99599짜리 빈 껍데기만 옴. 코드가 0개. HTML 안에 code= 이 아예 없음 (봇 차단 페이지).
# 해결: HTML 긁지 말고, Naver가 앱에 주는 JSON API를 씀.
#   - 목록: https://api.stock.naver.com/stock/exchange/KOSPI/marketValue?page=1&pageSize=100
#   - OHLCV: https://api.finance.naver.com/siseJson.naver?symbol=005930&timeframe=day&count=2
#   둘 다 JSON이라 HTML처럼 막히지 않음.
import json, os, datetime, traceback, sys, time, re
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

def fetch_tickers_json_api(market):
    import requests
    # market: KOSPI / KOSDAQ
    headers={"User-Agent":"Mozilla/5.0","Referer":"https://m.stock.naver.com/"}
    tickers={}
    page=1
    while True:
        url=f"https://api.stock.naver.com/stock/exchange/{market}/marketValue?page={page}&pageSize=100"
        try:
            r=requests.get(url, headers=headers, timeout=20)
            log(f"Naver JSON {market} page {page} {r.status_code} len={len(r.text)} 앞300={r.text[:300]!r}")
            if r.status_code!=200: break
            data=r.json()
            # 구조를 로그에 남김 - 처음 1번만 자세히
            if page==1:
                log(f"Naver JSON {market} keys={list(data.keys()) if isinstance(data, dict) else type(data)}")
                # stocks 리스트 찾기
                if isinstance(data, dict):
                    for k,v in data.items():
                        if isinstance(v, list) and v:
                            log(f"Naver JSON {market} list키={k} 1개 샘플={str(v[0])[:500]}")
                        elif isinstance(v, dict):
                            log(f"Naver JSON {market} dict키={k} keys={list(v.keys())[:20]}")
            # 실제 리스트 추출 - 키가 stocks / stockList / items 등일 수 있음
            lst=None
            if isinstance(data, dict):
                for k in ["stocks","stockList","items","list","result"]:
                    if k in data and isinstance(data[k], list):
                        lst=data[k]; break
                if lst is None:
                    # dict 안에 또 dict
                    for k,v in data.items():
                        if isinstance(v, dict):
                            for k2,v2 in v.items():
                                if isinstance(v2, list) and v2:
                                    lst=v2; break
            elif isinstance(data, list):
                lst=data
            if not lst:
                log(f"Naver JSON {market} page {page} 리스트 없음, 중단")
                break
            log(f"Naver JSON {market} page {page} {len(lst)}개")
            for it in lst:
                # 코드 키가 itemCode / code / stockCode 등
                code=str(it.get("itemCode") or it.get("code") or it.get("stockCode") or it.get("ticker") or "").strip()
                if not code or len(code)!=6: continue
                name=str(it.get("stockName") or it.get("name") or it.get("stockNm") or "").strip()
                cap=clean_int(it.get("marketValue") or it.get("marketCap") or it.get("시가총액") or 0)
                # marketValue가 백만원 단위일 수도, 원 단위일 수도 - 나중에 앱에서 확인. 일단 그대로, 0이면 0
                # Naver marketValue API는 원 단위인 걸로 알려져 있음
                close=clean_int(it.get("closePrice") or it.get("close") or it.get("currentPrice") or 0)
                vol=clean_int(it.get("accumulatedTradingVolume") or it.get("volume") or it.get("tradingVolume") or 0)
                chg=clean_float(it.get("fluctuationsRatio") or it.get("changeRate") or it.get("등락률") or 0)
                tickers[code]={"name":name,"market":market,"cap":cap,"close":close,"volume":vol,"change_rate":chg}
            if len(lst)<100: break
            page+=1
            if page>40: break
            time.sleep(0.2)
        except Exception as e:
            log(f"Naver JSON {market} page {page} 예외 {e}"); log(traceback.format_exc()); break
    return tickers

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
        return {"date":last[0],"open":o,"high":h,"low":l,"close":c,"volume":v,"change_rate":chg}
    except: return None

def fetch_kospi200():
    import requests
    # Naver 신 API 시도 - 실패하면 False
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
        log(f"START {TODAY} / {YYYYMMDD} - Naver JSON API 전용")
        rows=[]
        for market in ["KOSPI","KOSDAQ"]:
            tickers=fetch_tickers_json_api(market)
            log(f"{market} 종목 {len(tickers)}개, OHLCV 시작")
            if not tickers:
                log(f"{market} 종목 0개 - 다음 시장으로")
                continue
            cnt=0; ok=0
            for code, info in tickers.items():
                cnt+=1
                if cnt%200==0: log(f"{market} {cnt}/{len(tickers)} 진행, 성공 {ok}개")
                ohlcv=fetch_one_ticker(code)
                if not ohlcv: continue
                rows.append({"code":code,"name":info["name"],"market":market,"is_kospi200":False,
                    "open":ohlcv["open"],"high":ohlcv["high"],"low":ohlcv["low"],"close":ohlcv["close"],
                    "volume":ohlcv["volume"],"amount":ohlcv["close"]*ohlcv["volume"],"change_rate":ohlcv["change_rate"],
                    "market_cap":info.get("cap",0),"shares":0,"division":""})
                ok+=1
                if cnt%50==0: time.sleep(0.05)
            log(f"{market} 완료 성공 {ok}/{len(tickers)}")
        log(f"전종목 {len(rows)}개")
        if not rows:
            log("데이터 없음 - Naver JSON도 막혔을 수 있음, debug_log 앞300 확인 필요")
            return
        k200=fetch_kospi200()
        for r in rows: r["is_kospi200"]=r["code"] in k200
        idx={}
        for nm, sym in [("KOSPI","KOSPI"),("KOSDAQ","KOSDAQ"),("KOSPI200","KPI200")]:
            try:
                o=fetch_one_ticker(sym)
                if o:
                    idx[nm]={"open":float(o["open"]),"high":float(o["high"]),"low":float(o["low"]),"close":float(o["close"]),"volume":o["volume"],"change_rate":o["change_rate"]}
                    log(f"IDX {nm} OK {o['close']}")
            except Exception as e: log(f"IDX {nm} FAIL {e}")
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
