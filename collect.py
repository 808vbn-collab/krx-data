# collect.py - KRX LOGOUT 우회, Naver만 쓰는 최종본
# 원인: KRX는 GitHub 서버에서 요청하면 무조건 400 + "LOGOUT" 으로 튕김. 쿠키를 받아도 마찬가지.
#      그래서 KRX + pykrx KRX 경로는 GitHub에서 절대 안 됨.
# 해결: KRX를 버리고 Naver만 씀. Naver는 GitHub에서도 잘 됨.
#      - 전종목 목록: Naver 시세 페이지(sise_market_sum) HTML에서 종목코드 추출
#      - 시가/고가/저가/종가/거래량: Naver siseJson API (종목별 1건)
#      - 시가총액/상장주식수: Naver 시세 페이지에서 가져옴
#      - KOSPI200: Naver API 시도, 실패하면 False (패턴4는 나중에 채움)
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

def fetch_market_sum(market):
    # market: KOSPI sosok=0, KOSDAQ sosok=1
    import requests, pandas as pd
    sosok = 0 if market=="KOSPI" else 1
    headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36","Referer":"https://finance.naver.com/"}
    tickers={}  # code -> {name, cap, shares}
    page=1
    while True:
        url=f"https://finance.naver.com/sise/sise_market_sum.naver?sosok={sosok}&page={page}"
        try:
            r=requests.get(url, headers=headers, timeout=20)
            log(f"Naver {market} page {page} {r.status_code} len={len(r.text)}")
            if r.status_code!=200: break
            # 종목코드 추출: /item/main.naver?code=005930
            codes=re.findall(r"code=(\d{6})", r.text)
            # 중복 제거, 순서 유지
            uniq=[]
            for c in codes:
                if c not in uniq: uniq.append(c)
            log(f"Naver {market} page {page} 코드 {len(uniq)}개")
            if not uniq: break
            # HTML에서 이름-코드 매핑 추출 먼저
            pairs=re.findall(r'code=(\d{6})[^>]*>([^<]+)</a>', r.text)
            name_to_code={}
            for code, name in pairs:
                name=name.strip()
                name_to_code[name]=code
                if code not in tickers:
                    tickers[code]={"name":name,"market":market,"cap":0,"shares":0}
            # pandas로 표 파싱해서 시가총액 채우기
            try:
                dfs=pd.read_html(r.text, header=0)
                for df in dfs:
                    cols=[str(c).strip() for c in df.columns]
                    if "종목명" not in cols: continue
                    df.columns=cols
                    for _, row in df.iterrows():
                        try:
                            nm=str(row.get("종목명","")).strip()
                            if nm not in name_to_code: continue
                            code=name_to_code[nm]
                            # Naver 표 시가총액은 백만원 단위 -> 원 단위 = *1,000,000
                            cap_raw=row.get("시가총액","")
                            cap=clean_int(cap_raw)*1000000
                            # 상장주식수 표에도 있음
                            sh_raw=row.get("상장주식수","") if "상장주식수" in cols else ""
                            sh=clean_int(sh_raw)
                            if code in tickers:
                                if cap: tickers[code]["cap"]=cap
                                if sh: tickers[code]["shares"]=sh
                        except: pass
            except Exception as e:
                log(f"Naver {market} page {page} 표 파싱 FAIL {e}")
            log(f"Naver {market} 누적 {len(tickers)}개")
            # 다음 페이지가 있는지: 페이지 네비게이션
            if f"page={page+1}" not in r.text and page>=2:
                # 마지막 페이지인지 확인: 다음 페이지 링크가 없으면 종료
                # Naver는 page 파라미터로 계속 넘어가도 빈 페이지가 나옴, 빈 페이지면 종료
                pass
            if len(uniq)==0:
                break
            page+=1
            if page>50: break
            time.sleep(0.3)
        except Exception as e:
            log(f"Naver {market} page {page} 예외 {e}"); log(traceback.format_exc()); break
    return tickers

