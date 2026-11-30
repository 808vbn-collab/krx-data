# backfill.py - 처음 한 번만 실행, 지난 200일 채우기
# GitHub Actions가 아니라 네 컴퓨터에서 한 번만 돌리거나, Actions에서 수동 실행용
import datetime, json, os, time
from collect import get_stocks, get_index
os.makedirs("data", exist_ok=True)
start = datetime.date.today() - datetime.timedelta(days=210)
end = datetime.date.today()
d = start
while d <= end:
    s = d.strftime("%Y-%m-%d")
    try:
        stocks = get_stocks(d.strftime("%Y%m%d"))
        if stocks:
            json.dump({"date": s, "count": len(stocks), "rows": stocks}, open(f"data/{s}.json","w",encoding="utf-8"), ensure_ascii=False)
            idx = get_index(d.strftime("%Y%m%d"))
            json.dump({"date": s, "index": idx}, open(f"data/index_{s}.json","w",encoding="utf-8"), ensure_ascii=False)
            print(s, len(stocks))
    except Exception as e:
        print(s, "fail", e)
    d += datetime.timedelta(days=1)
    time.sleep(0.5)
# manifest 다시 만들기
dates = sorted([f[:-5] for f in os.listdir("data") if f.endswith(".json") and not f.startswith("index_") and not f.startswith("manifest")])
json.dump(dates[-200:], open("data/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(dates[-200:], open("data/index_manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
print("backfill done", len(dates))
