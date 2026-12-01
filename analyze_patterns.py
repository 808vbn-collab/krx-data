# analyze_patterns.py - 네가 준 패턴 3개 버전, 100점 만점
# 패턴1 횡보 후 장대양봉 / 패턴2 전고점 돌파 후 N자 / 패턴3 쌍바닥 후 상승
import json, os, glob, csv, traceback

def load_dates():
    if os.path.exists("data/manifest.json"):
        try:
            m = json.load(open("data/manifest.json", encoding="utf-8"))
            m = [d for d in m if isinstance(d, str) and len(d) == 10]
            if m:
                return sorted(m)
        except:
            pass
    files = glob.glob("data/20*.json")
    dates = []
    for f in files:
        name = os.path.basename(f)
        if name.startswith("index_") or name in ["manifest.json", "index_manifest.json", "result.json"]:
            continue
        dates.append(name.replace(".json", ""))
    return sorted(dates)

def avg(arr):
    if not arr:
        return 0
    return sum(arr) / len(arr)

# ---------- 패턴1: 횡보 후 장대양봉 ----------
def check_p1(days):
    today = days[-1]
    if len(days) < 11:
        return None
    closes_before = [d["close"] for d in days[:-1]]
    ma200 = avg(closes_before[-200:])
    above = today["close"] > ma200 if ma200 > 0 else False
    # 횡보 체크: 30일 -> 20일 -> 10일 순서로 긴 것부터 확인
    sideways_score = 0
    sideways_days = 0
    sideways_range = 0
    for period, s_above, s_below in [(30, 35, 20), (20, 30, 15), (10, 20, 10)]:
        if len(days) < period + 1:
            continue
        window = days[-(period+1):-1]
        max_h = max(d["high"] for d in window)
        min_l = min(d["low"] for d in window)
        if min_l <= 0:
            continue
        rng = (max_h - min_l) / min_l * 100
        if rng <= 10:
            sideways_days = period
            sideways_range = rng
            sideways_score = s_above if above else s_below
            break
    if sideways_score == 0:
        return None
    # 장대양봉 체크
    change = today.get("change_rate", 0)
    if change >= 10 and today["close"] > today["open"]:
        candle_score = 35
    elif change >= 8 and today["close"] > today["open"]:
        candle_score = 25
    else:
        return None
    # 거래량 체크
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 3:
        vol_score = 30
    elif vol_ratio >= 2:
        vol_score = 20
    else:
        vol_score = 0
    total = sideways_score + candle_score + vol_score
    subtype = "추세형: 상승 중 횡보" if above else "바닥반등형: 바닥에서 횡보"
    reason = f"[횡보 {sideways_score}점] 최근 {sideways_days}일간 고가와 저가 폭이 {sideways_range:.1f}% 안에서 옆으로 기었어요. 200일선 {ma200:,.0f}원보다 {'위' if above else '아래'}에 있어 {subtype}이에요. [장대양봉 {candle_score}점] 오늘 {change:+.2f}% 오른 긴 양봉이 나왔어요. 시가 {today['open']:,}원 -> 종가 {today['close']:,}원. [거래량 {vol_score}점] 오늘 거래량 {today['volume']:,}주가 20일 평균 {avg_vol:,.0f}주의 {vol_ratio:.1f}배예요."
    return {"code": "P1", "name": "횡보 후 장대양봉", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- 패턴2: 전고점 돌파 후 N자형 ----------
def check_p2(days):
    today = days[-1]
    if len(days) < 30:
        return None
    # 돌파 찾기: 오늘 제외하고 최근 5일 안에 20일 최고가 돌파한 날이 있는지
    breakout_idx = -1
    breakout_price = 0
    breakout_date = ""
    for i in range(len(days)-6, len(days)-1):
        if i < 20:
            continue
        prev_highs = [d["high"] for d in days[i-20:i]]
        max_prev = max(prev_highs) if prev_highs else 0
        if days[i]["close"] >= max_prev and max_prev > 0:
            breakout_idx = i
            breakout_price = days[i]["close"]
            breakout_date = days[i]["date"]
    if breakout_idx == -1:
        return None
    # 눌림 체크: 돌파 후 어제까지 5일선이나 10일선을 터치하거나 이탈했는지
    pullback_ok = False
    pullback_text = ""
    for j in range(breakout_idx+1, len(days)-1):
        closes_up = [d["close"] for d in days[:j+1]]
        ma5 = avg(closes_up[-5:])
        ma10 = avg(closes_up[-10:])
        low = days[j]["low"]
        touch5 = ma5 > 0 and abs(low - ma5) / ma5 <= 0.02
        touch10 = ma10 > 0 and abs(low - ma10) / ma10 <= 0.02
        under = (ma5 > 0 and low < ma5) or (ma10 > 0 and low < ma10)
        if touch5 or touch10 or under:
            pullback_ok = True
            pullback_text = f"{days[j]['date']}에 저가 {low:,}원이 5일선 {ma5:,.0f}원, 10일선 {ma10:,.0f}원 근처까지 눌림"
            break
    if not pullback_ok:
        return None
    # 재상승 체크: 오늘 다시 5일선 위로 올라왔는지
    closes_before = [d["close"] for d in days[:-1]]
    ma5_before = avg(closes_before[-5:])
    if today["close"] <= ma5_before:
        return None
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 2:
        re_score = 50
    elif vol_ratio >= 1.5:
        re_score = 30
    elif vol_ratio >= 1.2:
        re_score = 15
    else:
        return None
    total = 25 + 25 + re_score
    reason = f"[돌파 25점] {breakout_date}에 {breakout_price:,}원으로 20일 이상 최고가를 돌파했어요. [눌림 25점] 돌파 후 {pullback_text}했어요. [재상승 {re_score}점] 오늘 다시 5일선 {ma5_before:,.0f}원을 넘어 {today['close']:,}원으로 올라왔고, 거래량이 20일 평균의 {vol_ratio:.1f}배로 늘었어요."
    return {"code": "P2", "name": "전고점 돌파 후 N자형 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- 패턴3: 쌍바닥 후 상승 ----------
def check_p3(days):
    today = days[-1]
    if len(days) < 60:
        return None
    # 왼쪽 바닥: 60일 전~30일 전 중 최저가, 오른쪽 바닥: 30일 전~어제 중 최저가
    left_window = days[-60:-30]
    right_window = days[-30:-1]
    left_bottom = min(left_window, key=lambda d: d["low"])
    right_bottom = min(right_window, key=lambda d: d["low"])
    # 위치 찾기
    left_idx = -1
    right_idx = -1
    for idx, d in enumerate(days):
        if d["date"] == left_bottom["date"]:
            left_idx = idx
        if d["date"] == right_bottom["date"]:
            right_idx = idx
    if left_idx == -1 or right_idx == -1:
        return None
    if right_idx - left_idx < 7:
        return None
    # 오른쪽 바닥이 왼쪽 바닥보다 높아야 함
    if right_bottom["low"] <= left_bottom["low"]:
        return None
    # 30일 이상 하향추세 확인: 왼쪽 바닥보다 10% 이상 높은 고점이 전에 있었는지
    before = days[max(0, left_idx-30):left_idx]
    high_before = max([d["high"] for d in before]) if before else 0
    if high_before <= 0 or (left_bottom["low"] - high_before) / high_before * 100 > -10:
        return None
    # 두 바닥 사이 고점
    between = days[left_idx:right_idx+1]
    mid_high = max([d["high"] for d in between]) if between else 0
    # 돌파 체크: 오늘 종가가 사이 고점을 넘었는지
    if today["close"] <= mid_high:
        return None
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 3:
        vol_score = 30
    elif vol_ratio >= 2:
        vol_score = 20
    elif vol_ratio >= 1.5:
        vol_score = 15
    else:
        return None
    total = 30 + 40 + vol_score
    reason = f"[쌍바닥 형성 30점] {left_bottom['date']} 저가 {left_bottom['low']:,}원, {right_bottom['date']} 저가 {right_bottom['low']:,}원으로 오른쪽 바닥이 더 높아요. 두 바닥 사이 {right_idx-left_idx}일 간격이고, 전에 {high_before:,}원에서 10% 이상 하락한 뒤 만든 바닥이에요. [전고점 돌파 40점] 두 바닥 사이 고점 {mid_high:,}원을 오늘 {today['close']:,}원으로 돌파했어요. [거래량 {vol_score}점] 오늘 거래량이 20일 평균의 {vol_ratio:.1f}배예요."
    return {"code": "P3", "name": "쌍바닥 후 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

def main():
    try:
        os.makedirs("data", exist_ok=True)
        dates = load_dates()
        print(f"날짜 목록 {len(dates)}개: {dates[-5:] if dates else []}")
        if not dates:
            json.dump({"date": "", "count": 0, "results": []}, open("data/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            return
        latest = dates[-1]
        history = {}
        for d in dates:
            path = f"data/{d}.json"
            if not os.path.exists(path):
                continue
            data = json.load(open(path, encoding="utf-8"))
            for row in data.get("rows", []):
                code = row.get("code")
                if code not in history:
                    history[code] = {"name": row.get("name", ""), "market": row.get("market", ""), "is_kospi200": row.get("is_kospi200", False), "days": []}
                r = dict(row)
                r["date"] = d
                history[code]["days"].append(r)
                history[code]["name"] = row.get("name", history[code]["name"])
                history[code]["market"] = row.get("market", history[code]["market"])
                history[code]["is_kospi200"] = row.get("is_kospi200", history[code]["is_kospi200"])
        results = []
        for code, info in history.items():
            days = sorted(info["days"], key=lambda x: x["date"])
            if len(days) < 3:
                continue
            today = days[-1]
            if today["date"] != latest:
                continue
            for checker in [check_p1, check_p2, check_p3]:
                try:
                    p = checker(days)
                except Exception as e:
                    p = None
                if p is None:
                    continue
                results.append({
                    "date": latest,
                    "code": code,
                    "name": info["name"],
                    "market": info["market"],
                    "is_kospi200": info["is_kospi200"],
                    "close": today["close"],
                    "open": today["open"],
                    "high": today["high"],
                    "low": today["low"],
                    "volume": today["volume"],
                    "change_rate": today.get("change_rate", 0),
                    "volume_ratio": p["vol_ratio"],
                    "pattern_code": p["code"],
                    "pattern_name": p["name"],
                    "reason": p["reason"],
                    "score": p["score"],
                    "history_days": len(days)
                })
        results = sorted(results, key=lambda x: x["score"], reverse=True)
        print(f"발견 {len(results)}개, 최신일 {latest}")
        json.dump({"date": latest, "count": len(results), "results": results}, open("data/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        if results:
            keys = list(results[0].keys())
            with open("data/result.csv", "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                w.writerows(results)
        else:
            open("data/result.csv", "w", encoding="utf-8-sig").write("date,code,name,pattern_name,reason\n")
        print(f"SAVED result.json {len(results)}개")
    except Exception as e:
        print(f"ERROR {e}")
        print(traceback.format_exc())
        try:
            json.dump({"date": "", "count": 0, "results": []}, open("data/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except:
            pass

if __name__ == "__main__":
    main()