def fetch_one_ticker(code):
    # Naver siseJson: [날짜, 시가, 고가, 저가, 종가, 거래량]
    import requests
    url=f"https://api.finance.naver.com/siseJson.naver?symbol={code}&timeframe=day&count=2&requestType=0"
    headers={"User-Agent":"Mozilla/5.0","Referer":"https://finance.naver.com/"}
    r=requests.get(url, headers=headers, timeout=15)
    if r.status_code!=200: return None
    txt=r.text.strip()
    # 응답이 [[...],[...]] 형태
    try:
        data=json.loads(txt)
    except:
        # 앞에 불필요한 문자 제거
        try:
            s=txt[txt.find("[["):txt.rfind("]]")+2]
            data=json.loads(s)
        except: return None
    if not data or len(data)<1: return None
    # 마지막이 오늘 (또는 최근 거래일)
    # data[0]은 헤더일 수 있음: ["날짜","시가",...]
    rows=[x for x in data if isinstance(x, list) and len(x)>=6 and isinstance(x[0], str) and x[0].isdigit()]
    if not rows: return None
    last=rows[-1]
    prev=rows[-2] if len(rows)>=2 else None
    # last: [날짜(YYYYMMDD), 시가, 고가, 저가, 종가, 거래량]
    try:
        o=clean_int(last[1]); h=clean_int(last[2]); l=clean_int(last[3]); c=clean_int(last[4]); v=clean_int(last[5])
        # 등락률: 전일 종가 대비
        chg=0.0
        if prev:
            pc=clean_int(prev[4])
            if pc: chg=(c-pc)/pc*100
        return {"date":last[0],"open":o,"high":h,"low":l,"close":c,"volume":v,"change_rate":chg}
    except Exception as e:
        return None

def fetch_kospi200():
    # Naver 신 API 시도
    import requests
    urls=[
        "https://api.stock.naver.com/index/KPI200/constituents?isDesktop=true",
        "https://finance.naver.com/api/sise/kospi200.naver",
    ]
    for url in urls:
        try:
            r=requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=15)
            log(f"KOSPI200 시도 {url} {r.status_code} len={len(r.text)} 앞200={r.text[:200]!r}")
            if r.status_code==200 and "005930" in r.text:
                codes=set(re.findall(r'"(?:itemCode|code)"\s*:\s*"(\d{6})"', r.text))
                if not codes:
                    codes=set(re.findall(r'(\d{6})', r.text))
                log(f"KOSPI200 후보 {len(codes)}개")
                # 150~250개면 성공으로 간주
                if 150 <= len(codes) <= 300:
                    return codes
        except Exception as e:
            log(f"KOSPI200 시도 FAIL {e}")
    log("KOSPI200 못 가져옴 - False로 진행")
    return set()

def main():
    try:
        log(f"START {TODAY} / {YYYYMMDD} - Naver 전용")
        rows=[]
        for market in ["KOSPI","KOSDAQ"]:
            tickers=fetch_market_sum(market)
            log(f"{market} 종목 {len(tickers)}개 수집, per-ticker OHLCV 시작")
            cnt=0; ok=0
            for code, info in tickers.items():
                cnt+=1
                if cnt%200==0: log(f"{market} {cnt}/{len(tickers)} 진행중, 성공 {ok}개")
                try:
                    ohlcv=fetch_one_ticker(code)
                    if not ohlcv: continue
                    # 시가총액은 Naver 표에서 못 가져오면 종가*거래량으로 추정하지 않고 0, 앱에서 cap/close로 역산 가능하지만 일단 0
                    # 거래대금 = 종가 * 거래량 (추정)
                    rows.append({"code":code,"name":info["name"],"market":market,"is_kospi200":False,
                        "open":ohlcv["open"],"high":ohlcv["high"],"low":ohlcv["low"],"close":ohlcv["close"],
                        "volume":ohlcv["volume"],"amount":ohlcv["close"]*ohlcv["volume"],"change_rate":ohlcv["change_rate"],
                        "market_cap":info.get("cap",0),"shares":info.get("shares",0),"division":""})
                    ok+=1
                except Exception as e:
                    continue
                if cnt%50==0: time.sleep(0.1)
            log(f"{market} 완료 성공 {ok}/{len(tickers)}")
        log(f"전종목 {len(rows)}개")
        if not rows:
            log("데이터 없음")
            return
        k200=fetch_kospi200()
        for r in rows: r["is_kospi200"]=r["code"] in k200
        log(f"KOSPI200 표시 {sum(1 for r in rows if r['is_kospi200'])}개")
        # 지수: Naver siseJson으로 KOSPI, KOSDAQ, KOSPI200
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
