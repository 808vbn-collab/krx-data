# collect.py - 앱에 필요한 거 전부 모으는 최종본
# 앱이 패턴 계산에 쓰는 거: 종가, 시가, 고가, 저가, 거래량, 거래대금,
# 시가총액, 상장주식수, 대비, 등락률, 시장구분, KOSPI200 여부
# + 지수 3개 (KOSPI, KOSDAQ, KOSPI200)
import json, os, datetime
import pandas as pd
from pykrx import stock

TODAY = datetime.date.today().strftime("%Y-%m-%d")
os.makedirs("data", exist_ok=True)

def get_stocks(date_str):
    # 1) 가격 + 거래량 + 거래대금 (전종목 한번에)
    ohlcv = stock.get_market_ohlcv_by_date(date_str, date_str, "ALL")
    ohlcv = ohlcv.reset_index()  # 컬럼: 티커, 시가, 고가, 저가, 종가, 거래량, 거래대금, 등락률

    # 2) 시가총액 + 상장주식수 (전종목 한번에)
    try:
        cap = stock.get_market_cap_by_date(date_str, date_str, "ALL")
        cap = cap.reset_index()  # 컬럼: 티커, 시가총액, 상장주식수 등
    except Exception as e:
        print("시가총액 가져오기 실패", e)
        cap = pd.DataFrame(columns=["티커"])

    # 3) KOSPI200 종목 리스트 (패턴4에서 KOSPI200만 쓸 때 필요)
    try:
        kospi200_set = set(stock.get_market_ticker_list(market="KOSPI200"))
    except Exception:
        kospi200_set = set()
    kospi_set = set(stock.get_market_ticker_list(market="KOSPI"))

    # 4) 합치기
    merged = pd.merge(ohlcv, cap, on="티커", how="left")
    rows = []
    for _, r in merged.iterrows():
        code = str(r["티커"]).zfill(6)
        try:
            name = stock.get_market_ticker_name(code)
        except Exception:
            name = code
        # 대비, 등락률: ohlcv에 등락률이 있으면 쓰고, 없으면 0
        # 대비는 (종가 - 전일종가)인데, pykrx ohlcv에는 직접 없어서 등락률로 역산하거나 0으로 두고 앱에서 전일 종가로 계산
        rows.append({
            "code": code,
            "name": name,
            "market": "KOSPI" if code in kospi_set else "KOSDAQ",
            "is_kospi200": code in kospi200_set,
            "open": int(r["시가"]),
            "high": int(r["고가"]),
            "low": int(r["저가"]),
            "close": int(r["종가"]),
            "volume": int(r["거래량"]),
            "amount": int(r["거래대금"]) if "거래대금" in r else 0,
            "change_rate": float(r["등락률"]) if "등락률" in r and pd.notna(r["등락률"]) else 0.0,
            "market_cap": int(r["시가총액"]) if "시가총액" in r and pd.notna(r["시가총액"]) else 0,
            "shares": int(r["상장주식수"]) if "상장주식수" in r and pd.notna(r["상장주식수"]) else 0,
            # 소속부: pykrx에서 안 줘. 패턴 계산에는 안 써서 빈칸으로 둠. 화면 표시용이라 없어도 발굴은 됨.
            "division": "",
        })
    return rows

def get_index(date_str):
    out = {}
    for name, code in [("KOSPI", "1001"), ("KOSDAQ", "2001"), ("KOSPI200", "1028")]:
        try:
            df = stock.get_index_ohlcv_by_date(date_str, date_str, code)
            if len(df) == 0:
                continue
            r = df.iloc[0]
            out[name] = {
                "open": float(r["시가"]), "high": float(r["고가"]),
                "low": float(r["저가"]), "close": float(r["종가"]),
                "volume": int(r["거래량"]),
                "change_rate": float(r["등락률"]) if "등락률" in r else 0.0,
            }
        except Exception as e:
            print(name, "지수 실패", e)
    return out

def main():
    yyyymmdd = TODAY.replace("-", "")
    stocks = get_stocks(yyyymmdd)
    if not stocks:
        print(f"{TODAY} 휴장일, 스킵")
        return
    index = get_index(yyyymmdd)
    with open(f"data/{TODAY}.json", "w", encoding="utf-8") as f:
        json.dump({"date": TODAY, "count": len(stocks), "rows": stocks}, f, ensure_ascii=False)
    with open(f"data/index_{TODAY}.json", "w", encoding="utf-8") as f:
        json.dump({"date": TODAY, "index": index}, f, ensure_ascii=False)
    for path, val in [("data/manifest.json", TODAY), ("data/index_manifest.json", TODAY)]:
        m = []
        if os.path.exists(path):
            m = json.load(open(path, encoding="utf-8"))
        if val not in m:
            m.append(val)
        m = sorted(m)[-200:]
        json.dump(m, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"saved {TODAY}: stocks {len(stocks)}, index {list(index.keys())}")

if __name__ == "__main__":
    main()
