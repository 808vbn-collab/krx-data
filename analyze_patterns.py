# analyze_patterns.py - 최종 5개 패턴, 패턴6 삭제
# P1 횡보 후 장대양봉 / P2 N자 / P3 쌍바닥 / P4 볼린저 스퀴즈 / P5 엔벨로프 하단 반등(KOSPI200만)
import json, os, glob, csv, traceback, math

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

def calc_std(arr):
    if len(arr) < 2:
        return 0
    m = avg(arr)
    var = sum((x - m) ** 2 for x in arr) / len(arr)
    return math.sqrt(var)

def calc_rsi(closes, period=14):
    if len(closes) < period + 1:
        return 50
    gains = []
    losses = []
    for i in range(len(closes)-period, len(closes)):
        diff = closes[i] - closes[i-1]
        if diff > 0:
            gains.append(diff)
            losses.append(0)
        else:
            gains.append(0)
            losses.append(-diff)
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

# ---------- [패턴1] 횡보 후 장대양봉 ----------
def check_p1(days):
    today = days[-1]
    if len(days) < 31:
        return None
    sideways_score = 0
    sideways_days = 0
    sideways_range = 0
    for period, score in [(30, 35), (20, 30), (10, 20)]:
        window = days[-(period+1):-1]
        if len(window) < period:
            continue
        max_h = max(d["high"] for d in window)
        min_l = min(d["low"] for d in window)
        if min_l <= 0:
            continue
        rng = (max_h - min_l) / min_l * 100
        if rng <= 10:
            sideways_score = score
            sideways_days = period
            sideways_range = rng
            break
    if sideways_score == 0:
        return None
    change = today.get("change_rate", 0)
    if change >= 10 and today["close"] > today["open"]:
        candle_score = 35
    elif change >= 8 and today["close"] > today["open"]:
        candle_score = 25
    else:
        return None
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
    reason = f"[횡보 {sideways_score}점] 최근 {sideways_days}일간 폭 {sideways_range:.1f}% 안에서 옆으로 기었어요. [장대양봉 {candle_score}점] 오늘 {change:+.2f}% 오른 긴 양봉. [거래량 {vol_score}점] 거래량 {vol_ratio:.1f}배예요."
    return {"code": "P1", "name": "횡보 후 장대양봉", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- [패턴2] 전고점 돌파 후 N자형 ----------
def check_p2(days):
    today = days[-1]
    if len(days) < 35:
        return None
    breakout_idx = -1
    breakout_price = 0
    breakout_date = ""
    for i in range(len(days)-6, len(days)-1):
        if i < 30:
            continue
        prev_highs = [d["high"] for d in days[i-30:i]]
        max_prev = max(prev_highs) if prev_highs else 0
        if days[i]["close"] >= max_prev and max_prev > 0:
            breakout_idx = i
            breakout_price = days[i]["close"]
            breakout_date = days[i]["date"]
    if breakout_idx == -1:
        return None
    # 눌림 저가가 돌파가격을 지켜야 해. 아래로 빠지면 탈락
    for j in range(breakout_idx+1, len(days)-1):
        if days[j]["low"] < breakout_price:
            return None
    pullback_ok = False
    pullback_text = ""
    for j in range(breakout_idx+1, len(days)-1):
        closes_up = [d["close"] for d in days[:j+1]]
        ma5 = avg(closes_up[-5:])
        ma10 = avg(closes_up[-10:])
        low = days[j]["low"]
        touch5 = ma5 > 0 and abs(low - ma5) / ma5 <= 0.02
        under5 = ma5 > 0 and low < ma5
        touch10 = ma10 > 0 and abs(low - ma10) / ma10 <= 0.02
        if touch5 or under5 or touch10:
            pullback_ok = True
            pullback_text = f"{days[j]['date']}에 저가 {low:,}원이 5일선 {ma5:,.0f}원, 10일선 {ma10:,.0f}원 근처까지 눌림"
            break
    if not pullback_ok:
        return None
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
    else:
        return None
    total = 25 + 25 + re_score
    reason = f"[돌파 25점] {breakout_date}에 {breakout_price:,}원으로 30일 최고가 돌파. [눌림 25점] {pullback_text}했고, 저가가 돌파가격 {breakout_price:,}원을 지켰어요. [재상승 {re_score}점] 오늘 다시 5일선 {ma5_before:,.0f}원을 넘어 {today['close']:,}원, 거래량 {vol_ratio:.1f}배예요."
    return {"code": "P2", "name": "전고점 돌파 후 N자형 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- [패턴3] 쌍바닥 후 상승 ----------
def check_p3(days):
    today = days[-1]
    if len(days) < 60:
        return None
    closes_before = [d["close"] for d in days[:-1]]
    ma10 = avg(closes_before[-10:])
    ma20 = avg(closes_before[-20:])
    ma30 = avg(closes_before[-30:])
    # 30일 이상 하향추세: 30일 종가 > 20일 종가 > 10일 종가
    if not (ma30 > ma20 > ma10):
        return None
    left_window = days[-60:-30]
    right_window = days[-30:-1]
    left_bottom = min(left_window, key=lambda d: d["low"])
    right_bottom = min(right_window, key=lambda d: d["low"])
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
    if right_bottom["low"] <= left_bottom["low"]:
        return None
    # 두 번째 바닥 거래량이 첫 번째보다 적어야 해
    if right_bottom["volume"] >= left_bottom["volume"]:
        return None
    between = days[left_idx:right_idx+1]
    mid_high = max([d["high"] for d in between]) if between else 0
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
    reason = f"[쌍바닥 30점] 하향추세(30일 {ma30:,.0f} > 20일 {ma20:,.0f} > 10일 {ma10:,.0f}) 중에 {left_bottom['date']} {left_bottom['low']:,}원, {right_bottom['date']} {right_bottom['low']:,}원으로 오른쪽이 더 높아요. 간격 {right_idx-left_idx}일, 두 번째 바닥 거래량이 더 적어요. [돌파 40점] 사이 고점 {mid_high:,}원을 오늘 {today['close']:,}원으로 돌파. [거래량 {vol_score}점] {vol_ratio:.1f}배예요."
    return {"code": "P3", "name": "쌍바닥 후 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- [패턴4] 볼린저 스퀴즈 돌파 ----------
def check_p4(days):
    today = days[-1]
    if len(days) < 35:
        return None
    # 스퀴즈: 20일 이상 축소유지, 밴드폭 10% 이내
    bandwidths = []
    for idx in range(len(days)-20, len(days)-1):
        closes = [d["close"] for d in days[idx-19:idx+1]] if idx >= 19 else []
        if len(closes) < 20:
            continue
        ma = avg(closes)
        sd = calc_std(closes)
        upper = ma + 2 * sd
        lower = ma - 2 * sd
        bw = (upper - lower) / ma * 100 if ma > 0 else 999
        bandwidths.append(bw)
    if len(bandwidths) < 20:
        return None
    min_bw = min(bandwidths)
    avg_bw = avg(bandwidths)
    narrow_days = sum(1 for bw in bandwidths if bw <= 10)
    if not (min_bw <= 10 and avg_bw <= 10 and narrow_days >= 15):
        return None
    squeeze_score = 30
    # 상단 돌파 +1% 이상, 다음 날도 상단 위에 있어야 해 / 또는 상단까지 눌렸다가 다시 오르기
    closes_before_today = [d["close"] for d in days[:-1]][-20:]
    ma20_today = avg(closes_before_today)
    sd20_today = calc_std(closes_before_today)
    upper_today = ma20_today + 2 * sd20_today
    closes_before_yest = [d["close"] for d in days[:-2]][-20:]
    ma20_yest = avg(closes_before_yest)
    sd20_yest = calc_std(closes_before_yest)
    upper_yest = ma20_yest + 2 * sd20_yest
    yest = days[-2]
    breakout_yest = yest["close"] >= upper_yest * 1.01
    hold_today = today["close"] >= upper_today
    pullback_yest = upper_yest > 0 and abs(yest["low"] - upper_yest) / upper_yest <= 0.02
    rerise_today = today["close"] >= upper_today * 1.01
    if (breakout_yest and hold_today) or (pullback_yest and rerise_today):
        break_score = 30
        strength = (today["close"] - upper_today) / upper_today * 100 if upper_today > 0 else 0
    else:
        return None
    # 거래량
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 2:
        vol_score = 25
    elif vol_ratio >= 1.5:
        vol_score = 20
    else:
        return None
    # 캔들 고가 근처 양봉
    if today["high"] > today["low"]:
        pos = (today["close"] - today["low"]) / (today["high"] - today["low"])
    else:
        pos = 0
    if pos < 0.6 or today["close"] <= today["open"]:
        return None
    candle_score = 15
    total = squeeze_score + break_score + vol_score + candle_score
    reason = f"[스퀴즈 30점] 최근 20일간 밴드폭 최소 {min_bw:.1f}%, 평균 {avg_bw:.1f}%, 좁은 날 {narrow_days}일로 10% 이내 유지됐어요. [돌파 30점] 어제 상단 {upper_yest:,.0f}원을 뚫고 오늘도 상단 {upper_today:,.0f}원 위에 있어요. 오늘 {today['close']:,}원, {strength:+.1f}%. [거래량 {vol_score}점] {vol_ratio:.1f}배. [마감 15점] 고가 근처 {pos*100:.0f}%에서 양봉으로 닫혔어요."
    return {"code": "P4", "name": "볼린저 스퀴즈 돌파", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- [패턴5] 엔벨로프 하단 반등 ----------
def check_p5(days, is_kospi200):
    if not is_kospi200:
        return None
    today = days[-1]
    if len(days) < 61:
        return None
    closes_before = [d["close"] for d in days[:-1]]
    ma20 = avg(closes_before[-20:])
    ma60 = avg(closes_before[-60:])
    lower = ma20 * 0.85
    if lower <= 0:
        return None
    dist = (today["low"] - lower) / lower * 100
    if abs(dist) > 2:
        return None
    env_score = 30
    # 우량종목: KOSPI200만, 아니면 탈락
    quality_score = 20
    # RSI 30 부근
    closes_all = [d["close"] for d in days]
    rsi = calc_rsi(closes_all, 14)
    if rsi > 35:
        return None
    rsi_score = 20
    # 큰 추세: 60일선이 우상향 중이어야만 해
    if len(closes_before) >= 70:
        ma60_10ago = avg(closes_before[-70:-10])
        if ma60 <= ma60_10ago:
            return None
    else:
        # 기록이 70일이 안 되면, 20일선이 60일선 위에 있는지로 대신 확인
        if ma20 <= ma60:
            return None
    trend_score = 20
    # 반전 캔들, 거래 진정
    vols_last5 = [d["volume"] for d in days[-6:-1]]
    avg_vol5 = avg(vols_last5)
    if today["high"] > today["low"]:
        pos = (today["close"] - today["low"]) / (today["high"] - today["low"])
    else:
        pos = 0
    if not (today["close"] > today["open"] and pos >= 0.6 and today["volume"] < avg_vol5):
        return None
    rev_score = 10
    total = env_score + quality_score + rsi_score + trend_score + rev_score
    reason = f"[엔벨로프 30점] 20일선 {ma20:,.0f}원의 하단 {lower:,.0f}원에 오늘 저가 {today['low']:,}원이 {dist:+.1f}%로 닿았어요. [우량 20점] KOSPI200 종목이에요. [RSI 20점] RSI {rsi:.1f}로 과매도 근처예요. [추세 20점] 60일선 {ma60:,.0f}원이 우상향 중이에요. [반전 10점] 양봉으로 닫히고 거래가 진정됐어요."
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    return {"code": "P5", "name": "엔벨로프 하단 반등", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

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
            checkers = [check_p1, check_p2, check_p3, check_p4]
            for checker in checkers:
                try:
                    p = checker(days)
                except Exception:
                    p = None
                if p is None:
                    continue
                results.append({
                    "date": latest, "code": code, "name": info["name"], "market": info["market"], "is_kospi200": info["is_kospi200"],
                    "close": today["close"], "open": today["open"], "high": today["high"], "low": today["low"], "volume": today["volume"],
                    "change_rate": today.get("change_rate", 0), "volume_ratio": p["vol_ratio"],
                    "pattern_code": p["code"], "pattern_name": p["name"], "reason": p["reason"], "score": p["score"], "history_days": len(days)
                })
            try:
                p5 = check_p5(days, info["is_kospi200"])
            except Exception:
                p5 = None
            if p5 is not None:
                results.append({
                    "date": latest, "code": code, "name": info["name"], "market": info["market"], "is_kospi200": info["is_kospi200"],
                    "close": today["close"], "open": today["open"], "high": today["high"], "low": today["low"], "volume": today["volume"],
                    "change_rate": today.get("change_rate", 0), "volume_ratio": p5["vol_ratio"],
                    "pattern_code": p5["code"], "pattern_name": p5["name"], "reason": p5["reason"], "score": p5["score"], "history_days": len(days)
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
