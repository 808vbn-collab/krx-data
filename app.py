import streamlit as st
import json
import os

st.set_page_config(page_title="KRX 종목 발굴", layout="wide")
st.title("KRX 종목 발굴")

# 데이터 불러오기
path = "data/result.json"
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
else:
    data = {"date": "없음", "count": 0, "stocks": []}

st.write(f"기준일: {data.get('date', '')}")
st.write(f"전체 개수: {len(data.get('stocks', []))}개")

stocks = data.get("stocks", [])

if len(stocks) == 0:
    st.write("패턴에 맞는 종목이 없어요...")
    st.write("오늘은 살 게 없다는 뜻이에요.")
else:
    for s in stocks:
        st.write(f"{s.get('name')} ({s.get('code')}) - {s.get('pattern')} {s.get('pattern_name')}")
        st.write(f"종가 {s.get('close'):,}원 | 등락률 {s.get('change_rate')}% | 거래량 {s.get('volume_ratio')}배")
        st.write(f"이유: {s.get('reason')}")
        st.write(f"https://finance.naver.com/item/main.naver?code={s.get('code')}")
        st.write("---")
