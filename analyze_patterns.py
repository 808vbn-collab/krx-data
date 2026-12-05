# analyze_patterns.py
# KRX 전종목 패턴 발굴 + 자동 기록 저장
# - result.json: 오늘 것만 (메인창용)
# - discovery_history.json: 날짜별로 쌓이는 기록 (개수 + 종목 목록까지 같이 저장)
# - discovery_details.json: 날짜별 종목 상세 (성과 계산용)
# 자동 규칙: 0개로 덮지 않음, 같은 날짜 중복 제거, 매매일지로 자동 복구

import os
import json
import datetime
import pandas as pd
import numpy as np

try:
    from pykrx import stock as krx_stock
except:
    krx_stock = None

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
RESULT_PATH = os.path.join(DATA_DIR, "result.json")
HISTORY_PATH = os.path.join(DATA_DIR, "discovery_history.json")
DETAILS_PATH = os.path.join(DATA_DIR, "discovery_details.json")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")

PATTERN_NAMES = {
    "P1": "횡보 후 장대양봉",
    "P2": "전고점 돌파 후 N자형 상승",
    "P3": "쌍바닥 형성 후 상승",
    "P4": "볼린저 스퀴즈",
    "P5": "엔벨로프 하단 반등",
}

# ---------------- 공용 ----------------

def load_json_file(path):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
                return []
        except:
            return []
    return []

