import os, json, sys, argparse, datetime, requests, concurrent.futures

KST = datetime.timezone(datetime.timedelta(hours=9))
HEADERS = {"User-Agent": "Mozilla/5.0"}
BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")

def log(msg):
    print(msg, flush=True)

def get_kst_today():
    return datetime.datetime.now(KST).date()

def yahoo_symbol(code):
    code = str(code).strip().zfill(6)
    return code

def fetch_history(code, target_date):
    # target_date까지 90일치 야후 일봉만 가져와. 종가, 거래량 둘 다 같은 일봉에서 가져와서 기준이 안 틀어져.
    try:
        sym = yahoo_symbol(code)
        for suffix in [".KS", ".KQ"]:
            try:
                end_dt = datetime.datetime.combine(target_date + datetime.timedelta(days=1), datetime.time(0, 0), tzinfo=KST)
                start_dt = end_dt - datetime.timedelta(days=95)
                p1 = int(start_dt.timestamp())
                p2 = int(end_dt.timestamp())
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}{suffix}?period1={p1}&period2={p2}&interval=1d"
                r = requests.get(url, headers=HEADERS, timeout=8)
                j = r.json()
                res = j.get("chart", {}).get("result", [])
                if not res:
                    continue
                ts = res[0].get("timestamp", []) or []
                q = res[0].get("indicators", {}).get("quote", [{}])[0]
                closes = q.get("close", []) or []
                vols = q.get("volume", []) or []
                rows = []
                for t, c, v in zip(ts, closes, vols):
                    if t is None or c is None:
                        continue
                    d = datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc) + datetime.timedelta(hours=9)
                    rows.append({"date": d.strftime("%Y-%m-%d"), "close": float(c), "volume": float(v or 0)})
                # target_date까지만 자르기
                rows = [x for x in rows if x["date"] <= target_date.isoformat()]
                if len(rows) >= 65 and rows[-1]["date"] == target_date.isoformat():
                    return rows
                # 오늘 일봉이 아직 안 들어온 경우: 마지막 날짜가 target이 아니면 실패로 처리
                if rows and rows[-1]["date"] != target_date.isoformat():
                    return []
                return rows
            except:
                continue
    except:
        return []
    return []

def ma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n

