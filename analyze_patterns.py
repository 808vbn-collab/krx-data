# analyze_patterns.py - data/*.json을 읽어서 패턴 찾는 코드
# collect.py는 건드리지 않고, 이 파일만 새로 만듦
import json, os, glob, csv, traceback

def load_dates():
    # manifest.json이 있으면 그걸 먼저 씀, 없으면 data 폴더에서 직접 찾음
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
        # index_파일, manifest, result는 제외
        if name.startswith("index_") or name in ["manifest.json", "index_manifest.json", "result.json"]:
            continue
        dates.append(name.replace(".json", ""))
    return sorted(dates)

def main():
    try:
        os.makedirs("data", exist_ok=True)
        dates = load_dates()
        print(f"날짜 목록 {len(dates)}개: {dates[-5:] if dates else []}")
        if not dates:
            print("data/*.json이 없음")
            json.dump({"date": "", "count": 0, "results": []}, open("data/result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            return

        latest = dates[-1]
        # 종목별로 날짜순 기록 모으기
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

            closes = [d["close"] for d in days]
            highs = [d["high"] for d in days]
            lows = [d["low"] for d in days]
            volumes = [d["volume"] for d in days]
            change = today.get("change_rate", 0)

            last20_vol = volumes[-20:]
            avg_vol = sum(last20_vol) / len(last20_vol) if last20_vol else 0
            vol_ratio = round(today["volume"] / avg_vol, 2) if avg_vol > 0 else 0

            patterns = []

            # 패턴 1. 20일 신고가 돌파
            if len(days) >= 5:
                max_high_20 = max(highs[-20:-1]) if len(highs) >= 2 else 0
                if today["close"] >= max_high_20 and change > 0:
                    patterns.append({
                        "code": "BREAKOUT",
                        "name": "20일 신고가 돌파",
                        "reason": f"오늘 종가 {today['close']:,}원이 최근 20일 중 가장 높습니다. 전일 고점 {max_high_20:,}원을 넘어서며 신고가를 새로 썼고, 오늘 {change:+.2f}% 올랐습니다. 매수세가 강하게 들어온 자리입니다.",
                        "score": 30
                    })

            # 패턴 2. 거래량 폭발 + 상승
            if vol_ratio >= 2.0 and change >= 2.0:
                patterns.append({
                    "code": "VOLUME",
                    "name": "거래량 폭발 상승",
                    "reason": f"오늘 거래량 {today['volume']:,}주가 평균 {avg_vol:,.0f}주의 {vol_ratio}배로 폭발했습니다. 거래량이 터지면서 {change:+.2f}% 올랐기 때문에, 단기 관심 종목으로 볼 수 있습니다.",
                    "score": 25
                })

            # 패턴 3. 3일 연속 상승
            if len(days) >= 3:
                last3 = days[-3:]
                if all(d["change_rate"] > 0 for d in last3) and last3[0]["close"] < last3[1]["close"] < last3[2]["close"]:
                    total = sum(d["change_rate"] for d in last3)
                    patterns.append({
                        "code": "UP3",
                        "name": "3일 연속 상승",
                        "reason": f"3일 연속 올랐습니다. 3일간 합계 {total:+.2f}% 상승했고, 거래량도 {last3[0]['volume']:,}주 -> {last3[1]['volume']:,}주 -> {last3[2]['volume']:,}주로 흘렀습니다. 추세가 이어지는 중입니다.",
                        "score": 20
                    })

            # 패턴 4. 눌림목 후 반등
            if len(days) >= 10:
                high_10ago = max(highs[-10:-3]) if len(highs) >= 10 else 0
                low_3ago = min(lows[-4:-1]) if len(lows) >= 4 else 0
                if high_10ago > 0 and low_3ago > 0:
                    drop = (low_3ago - high_10ago) / high_10ago * 100
                    if drop <= -5 and change >= 2 and today["close"] > today["open"]:
                        patterns.append({
                            "code": "PULLBACK",
                            "name": "눌림목 후 반등",
                            "reason": f"최근 고점 {high_10ago:,}원에서 저점 {low_3ago:,}원까지 {drop:.1f}% 눌렸다가, 오늘 {change:+.2f}% 반등하며 양봉으로 마감했습니다. 눌림목에서 다시 올라타는 자리로 볼 수 있습니다.",
                            "score": 20
                        })

            # 패턴 5. 20일 저점 근처 반등
            if len(days) >= 10:
                min_low_20 = min(lows[-20:])
                if min_low_20 > 0 and today["low"] <= min_low_20 * 1.02 and change >= 1 and today["close"] > today["open"]:
                    patterns.append({
                        "code": "BOTTOM",
                        "name": "저점 근처 반등",
                        "reason": f"오늘 저가 {today['low']:,}원이 최근 20일 최저가 {min_low_20:,}원 근처까지 닿았다가, {change:+.2f}% 오르며 양봉으로 끝났습니다. 바닥에서 반등이 나온 자리입니다.",
                        "score": 15
                    })

            for p in patterns:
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
                    "change_rate": change,
                    "volume_ratio": vol_ratio,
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
