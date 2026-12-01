# app.py - Streamlit 앱, data/result.json을 읽어서 보여줌
import streamlit as st
import json
import requests
import pandas as pd

st.set_page_config(page_title="KRX 패턴 발견", layout="wide")
st.title("오늘 발견된 패턴 종목")

RAW_URL = "https://raw.githubusercontent.com/808vbn-collab/krx-data/main/data/result.json"

@st.cache_data(ttl=600)
def load_result():
    try:
        r = requests.get(RAW_URL, timeout=10)
        if r.status_code == 200:
            return r.json()
    except:
        pass
    try:
        return json.load(open("data/result.json", encoding="utf-8"))
    except:
        return {"date": "", "count": 0, "results": []}

data = load_result()
results = data.get("results", [])

st.caption(f"기준일: {data.get('date', '없음')} | 발견: {data.get('count', 0)}개 | 10분마다 새로고침됨")

if not results:
    st.info("아직 발견된 패턴이 없어요. 데이터가 며칠 더 쌓이면 패턴이 나오기 시작해요. 매일 로봇이 자동으로 모으고 있어요.")
    st.stop()

df = pd.DataFrame(results)

col1, col2, col3 = st.columns(3)
with col1:
    market = st.selectbox("시장", ["전체"] + sorted(df["market"].unique().tolist()))
with col2:
    pattern = st.selectbox("패턴", ["전체"] + sorted(df["pattern_name"].unique().tolist()))
with col3:
    keyword = st.text_input("종목명 검색", "")

filtered = df.copy()
if market != "전체":
    filtered = filtered[filtered["market"] == market]
if pattern != "전체":
    filtered = filtered[filtered["pattern_name"] == pattern]
if keyword:
    filtered = filtered[filtered["name"].str.contains(keyword)]

st.dataframe(
    filtered[["code", "name", "market", "pattern_name", "close", "change_rate", "volume_ratio", "score"]],
    use_container_width=True,
    hide_index=True
)

st.subheader("자세한 설명")
for _, row in filtered.iterrows():
    with st.expander(f"{row['name']} ({row['code']}) - {row['pattern_name']} | {row['change_rate']:+.2f}%"):
        st.write(f"**시장:** {row['market']} | **종가:** {row['close']:,}원 | **거래량 배율:** {row['volume_ratio']}배 | **점수:** {row['score']}점")
        st.write(row["reason"])
        st.caption(f"기준일 {row['date']} | 학습 데이터 {row['history_days']}일 기준")