def check_patterns(code, name, rows, is_kospi200):
    if len(rows) < 65:
        return None
    closes = [x["close"] for x in rows]
    vols = [x["volume"] for x in rows]
    today_close = closes[-1]
    prev_close = closes[-2]
    if prev_close == 0:
        return None
    change = (today_close - prev_close) / prev_close * 100
    vol_avg20 = sum(vols[-21:-1]) / 20 if len(vols) >= 21 else 0
    vol_ratio = (vols[-1] / vol_avg20) if vol_avg20 else 0
    ma10 = ma(closes, 10)
    ma20 = ma(closes, 20)
    ma60 = ma(closes, 60)
    # P3: 하락추세 중에 이중바닥을 형성하고 상승
    # 조건: 60>20>10, 두 바닥 간격 20일, 두번째 바닥 1%+ 높음, 중간 고점 돌파, 당일 +3%+, 거래량 1.5배+
    try:
        # 최근 60일에서 두 바닥 찾기: 최근 40일 안에서 가장 낮은 날을 2번째 바닥으로 보고, 그보다 20일 전후에서 1번째 바닥 찾기
        recent = closes[-40:]
        # 2번째 바닥: 최근 15일 중 최저
        idx2_rel = min(range(len(recent)-15, len(recent)), key=lambda i: recent[i])
        bottom2 = recent[idx2_rel]
        # 1번째 바닥: 2번째 바닥보다 15~30일 전에 있는 최저
        search_start = max(0, idx2_rel - 30)
        search_end = max(0, idx2_rel - 15)
        if search_end > search_start:
            idx1_rel = min(range(search_start, search_end), key=lambda i: recent[i])
            bottom1 = recent[idx1_rel]
            gap = idx2_rel - idx1_rel
            mid_high = max(recent[idx1_rel:idx2_rel+1]) if idx2_rel > idx1_rel else 0
            trend_ok = (ma60 is not None and ma20 is not None and ma10 is not None and ma60 > ma20 > ma10)
            gap_ok = (gap >= 15 and gap <= 35)
            second_higher_ok = (bottom2 >= bottom1 * 1.01)
            breakout_ok = (today_close > mid_high) if mid_high else False
            plus3_ok = (change >= 3.0)
            vol_ok = (vol_ratio >= 1.5)
            if trend_ok and gap_ok and second_higher_ok and breakout_ok and plus3_ok and vol_ok:
                return {"code": code, "name": name, "pattern": "P3", "pattern_name": "쌍바닥 형성 후 상승", "score": 85, "close": int(round(today_close)), "change_rate": round(change, 2), "volume_ratio": round(vol_ratio, 2), "is_kospi200": is_kospi200, "reason": f"이중바닥 돌파, 60>20>10, 간격 {gap}일, 거래량 {vol_ratio:.1f}배"}
    except:
        pass
    # P1: 횡보 후 장대양봉
    try:
        last30 = closes[-31:-1]
        if last30:
            box_high = max(last30)
            box_low = min(last30)
            box_range = (box_high - box_low) / box_low * 100 if box_low else 999
            if box_range <= 12 and change >= 3.0 and vol_ratio >= 2.0 and today_close > box_high:
                return {"code": code, "name": name, "pattern": "P1", "pattern_name": "횡보 후 장대양봉", "score": 72, "close": int(round(today_close)), "change_rate": round(change, 2), "volume_ratio": round(vol_ratio, 2), "is_kospi200": is_kospi200, "reason": f"30일 박스 돌파, 거래량 {vol_ratio:.1f}배"}
    except:
        pass
    # P2: 전고점 돌파 후 N자형
    try:
        high60 = max(closes[-61:-1]) if len(closes) >= 61 else 0
        if high60 and today_close > high60 and change >= 2.0:
            # 눌림이 있었는지: 최근 10일 중 한 번이라도 3% 이상 눌렸는지
            pull = min(closes[-11:-1]) if len(closes) >= 11 else today_close
            if pull < high60 * 0.98:
                return {"code": code, "name": name, "pattern": "P2", "pattern_name": "전고점 돌파 후 N자형 상승", "score": 78, "close": int(round(today_close)), "change_rate": round(change, 2), "volume_ratio": round(vol_ratio, 2), "is_kospi200": is_kospi200, "reason": "전고점 돌파 후 N자형"}
    except:
        pass
    # P4: 볼린저 스퀴즈
    try:
        if len(closes) >= 20:
            import statistics
            m20 = sum(closes[-20:]) / 20
            sd = statistics.pstdev(closes[-20:])
            upper = m20 + 2 * sd
            lower = m20 - 2 * sd
            width = (upper - lower) / m20 * 100 if m20 else 999
            prev_width_vals = []
            for i in range(5):
                seg = closes[-25+i:-5+i] if len(closes) >= 25 else []
                if len(seg) >= 20:
                    mm = sum(seg[-20:]) / 20
                    sdd = statistics.pstdev(seg[-20:])
                    prev_width_vals.append((mm + 2*sdd - (mm - 2*sdd)) / mm * 100 if mm else 999)
            avg_prev_width = sum(prev_width_vals) / len(prev_width_vals) if prev_width_vals else width
            if width < avg_prev_width * 0.9 and today_close > upper:
                return {"code": code, "name": name, "pattern": "P4", "pattern_name": "볼린저 스퀴즈", "score": 76, "close": int(round(today_close)), "change_rate": round(change, 2), "volume_ratio": round(vol_ratio, 2), "is_kospi200": is_kospi200, "reason": "볼린저 밴드 축소 후 상단 돌파"}
    except:
        pass
    # P5: 엔벨로프 하단 반등, KOSPI200만
    try:
        if is_kospi200 and len(closes) >= 20:
            m20 = sum(closes[-20:]) / 20
            lower_env = m20 * 0.92
            upper_env = m20 * 1.08
            # 최근 5일 중 하단에 닿은 적 있고 오늘 반등
            touched = any(c <= lower_env * 1.02 for c in closes[-6:-1])
            if touched and today_close > prev_close and change >= 1.5 and today_close > lower_env:
                return {"code": code, "name": name, "pattern": "P5", "pattern_name": "엔벨로프 하단 반등", "score": 70, "close": int(round(today_close)), "change_rate": round(change, 2), "volume_ratio": round(vol_ratio, 2), "is_kospi200": is_kospi200, "reason": "엔벨로프 하단 반등"}
    except:
        pass
    return None

