# analyze_patterns.py - 패턴 7개 버전, 각 100점 만점
# P1 횡보 후 장대양봉 / P2 N자 / P3 쌍바닥 / P4 볼린저 스퀴즈 / P5 일목 구름 / P6 거래폭발+60일 신고가 / P7 엔벨로프 하단 반등(KOSPI200만)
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

# ---------- P1 ----------
def check_p1(days):
    today = days[-1]
    if len(days) < 11:
        return None
    closes_before = [d["close"] for d in days[:-1]]
    ma200 = avg(closes_before[-200:])
    above = today["close"] > ma200 if ma200 > 0 else False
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
    subtype = "추세형: 상승 중 횡보" if above else "바닥반등형: 바닥에서 횡보"
    reason = f"[횡보 {sideways_score}점] 최근 {sideways_days}일간 폭 {sideways_range:.1f}% 안에서 옆으로 기었어요. 200일선 {ma200:,.0f}원보다 {'위' if above else '아래'}에 있어 {subtype}이에요. [장대양봉 {candle_score}점] 오늘 {change:+.2f}% 오른 긴 양봉. [거래량 {vol_score}점] 거래량 {vol_ratio:.1f}배예요."
    return {"code": "P1", "name": "횡보 후 장대양봉", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P2 ----------
def check_p2(days):
    today = days[-1]
    if len(days) < 30:
        return None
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
    reason = f"[돌파 25점] {breakout_date}에 {breakout_price:,}원으로 20일 최고가 돌파. [눌림 25점] {pullback_text}했어요. [재상승 {re_score}점] 오늘 다시 5일선 {ma5_before:,.0f}원을 넘어 {today['close']:,}원, 거래량 {vol_ratio:.1f}배예요."
    return {"code": "P2", "name": "전고점 돌파 후 N자형 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P3 ----------
def check_p3(days):
    today = days[-1]
    if len(days) < 60:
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
    before = days[max(0, left_idx-30):left_idx]
    high_before = max([d["high"] for d in before]) if before else 0
    if high_before <= 0 or (left_bottom["low"] - high_before) / high_before * 100 > -10:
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
    reason = f"[쌍바닥 30점] {left_bottom['date']} {left_bottom['low']:,}원, {right_bottom['date']} {right_bottom['low']:,}원으로 오른쪽이 더 높아요. 간격 {right_idx-left_idx}일. [돌파 40점] 사이 고점 {mid_high:,}원을 오늘 {today['close']:,}원으로 돌파. [거래량 {vol_score}점] {vol_ratio:.1f}배예요."
    return {"code": "P3", "name": "쌍바닥 후 상승", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P4: 볼린저 스퀴즈 돌파 ----------
def check_p4(days):
    today = days[-1]
    if len(days) < 35:
        return None
    # 밴드폭 계산: 최근 15일간 밴드폭
    bandwidths = []
    for idx in range(len(days)-15, len(days)-1):
        closes = [d["close"] for d in days[idx-19:idx+1]] if idx >= 19 else []
        if len(closes) < 20:
            continue
        ma = avg(closes)
        sd = calc_std(closes)
        upper = ma + 2 * sd
        lower = ma - 2 * sd
        bw = (upper - lower) / ma * 100 if ma > 0 else 999
        bandwidths.append(bw)
    if not bandwidths:
        return None
    min_bw = min(bandwidths)
    # 스퀴즈 점수
    if min_bw <= 6:
        squeeze_score = 30
    elif min_bw <= 8:
        squeeze_score = 20
    elif min_bw <= 12:
        squeeze_score = 10
    else:
        return None
    # 오늘 상단 돌파: 어제까지 20일 기준 밴드
    closes_before = [d["close"] for d in days[:-1]][-20:]
    ma20 = avg(closes_before)
    sd20 = calc_std(closes_before)
    upper20 = ma20 + 2 * sd20
    if today["close"] <= upper20:
        return None
    strength = (today["close"] - upper20) / upper20 * 100 if upper20 > 0 else 0
    if strength >= 3:
        break_score = 30
    elif strength >= 1:
        break_score = 20
    else:
        break_score = 10
    # 거래량
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 2:
        vol_score = 25
    elif vol_ratio >= 1.5:
        vol_score = 15
    elif vol_ratio >= 1.2:
        vol_score = 10
    else:
        vol_score = 0
    # 캔들 마감 위치
    if today["high"] > today["low"]:
        pos = (today["close"] - today["low"]) / (today["high"] - today["low"])
    else:
        pos = 0
    if pos >= 0.8 and today["close"] > today["open"]:
        candle_score = 15
    elif pos >= 0.6:
        candle_score = 10
    else:
        candle_score = 0
    total = squeeze_score + break_score + vol_score + candle_score
    reason = f"[스퀴즈 {squeeze_score}점] 최근 밴드폭 최소 {min_bw:.1f}%로 좁아졌어요. [돌파 {break_score}점] 상단밴드 {upper20:,.0f}원을 오늘 {today['close']:,}원으로 {strength:.1f}% 뚫었어요. [거래량 {vol_score}점] {vol_ratio:.1f}배. [마감위치 {candle_score}점] 고가 {today['high']:,}원 중 {pos*100:.0f}% 위치에서 양봉으로 닫혔어요."
    return {"code": "P4", "name": "볼린저 스퀴즈 돌파", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P5: 일목균형표 구름 돌파 ----------
def check_p5(days):
    today = days[-1]
    if len(days) < 52:
        return None
    highs = [d["high"] for d in days]
    lows = [d["low"] for d in days]
    closes = [d["close"] for d in days]
    tenkan = (max(highs[-9:]) + min(lows[-9:])) / 2
    kijun = (max(highs[-26:]) + min(lows[-26:])) / 2
    senkou_a = (tenkan + kijun) / 2
    senkou_b = (max(highs[-52:]) + min(lows[-52:])) / 2
    cloud_top = max(senkou_a, senkou_b)
    cloud_bottom = min(senkou_a, senkou_b)
    # 구름 돌파
    if today["close"] <= cloud_top:
        return None
    if today["low"] > cloud_top:
        cloud_score = 35
    else:
        cloud_score = 25
    # 전환선, 기준선 위
    if today["close"] > tenkan and today["close"] > kijun and tenkan > kijun:
        line_score = 25
    elif today["close"] > tenkan and today["close"] > kijun:
        line_score = 15
    else:
        return None
    # 후행스팬: 오늘 종가가 26일 전 고가보다 위인지
    high_26ago = highs[-27] if len(highs) >= 27 else 0
    close_26ago = closes[-27] if len(closes) >= 27 else 0
    if today["close"] > high_26ago and high_26ago > 0:
        chikou_score = 25
    elif today["close"] > close_26ago:
        chikou_score = 15
    else:
        chikou_score = 0
    # 선행 구름 모양
    thickness = (cloud_top - cloud_bottom) / cloud_bottom * 100 if cloud_bottom > 0 else 0
    if senkou_a > senkou_b and thickness >= 2:
        cloud_shape = 15
    elif senkou_a > senkou_b:
        cloud_shape = 10
    elif thickness >= 1:
        cloud_shape = 5
    else:
        cloud_shape = 0
    total = cloud_score + line_score + chikou_score + cloud_shape
    reason = f"[구름돌파 {cloud_score}점] 구름 상단 {cloud_top:,.0f}원을 오늘 {today['close']:,}원으로 뚫었어요. [전환/기준 {line_score}점] 전환선 {tenkan:,.0f}원, 기준선 {kijun:,.0f}원 위에 있고 전환선이 기준선 위에 있어요. [후행스팬 {chikou_score}점] 오늘 종가가 26일 전 주가보다 위에 있어요. [구름모양 {cloud_shape}점] 선행스팬A {senkou_a:,.0f}원, B {senkou_b:,.0f}원, 두께 {thickness:.1f}%로 상승형 구름이에요."
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    return {"code": "P5", "name": "일목균형표 구름 돌파 삼중 확인", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P6: 거래 폭발 + 60일 신고가 ----------
def check_p6(days):
    today = days[-1]
    if len(days) < 61:
        return None
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    if vol_ratio >= 3:
        vol_score = 40
    elif vol_ratio >= 2:
        vol_score = 30
    elif vol_ratio >= 1.5:
        vol_score = 20
    elif vol_ratio >= 1.2:
        vol_score = 10
    else:
        return None
    # 60일 고가 돌파
    prev_highs = [d["high"] for d in days[-61:-1]]
    max60 = max(prev_highs) if prev_highs else 0
    if today["close"] < max60:
        return None
    strength = (today["close"] - max60) / max60 * 100 if max60 > 0 else 0
    if strength >= 3:
        break_score = 35
    elif strength >= 1:
        break_score = 25
    else:
        break_score = 15
    # 종가 위치
    if today["high"] > today["low"]:
        pos = (today["close"] - today["low"]) / (today["high"] - today["low"])
    else:
        pos = 0
    if pos >= 0.8:
        pos_score = 15
    elif pos >= 0.6:
        pos_score = 10
    else:
        pos_score = 0
    # 추세 정렬
    closes_before = [d["close"] for d in days[:-1]]
    ma20 = avg(closes_before[-20:])
    ma60 = avg(closes_before[-60:])
    if today["close"] > ma20 and today["close"] > ma60:
        trend_score = 10
    elif today["close"] > ma20:
        trend_score = 5
    else:
        trend_score = 0
    total = vol_score + break_score + pos_score + trend_score
    reason = f"[거래량 {vol_score}점] 오늘 거래량 {vol_ratio:.1f}배로 폭발했어요. [60일 돌파 {break_score}점] 60일 고가 {max60:,}원을 {strength:.1f}% 뚫고 {today['close']:,}원으로 마감했어요. [종가위치 {pos_score}점] 고가 근처 {pos*100:.0f}%에서 닫혔어요. [추세 {trend_score}점] 20일선 {ma20:,.0f}원, 60일선 {ma60:,.0f}원 위에 있어요."
    return {"code": "P6", "name": "거래 폭발 + 60일 신고가", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

# ---------- P7: 엔벨로프 하단 반등 (KOSPI200만) ----------
def check_p7(days, is_kospi200):
    if not is_kospi200:
        return None
    today = days[-1]
    if len(days) < 61:
        return None
    closes_before = [d["close"] for d in days[:-1]]
    ma20 = avg(closes_before[-20:])
    ma60 = avg(closes_before[-60:])
    lower = ma20 * 0.85
    # 하단 근접도
    if lower <= 0:
        return None
    dist = (today["low"] - lower) / lower * 100
    if abs(dist) <= 2:
        env_score = 30
    elif abs(dist) <= 5:
        env_score = 20
    elif abs(dist) <= 8:
        env_score = 10
    else:
        return None
    # 급락 폭: 최근 10일 고점 대비
    prev_highs = [d["high"] for d in days[-11:-1]]
    max10 = max(prev_highs) if prev_highs else 0
    drop = (today["low"] - max10) / max10 * 100 if max10 > 0 else 0
    if drop <= -10:
        drop_score = 25
    elif drop <= -7:
        drop_score = 15
    elif drop <= -5:
        drop_score = 10
    else:
        drop_score = 0
    # RSI
    closes_all = [d["close"] for d in days]
    rsi = calc_rsi(closes_all, 14)
    if rsi <= 30:
        rsi_score = 20
    elif rsi <= 35:
        rsi_score = 15
    elif rsi <= 40:
        rsi_score = 10
    else:
        rsi_score = 0
    # 60일선 위
    if today["close"] > ma60:
        ma_score = 15
    else:
        return None
    # 반전 캔들, 거래 진정
    vols_last5 = [d["volume"] for d in days[-6:-1]]
    avg_vol5 = avg(vols_last5)
    if today["high"] > today["low"]:
        pos = (today["close"] - today["low"]) / (today["high"] - today["low"])
    else:
        pos = 0
    if today["close"] > today["open"] and pos >= 0.6 and today["volume"] < avg_vol5:
        rev_score = 10
    elif today["close"] > today["open"] and pos >= 0.6:
        rev_score = 5
    else:
        rev_score = 0
    total = env_score + drop_score + rsi_score + ma_score + rev_score
    reason = f"[엔벨로프 {env_score}점] 20일선 {ma20:,.0f}원의 하단 {lower:,.0f}원에 오늘 저가 {today['low']:,}원이 닿았어요. 거리 {dist:+.1f}%. [급락 {drop_score}점] 최근 고점 {max10:,}원에서 {drop:.1f}% 급락했어요. [RSI {rsi_score}점] RSI {rsi:.1f}로 과매도 근처예요. [60일선 {ma_score}점] 60일선 {ma60:,.0f}원 위에 있어 큰 추세는 살아있어요. [반전 {rev_score}점] 양봉으로 닫히고 거래가 진정됐어요. KOSPI200 종목만 해당돼요."
    vols_before = [d["volume"] for d in days[:-1]][-20:]
    avg_vol = avg(vols_before)
    vol_ratio = today["volume"] / avg_vol if avg_vol > 0 else 0
    return {"code": "P7", "name": "엔벨로프 하단 반등", "score": total, "reason": reason, "vol_ratio": round(vol_ratio, 2)}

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
            checkers = [check_p1, check_p2, check_p3, check_p4, check_p5, check_p6]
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
            # P7은 KOSPI200만
            try:
                p7 = check_p7(days, info["is_kospi200"])
            except Exception:
                p7 = None
            if p7 is not None:
                results.append({
                    "date": latest, "code": code, "name": info["name"], "market": info["market"], "is_kospi200": info["is_kospi200"],
                    "close": today["close"], "open": today["open"], "high": today["high"], "low": today["low"], "volume": today["volume"],
                    "change_rate": today.get("change_rate", 0), "volume_ratio": p7["vol_ratio"],
                    "pattern_code": p7["code"], "pattern_name": p7["name"], "reason": p7["reason"], "score": p7["score"], "history_days": len(days)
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