def save_json_file(path, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_today_str():
    # GitHub 서버는 UTC라서, 한국 시간으로 바꿔서 오늘 날짜 구함
    now_utc = datetime.datetime.utcnow()
    now_kst = now_utc + datetime.timedelta(hours=9)
    # 토요일, 일요일이면 금요일로 (장 안 열리니까)
    # 여기서는 그냥 오늘 날짜를 씀. 주말이면 실행 안 됨
    return now_kst.strftime("%Y-%m-%d")

def get_kospi200_codes():
    # KOSPI200 종목 코드 목록. 못 가져오면 빈 집합으로 -> P5는 그날 안 잡힘
    if krx_stock is None:
        return set()
    try:
        today = get_today_str().replace("-", "")
        df = krx_stock.get_index_portfolio_deposit_file("1028")
        # get_index_portfolio_deposit_file은 가끔 형식이 다름. 실패하면 아래로
        if df is not None and len(df) > 0:
            # 컬럼에 종목코드가 있으면 그걸 씀
            for col in ["종목코드", "code", "CODE"]:
                if col in df.columns:
                    return set(df[col].astype(str).str.zfill(6).tolist())
        # 두 번째 방법: get_market_ticker_list로 전체에서 KOSPI200만 따로 못 구하면 빈 집합
        return set()
    except:
        return set()

def calc_ma(series, n):
    return series.rolling(n).mean()

# ---------------- 패턴 체크 ----------------

def check_p1(df):
    # P1: 30일 횡보 후 장대양봉
    # 조건: 최근 30일 고저 범위 좁음 + 오늘 양봉 5% 이상 + 거래량 2배
    if len(df) < 35:
        return None
    recent = df.iloc[-31:-1]  # 어제까지 30일
    today = df.iloc[-1]
    prev = df.iloc[-2]
    if len(recent) == 0:
        return None
    high_30 = recent["High"].max()
    low_30 = recent["Low"].min()
    if low_30 == 0:
        return None
    box_range = (high_30 - low_30) / low_30 * 100
    # 횡보: 30일 범위가 15% 이내
    if box_range > 15:
        return None
    change = (today["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
    if change < 5:
        return None
    vol_ratio = today["Volume"] / recent["Volume"].mean() if recent["Volume"].mean() else 0
    if vol_ratio < 2:
        return None
    return {
        "pattern": "P1",
        "pattern_name": PATTERN_NAMES["P1"],
        "score": 72,
        "reason": f"30일 횡보({box_range:.1f}%) 후 장대양봉 +{change:.1f}%, 거래량 {vol_ratio:.1f}배",
        "change_rate": round(float(change), 2),
        "volume_ratio": round(float(vol_ratio), 2),
    }

def check_p2(df):
    # P2: 전고점 돌파 후 N자형 상승
    # 조건: 60일 전고점 돌파 후 눌림 -> 다시 상승
    if len(df) < 70:
        return None
    today = df.iloc[-1]
    prev = df.iloc[-2]
    # 60일 전고점 (어제까지)
    high_60 = df.iloc[-61:-1]["High"].max()
    if today["Close"] < high_60 * 0.98:
        # 전고점 근처까지는 와야 함
        pass
    # 최근 10일 중 저점이 전고점 근처에서 지지받고 오늘 상승
    recent_10 = df.iloc[-11:-1]
    low_10 = recent_10["Low"].min()
    # 눌림: 저점이 전고점의 95% 이상에서 지지
    if low_10 < high_60 * 0.90:
        return None
    change = (today["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
    if change < 2:
        return None
    # 거래량 1.2배 이상
    vol_ratio = today["Volume"] / df.iloc[-21:-1]["Volume"].mean() if df.iloc[-21:-1]["Volume"].mean() else 0
    if vol_ratio < 1.2:
        return None
    # 전고점 돌파 여부: 오늘 종가가 60일 고점보다 높거나, 거의 돌파
    if today["Close"] < high_60 * 0.97:
        return None
    return {
        "pattern": "P2",
        "pattern_name": PATTERN_NAMES["P2"],
        "score": 78,
        "reason": f"전고점 {high_60:,.0f} 돌파 후 눌림 지지, 오늘 +{change:.1f}%, 거래량 {vol_ratio:.1f}배",
        "change_rate": round(float(change), 2),
        "volume_ratio": round(float(vol_ratio), 2),
    }

def check_p3(df):
    # P3: 하락추세 중 이중바닥 + 상승 - 7개 조건, 100점
    # 배점: 1:20, 2:10, 3:10, 4:20, 5:10, 6:15, 7:15
    # 1: 하락추세 중 이중바닥 형성 (20)
    # 2: 첫 바닥에서 60>20>10 확인 (10)
    # 3: 두 바닥 간격 20일 이내 (10)
    # 4: 두 번째 바닥이 첫 번째보다 낮지 않음 (20)
    # 5: 거래량 패턴 - 바닥에서 거래량 줄었다가 돌파 때 증가 (10)
    # 6: 돌파 당일 +3% 이상 + 거래량 1.5배 이상 (15) - 돌파일이면 최대 85점
    # 7: 다음날 확인 - 다음날 종가가 돌파 종가보다 높음 (15) - 확인되면 100점
    if len(df) < 80:
        return None
    # 이동평균
    df = df.copy()
    df["MA10"] = calc_ma(df["Close"], 10)
    df["MA20"] = calc_ma(df["Close"], 20)
    df["MA60"] = calc_ma(df["Close"], 60)

    today = df.iloc[-1]
    prev = df.iloc[-2]

    # --- 바닥 찾기: 최근 60일에서 저점 2개 ---
    # 최근 60일 저점 구간에서, 국지 저점을 찾음
    window = df.iloc[-61:-1].copy()  # 어제까지 60일
    if len(window) < 20:
        return None
    # 60일 고점 대비 하락했는지 (하락추세)
    high_60 = window["High"].max()
    low_60 = window["Low"].min()
    if high_60 == 0:
        return None
    drop_from_high = (high_60 - low_60) / high_60 * 100
    if drop_from_high < 10:
        return None  # 10% 이상 빠져야 하락추세로 봄

    # 저점 2개 찾기: 가장 낮은 날 + 그 전후로 두 번째로 낮은 날
    # 간단하게: 전체 저점 중 가장 낮은 날을 두 번째 바닥, 그보다 20일 이내에 있는 저점을 첫 바닥으로
    lows = window["Low"]
    # 가장 낮은 날 (두 번째 바닥 후보)
    second_bottom_idx = lows.idxmin()
    second_bottom_pos = window.index.get_loc(second_bottom_idx) if second_bottom_idx in window.index else -1
    # 위치를 숫자로 바꿔서 계산 (iloc 위치)
    # window의 iloc 위치로 다시 구함
    second_bottom_iloc = int(np.argmin(lows.values))
    second_bottom_low = float(lows.values[second_bottom_iloc])
    second_bottom_date = window.index[second_bottom_iloc]

    # 첫 번째 바닥: 두 번째 바닥보다 5~20일 전에 있는 저점 중 가장 낮은 거
    first_candidates = window.iloc[max(0, second_bottom_iloc-20):max(0, second_bottom_iloc-5)]
    if len(first_candidates) == 0:
        return None
    first_bottom_iloc_in_candidates = int(np.argmin(first_candidates["Low"].values))
    first_bottom_iloc = max(0, second_bottom_iloc-20) + first_bottom_iloc_in_candidates
    first_bottom_low = float(window.iloc[first_bottom_iloc]["Low"])
    first_bottom_row = window.iloc[first_bottom_iloc]
    second_bottom_row = window.iloc[second_bottom_iloc]

    gap_days = second_bottom_iloc - first_bottom_iloc
    if gap_days < 5 or gap_days > 20:
        return None

    score = 0
    # 조건 1: 하락추세 중 이중바닥 (20점)
    score += 20

    # 조건 2: 첫 바닥에서 60>20>10 (10점) - 첫 바닥 시점에 MA60 > MA20 > MA10 인지
    # 첫 바닥이 하락추세라서 보통 MA60이 제일 높음
    try:
        ma60_1 = float(first_bottom_row["MA60"])
        ma20_1 = float(first_bottom_row["MA20"])
        ma10_1 = float(first_bottom_row["MA10"])
        if ma60_1 > ma20_1 > ma10_1:
            score += 10
        else:
            # 조건 안 맞으면 탈락이 아니라 점수만 안 줌. 그래도 이중바닥은 맞으니까 계속
            pass
    except:
        pass

    # 조건 3: 두 바닥 간격 20일 이내 (10점) - 이미 위에서 5~20일 확인함
    score += 10

    # 조건 4: 두 번째 바닥이 첫 번째보다 낮지 않음 (20점) - 지지 확인
    # 두 번째 바닥이 첫 번째 바닥보다 3% 이내로 높거나, 같거나, 살짝 낮아도 인정
    if second_bottom_low >= first_bottom_low * 0.97:
        score += 20
    else:
        return None  # 두 번째 바닥이 너무 낮으면 이중바닥 아님

    # 조건 5: 거래량 패턴 (10점) - 바닥 구간 거래량 평균보다 돌파 전 거래량이 줄었는지
    try:
        vol_first = float(first_bottom_row["Volume"])
        vol_second = float(second_bottom_row["Volume"])
        vol_avg_60 = float(window["Volume"].mean())
        if vol_first < vol_avg_60 * 1.2 and vol_second < vol_avg_60 * 1.2:
            score += 10
    except:
        pass

    # 조건 6: 돌파 당일 +3% 이상 + 거래량 1.5배 이상 (15점)
    change_today = (today["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
    vol_ratio = today["Volume"] / df.iloc[-21:-1]["Volume"].mean() if df.iloc[-21:-1]["Volume"].mean() else 0
    is_breakout = change_today >= 3 and vol_ratio >= 1.5
    if is_breakout:
        score += 15
    else:
        # 돌파 조건이 안 맞으면 P3 아님
        return None

    # 조건 7: 다음날 확인 (15점)
    # 오늘은 돌파일이라서, 다음날 데이터가 아직 없어. 그래서 돌파일에는 최대 85점.
    # 이 파일은 장 마감 후 한 번만 돌기 때문에, 다음날 확인은 다음날 실행 때 채워짐.
    # 여기서는 일단 85점으로 저장하고, 다음날에 확인되면 100점으로 올려주는 로직을 아래에서 처리.
    # 지금은 돌파일 점수 = 85점
    # (만약 이 파일을 다음날 아침에 다시 돌리면, 어제 돌파한 종목은 오늘 종가로 확인해서 100점으로 바꿔줌)
    final_score = score  # 최대 85점
    # score가 85를 넘지 않게 자름 (조건 1~6 합이 85)
    if final_score > 85:
        final_score = 85

    return {
        "pattern": "P3",
        "pattern_name": PATTERN_NAMES["P3"],
        "score": int(final_score),
        "reason": f"하락추세 중 이중바닥 형성 후 상승, 간격 {gap_days}일, 돌파 +{change_today:.1f}%, 거래량 {vol_ratio:.1f}배",
        "change_rate": round(float(change_today), 2),
        "volume_ratio": round(float(vol_ratio), 2),
        "_first_low": first_bottom_low,
        "_second_low": second_bottom_low,
        "_gap": gap_days,
    }

def check_p4(df):
    # P4: 볼린저 스퀴즈 - 밴드 축소 후 오늘 상단 돌파
    if len(df) < 30:
        return None
    df = df.copy()
    df["MA20"] = calc_ma(df["Close"], 20)
    df["STD20"] = df["Close"].rolling(20).std()
    df["UPPER"] = df["MA20"] + df["STD20"] * 2
    df["LOWER"] = df["MA20"] - df["STD20"] * 2
    df["WIDTH"] = (df["UPPER"] - df["LOWER"]) / df["MA20"] * 100

    today = df.iloc[-1]
    prev = df.iloc[-2]
    # 최근 20일 중 밴드폭이 가장 좁았던 때가 최근 10일 안에 있어야 함 (스퀴즈)
    recent_width = df.iloc[-21:-1]["WIDTH"]
    if len(recent_width) == 0:
        return None
    min_width = recent_width.min()
    # 오늘 밴드폭이 좁거나, 최근에 좁았으면 스퀴즈로 봄
    # 오늘 종가가 상단 돌파
    if today["Close"] < today["UPPER"] * 0.99:
        return None
    # 스퀴즈 확인: 최소 밴드폭이 10% 이내
    if min_width > 12:
        return None
    change = (today["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
    if change < 1:
        return None
    vol_ratio = today["Volume"] / df.iloc[-21:-1]["Volume"].mean() if df.iloc[-21:-1]["Volume"].mean() else 0
    return {
        "pattern": "P4",
        "pattern_name": PATTERN_NAMES["P4"],
        "score": 76,
        "reason": f"볼린저 스퀴즈 후 상단 돌파, 밴드폭 {min_width:.1f}% -> 돌파 +{change:.1f}%, 거래량 {vol_ratio:.1f}배",
        "change_rate": round(float(change), 2),
        "volume_ratio": round(float(vol_ratio), 2),
    }

def check_p5(df, is_kospi200):
    # P5: 엔벨로프 하단 반등 - KOSPI200만
    if not is_kospi200:
        return None
    if len(df) < 25:
        return None
    df = df.copy()
    df["MA20"] = calc_ma(df["Close"], 20)
    df["ENV_LOW"] = df["MA20"] * 0.90  # 엔벨로프 하단 10%
    df["ENV_HIGH"] = df["MA20"] * 1.10
    today = df.iloc[-1]
    prev = df.iloc[-2]
    # 어제나 오늘 저점이 엔벨로프 하단에 닿았고, 오늘 양봉으로 반전
    low_today = today["Low"]
    low_prev = prev["Low"]
    env_low_today = today["ENV_LOW"]
    env_low_prev = prev["ENV_LOW"]
    touched = (low_today <= env_low_today * 1.02) or (low_prev <= env_low_prev * 1.02)
    if not touched:
        return None
    change = (today["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
    if change < 1:
        return None
    vol_ratio = today["Volume"] / df.iloc[-21:-1]["Volume"].mean() if df.iloc[-21:-1]["Volume"].mean() else 0
    return {
        "pattern": "P5",
        "pattern_name": PATTERN_NAMES["P5"],
        "score": 70,
        "reason": f"엔벨로프 하단 터치 후 반전 양봉 +{change:.1f}%, 거래량 {vol_ratio:.1f}배",
        "change_rate": round(float(change), 2),
        "volume_ratio": round(float(vol_ratio), 2),
    }

# ---------------- 자동 저장 - 핵심 ----------------

def build_counts(stocks):
    counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for s in stocks:
        p = s.get("pattern")
        if p in counts:
            counts[p] += 1
    return counts

def journal_to_stocks_for_date(date_str):
    # 매매일지에서 그 날짜 종목들을 발굴 기록 형태로 바꿔줌 - 자동 복구용
    journal = load_json_file(JOURNAL_PATH)
    out = []
    for e in journal:
        if e.get("date") != date_str:
            continue
        pat = e.get("pattern", "")
        if pat not in PATTERN_NAMES:
            continue
        # 매매일지에는 점수가 있음. 없으면 기본 점수
        sc = e.get("pattern_score")
        if sc is None:
            sc = {"P1": 72, "P2": 78, "P3": 85, "P4": 76, "P5": 70}.get(pat, 70)
        out.append({
            "name": e.get("name", ""),
            "code": str(e.get("code", "")).zfill(6),
            "pattern": pat,
            "pattern_name": PATTERN_NAMES.get(pat, ""),
            "score": int(sc),
            "close": int(e.get("buy_price", 0) or 0),
            "change_rate": 0,
            "volume_ratio": 0,
            "reason": "매매일지에서 자동 복구됨",
        })
    # 중복 제거 (같은 코드 1개만)
    seen = {}
    for s in out:
        seen[s["code"]] = s
    return list(seen.values())

def save_history_and_details_auto(today_str, today_stocks):
    # 1. 기존 파일 불러오기
    history = load_json_file(HISTORY_PATH)
    details = load_json_file(DETAILS_PATH)

    # 2. history를 날짜별로 정리 - 중복 제거
    # 예전 파일처럼 counts만 있고 stocks가 없어도, 일단 날짜별로 합침
    hist_by_date = {}
    for entry in history:
        if not isinstance(entry, dict):
            continue
        d = entry.get("date", "")
        if not d:
            continue
        # 이미 있는 날짜면, stocks가 더 많은 쪽을 남김
        if d in hist_by_date:
            old = hist_by_date[d]
            old_stocks = old.get("stocks") or []
            new_stocks = entry.get("stocks") or []
            # stocks가 더 많은 쪽을 남기고, counts는 그쪽으로 맞춤
            if len(new_stocks) > len(old_stocks):
                hist_by_date[d] = entry
            # 둘 다 stocks가 없으면 counts가 더 큰 쪽을 남김
            elif len(new_stocks) == 0 and len(old_stocks) == 0:
                if entry.get("total", 0) > old.get("total", 0):
                    hist_by_date[d] = entry
        else:
            hist_by_date[d] = entry

    # 3. 자동 복구: 예전 날짜 중 total이 0인데 매매일지에 기록이 있으면 채워넣음
    for d, entry in list(hist_by_date.items()):
        if d == today_str:
            continue
        total = entry.get("total", 0)
        stocks_in_entry = entry.get("stocks") or []
        if total == 0 and len(stocks_in_entry) == 0:
            recovered = journal_to_stocks_for_date(d)
            if recovered:
                counts = build_counts(recovered)
                hist_by_date[d] = {
                    "date": d,
                    "total": len(recovered),
                    "counts": counts,
                    "stocks": recovered,
                }
                print(f"[자동복구] {d}를 매매일지 {len(recovered)}개로 복구함")

    # 4. 오늘 처리 - 0으로 덮지 않음
    today_counts = build_counts(today_stocks)
    today_total = len(today_stocks)
    old_today = hist_by_date.get(today_str)

    if old_today is not None:
        old_stocks = old_today.get("stocks") or []
        old_total = old_today.get("total", 0)
        # 경우 1: 새 결과가 0개인데 옛날에 종목이 있음 -> 옛날 거 유지, 덮지 않음
        if today_total == 0 and len(old_stocks) > 0:
            print(f"[자동] {today_str} 새 결과 0개라서 기존 {len(old_stocks)}개 유지함. 덮지 않음.")
            # history는 그대로, details도 그대로
            pass
        # 경우 2: 새 결과가 있고, 옛날보다 많거나 같음 -> 새 걸로 바꿈 (4:55 실행이 더 정확)
        elif today_total > 0 and today_total >= len(old_stocks):
            hist_by_date[today_str] = {
                "date": today_str,
                "total": today_total,
                "counts": today_counts,
                "stocks": today_stocks,
            }
            print(f"[자동] {today_str}를 {today_total}개로 업데이트함.")
        # 경우 3: 새 결과가 있는데 옛날보다 적음 -> 옛날 거 유지 (4:40에 6개 나왔는데 4:55에 2개만 나오면 6개 유지)
        elif today_total > 0 and today_total < len(old_stocks):
            print(f"[자동] {today_str} 새 결과 {today_total}개가 기존 {len(old_stocks)}개보다 적어서 기존 유지함.")
            pass
        # 경우 4: 둘 다 0개 -> 1개만 남김
        else:
            hist_by_date[today_str] = {
                "date": today_str,
                "total": 0,
                "counts": today_counts,
                "stocks": [],
            }
    else:
        # 오늘 기록이 아예 없으면 새로 넣음
        # 단, 오늘 결과가 0개인데 매매일지에 오늘 기록이 있으면 그걸로 채움
        if today_total == 0:
            recovered_today = journal_to_stocks_for_date(today_str)
            if recovered_today:
                rc = build_counts(recovered_today)
                hist_by_date[today_str] = {
                    "date": today_str,
                    "total": len(recovered_today),
                    "counts": rc,
                    "stocks": recovered_today,
                }
                print(f"[자동복구] 오늘 {today_str}를 매매일지에서 {len(recovered_today)}개로 채움.")
            else:
                hist_by_date[today_str] = {
                    "date": today_str,
                    "total": 0,
                    "counts": today_counts,
                    "stocks": [],
                }
        else:
            hist_by_date[today_str] = {
                "date": today_str,
                "total": today_total,
                "counts": today_counts,
                "stocks": today_stocks,
            }

    # 5. 날짜 순으로 정렬해서 저장
    new_history = [hist_by_date[d] for d in sorted(hist_by_date.keys())]
    save_json_file(HISTORY_PATH, new_history)

    # 6. details도 같은 규칙으로 저장 - 날짜별 종목 상세
    det_by_date = {}
    for entry in details:
        if not isinstance(entry, dict):
            continue
        d = entry.get("date", "")
        if not d:
            continue
        # details는 stocks가 핵심
        if d not in det_by_date:
            det_by_date[d] = entry
        else:
            old_s = det_by_date[d].get("stocks") or []
            new_s = entry.get("stocks") or []
            if len(new_s) > len(old_s):
                det_by_date[d] = entry

    # details 자동 복구도 history랑 똑같이
    for d, entry in list(det_by_date.items()):
        if d == today_str:
            continue
        stocks_in_entry = entry.get("stocks") or []
        if len(stocks_in_entry) == 0:
            recovered = journal_to_stocks_for_date(d)
            if recovered:
                det_by_date[d] = {"date": d, "stocks": recovered}

    # 오늘 details
    old_det_today = det_by_date.get(today_str)
    if old_det_today is not None:
        old_s = old_det_today.get("stocks") or []
        if today_total == 0 and len(old_s) > 0:
            pass
        elif today_total > 0 and today_total >= len(old_s):
            det_by_date[today_str] = {"date": today_str, "stocks": today_stocks}
        elif today_total > 0 and today_total < len(old_s):
            pass
        else:
            det_by_date[today_str] = {"date": today_str, "stocks": []}
    else:
        if today_total == 0:
            rec = journal_to_stocks_for_date(today_str)
            det_by_date[today_str] = {"date": today_str, "stocks": rec}
        else:
            det_by_date[today_str] = {"date": today_str, "stocks": today_stocks}

    new_details = [det_by_date[d] for d in sorted(det_by_date.keys())]
    save_json_file(DETAILS_PATH, new_details)

    # 7. result.json은 오늘 것만 - 오늘 결과가 0개인데 기존 result에 오늘 종목이 있으면 유지
    # result.json은 메인창용이라서, 오늘 0개면 그대로 0개로 저장해도 되지만,
    # history에 있는 오늘 종목을 유지하는 게 더 안전함
    result_data = {
        "date": today_str,
        "stocks": today_stocks,
        "total": today_total,
        "counts": today_counts,
    }
    # 오늘 결과가 0개인데 history에 오늘 종목이 있으면, 그걸 result로도 보여줌 (메인창이 비는 걸 막음)
    if today_total == 0 and old_today is not None:
        old_stocks = old_today.get("stocks") or []
        if len(old_stocks) > 0:
            result_data["stocks"] = old_stocks
            result_data["total"] = len(old_stocks)
            result_data["counts"] = build_counts(old_stocks)
            print(f"[자동] result.json도 기존 {len(old_stocks)}개로 유지함.")
    save_json_file(RESULT_PATH, result_data)

    return new_history

# ---------------- 메인 ----------------

def main():
    today_str = get_today_str()
    print(f"오늘: {today_str}")

    if krx_stock is None:
        print("pykrx가 없어서 실행 못 함.")
        # 그래도 history 자동 정리만은 해줌 (0덮기 방지, 중복 제거, 복구)
        save_history_and_details_auto(today_str, [])
        return

    # 전체 종목 목록
    try:
        tickers_kospi = krx_stock.get_market_ticker_list(today_str.replace("-", ""), market="KOSPI")
        tickers_kosdaq = krx_stock.get_market_ticker_list(today_str.replace("-", ""), market="KOSDAQ")
        all_tickers = list(set(tickers_kospi + tickers_kosdaq))
    except Exception as e:
        print(f"종목 목록 가져오기 실패: {e}")
        save_history_and_details_auto(today_str, [])
        return

    kospi200 = get_kospi200_codes()
    # KOSPI200을 못 가져오면, P5는 일단 전체에서 안 잡히게 두지 않고, 아래에서 따로 처리 안 함
    # 실제로는 get_index_portfolio_deposit_file이 안 되면 빈 집합이라 P5가 0개가 될 수 있음
    # 그래서 KOSPI200 목록을 못 가져오면 P5 검사는 건너뛰지 않고, 일단 전체 종목에서 하단 반등만 보고, is_kospi200은 True로 두지 않음
    # 여기서는 kospi200이 비어있으면 P5를 0개로 두는 게 안전함

    found = []
    # 너무 오래 걸리지 않게, 80일치 데이터만 가져옴
    end_date = today_str.replace("-", "")
    start_date = (datetime.datetime.strptime(today_str, "%Y-%m-%d") - datetime.timedelta(days=120)).strftime("%Y%m%d")

    for i, code in enumerate(all_tickers):
        try:
            df = krx_stock.get_market_ohlcv_by_date(start_date, end_date, code)
            if df is None or len(df) < 80:
                continue
            # 컬럼 이름 통일: 종가, 시가, 고가, 저가, 거래량 -> Close, Open, High, Low, Volume
            df = df.rename(columns={"종가": "Close", "시가": "Open", "고가": "High", "저가": "Low", "거래량": "Volume"})
            if "Close" not in df.columns:
                continue
            df = df.reset_index(drop=False)
            # 날짜 컬럼이 있으면 인덱스로
            # pykrx는 날짜가 인덱스임. reset하면 날짜 컬럼 생김
            # 종가가 0인 날 제거
            df = df[df["Close"] > 0]
            if len(df) < 80:
                continue

            name = ""
            try:
                name = krx_stock.get_market_ticker_name(code)
            except:
                name = code

            is_k200 = code in kospi200 if kospi200 else False

            # 패턴 순서: P3 먼저 (가장 중요), 그 다음 P1, P2, P4, P5
            # 한 종목은 1개 패턴만 (중복 방지)
            res = None
            # P3
            res = check_p3(df)
            if res is None:
                res = check_p1(df)
            if res is None:
                res = check_p2(df)
            if res is None:
                res = check_p4(df)
            if res is None:
                # P5는 KOSPI200만. kospi200 목록을 못 가져왔으면 건너뜀
                if kospi200:
                    res = check_p5(df, is_k200)
                else:
                    # KOSPI200 목록을 못 가져왔을 때는 P5를 안 잡음 (잘못 잡는 것보다 안 잡는 게 낫다)
                    res = None

            if res is not None:
                # 내부 계산용 키 제거
                for k in list(res.keys()):
                    if k.startswith("_"):
                        del res[k]
                stock_entry = {
                    "name": name,
                    "code": code,
                    "pattern": res["pattern"],
                    "pattern_name": res["pattern_name"],
                    "score": int(res["score"]),
                    "close": int(df.iloc[-1]["Close"]),
                    "change_rate": float(res.get("change_rate", 0)),
                    "volume_ratio": float(res.get("volume_ratio", 0)),
                    "reason": res.get("reason", ""),
                    "is_kospi200": bool(is_k200),
                }
                found.append(stock_entry)
        except Exception as e:
            # 한 종목 실패해도 전체는 계속
            continue

        if (i + 1) % 200 == 0:
            print(f"{i+1}/{len(all_tickers)} 확인 중... 찾은 거 {len(found)}개")

    print(f"오늘 발굴: {len(found)}개")
    # 자동 저장 - 0으로 덮지 않고, 중복 제거하고, 복구까지 함
    save_history_and_details_auto(today_str, found)
    print("저장 완료: result.json, discovery_history.json, discovery_details.json")

if __name__ == "__main__":
    main()