def load_krx_list():
    for p in [os.path.join(DATA_DIR, "krx_list.csv"), os.path.join(BASE, "krx_list.csv")]:
        if os.path.exists(p):
            import csv
            out = []
            with open(p, encoding="utf-8-sig") as f:
                r = csv.DictReader(f)
                for row in r:
                    code = (row.get("code") or row.get("종목코드") or row.get("Code") or "").strip()
                    name = (row.get("name") or row.get("종목명") or row.get("Name") or "").strip()
                    market = (row.get("market") or row.get("시장") or "").strip()
                    if code and name:
                        out.append({"code": code, "name": name, "is_kospi200": ("KOSPI200" in market or "200" in market)})
            if out:
                return out
    log("krx_list.csv 없음")
    return []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    args = ap.parse_args()
    if args.date:
        target = datetime.datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        target = get_kst_today()
    now_kst = datetime.datetime.now(KST)
    # 장 마감 전(15:35 이전)에 오늘 날짜로 돌리면 0개로 덮지 않고 그냥 멈춰. 이게 오늘 오후 수동 0개 사고의 원인 차단이야.
    if not args.date and now_kst.time() < datetime.time(15, 35) and target == get_kst_today():
        log(f"장 마감 전({now_kst.strftime('%H:%M')} KST)이라 저장 안 하고 멈춤. 17:10 스케줄이 저장함.")
        return
    # 주말이면 전날 거래일로
    if target.weekday() >= 5:
        while target.weekday() >= 5:
            target -= datetime.timedelta(days=1)
        log(f"주말이라 {target} 로 계산")
    krx = load_krx_list()
    if not krx:
        log("종목 리스트 없음, 저장 안 함")
        return
    log(f"계산 날짜 {target}, 종목 {len(krx)}개")
    found = []
    failed = 0
    def work(item):
        rows = fetch_history(item["code"], target)
        if not rows:
            return None
        return check_patterns(item["code"], item["name"], rows, item["is_kospi200"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(work, krx):
            if res:
                found.append(res)
            else:
                failed += 1
    # 야후가 절반 이상 막히면 0개로 저장 안 함. 초록 0개 가짜 결과를 막는 장치야.
    if len(krx) > 100 and len(found) == 0 and failed > len(krx) * 0.7:
        log(f"야후 실패 {failed}/{len(krx)} 너무 많아서 저장 안 함. 다음 실행 때 다시 시도.")
        return
    found = sorted(found, key=lambda x: (x["pattern"], -x["score"]))
    counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for s in found:
        if s["pattern"] in counts:
            counts[s["pattern"]] += 1
    log(f"발견 {len(found)}개 counts {counts}")
    os.makedirs(DATA_DIR, exist_ok=True)
    result = {"date": target.isoformat(), "stocks": found, "total": len(found), "counts": counts}
    with open(os.path.join(DATA_DIR, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    # history, details 업데이트: 같은 날짜는 덮어쓰기, 다른 날짜는 유지, 0개로 덮어도 이전 날짜는 안 지움
    hist_path = os.path.join(DATA_DIR, "discovery_history.json")
    hist = []
    if os.path.exists(hist_path):
        try:
            with open(hist_path, encoding="utf-8") as f:
                hist = json.load(f)
        except:
            hist = []
    hist = [h for h in hist if h.get("date") != target.isoformat()]
    hist.append({"date": target.isoformat(), "total": len(found), "counts": counts, "stocks": found})
    hist = sorted(hist, key=lambda x: x.get("date", ""))
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)
    det_path = os.path.join(DATA_DIR, "discovery_details.json")
    det = []
    if os.path.exists(det_path):
        try:
            with open(det_path, encoding="utf-8") as f:
                det = json.load(f)
        except:
            det = []
    det = [d for d in det if d.get("date") != target.isoformat()]
    det.append({"date": target.isoformat(), "total": len(found), "counts": counts, "stocks": found})
    det = sorted(det, key=lambda x: x.get("date", ""))
    with open(det_path, "w", encoding="utf-8") as f:
        json.dump(det, f, ensure_ascii=False, indent=2)
    log("저장 완료")

if __name__ == "__main__":
    main()
