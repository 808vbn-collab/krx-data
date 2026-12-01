# app.py - KRX 패턴 발굴 앱, 최종 5개 패턴 버전
import streamlit as st
import requests
import pandas as pd

st.set_page_config(page_title="KRX 패턴 발굴", layout="wide")

RAW_URL = "https://raw.githubusercontent.com/808vbn-collab/krx-data/main/data/result.json"

st.title("📈 KRX 패턴 발굴")
st.caption("많이 띄우는 게 아니라, 1개라도 확실한 종목만 잡는 게 목표예요.")

@st.cache_data(ttl=600)
def load_data():
    try:
        r = requests.get(RAW_URL, timeout=10)
        if r.status_code == 200:
            return r.json()
    except:
        pass
    return {"date": "", "count": 0, "results": []}

data = load_data()
results = data.get("results", [])
date = data.get("date", "")
count = data.get("count", 0)

col1, col2, col3 = st.columns(3)
col1.metric("기준일", date if date else "-")
col2.metric("발견", f"{count}개")
col3.metric("새로고침", "10분마다")

st.divider()

# 0개일 때
if count == 0:
    st.info("오늘은 확실한 패턴이 없어요. 안 사는 게 맞아요. 0개는 실패가 아니에요.")
    st.write("기준이 엄격해서, 돌파가격을 못 지킨 종목은 다 탈락했어요. 내일 새로운 데이터가 들어오면 다시 확인해봐요.")
else:
    # 필터
    st.subheader("🔍 필터")
    pattern_names = ["전체"] + sorted(list(set([x.get("pattern_name", "") for x in results])))
    sel = st.selectbox("패턴으로 보기", pattern_names)
    min_score = st.slider("최소 점수", 0, 100, 80)

    filtered = results
    if sel != "전체":
        filtered = [x for x in filtered if x.get("pattern_name") == sel]
    filtered = [x for x in filtered if x.get("score", 0) >= min_score]

    st.write(f"보이는 종목: {len(filtered)}개 / 전체 {count}개")

    # 표
    if filtered:
        df = pd.DataFrame([{
            "종목": f"{x.get('name','')} ({x.get('code','')})",
            "시장": x.get("market",""),
            "패턴": x.get("pattern_name",""),
            "점수": x.get("score",0),
            "종가": x.get("close",0),
            "등락률": x.get("change_rate",0),
            "거래량배수": x.get("volume_ratio",0),
            "KOSPI200": "O" if x.get("is_kospi200") else "-",
        } for x in filtered])
        st.dataframe(df, use_container_width=True, hide_index=True)

    # 상세
    st.subheader("📋 종목별 이유")
    for x in filtered:
        score = x.get("score", 0)
        badge = "💎 100점 - 확실" if score >= 100 else f"⭐ {score}점"
        with st.expander(f"{badge} | {x.get('name','')} ({x.get('code','')}) - {x.get('pattern_name','')}"):
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("종가", f"{x.get('close',0):,}원")
            c2.metric("등락률", f"{x.get('change_rate',0):+.2f}%")
            c3.metric("거래량배수", f"{x.get('volume_ratio',0):.1f}배")
            c4.metric("점수", f"{score}점")
            st.write(f"**시가** {x.get('open',0):,}원 | **고가** {x.get('high',0):,}원 | **저가** {x.get('low',0):,}원 | **거래량** {x.get('volume',0):,}주 | **시장** {x.get('market','')} | **KOSPI200** {'O' if x.get('is_kospi200') else '-'}")
            st.write("**이유**")
            st.write(x.get("reason",""))

st.divider()

# 최종 패턴 기준 설명
st.subheader("📖 최종 패턴 기준 (5개, 패턴6 삭제)")
st.markdown("""
**[ 패턴 1 ] 횡보 후 장대양봉**
- 횡보 35점: 폭 10% 이내, 30일 35점 / 20일 30점 / 10일 20점
- 장대양봉 35점: +10% 35점 / +8% 25점, 양봉 아니면 탈락
- 거래량 30점: 3배 30점 / 2배 20점

**[ 패턴 2 ] 전고점 돌파 후 N자형 상승 - 확실판**
- 돌파 25점: 30일 최고가 돌파
- 눌림 25점: 돌파 후 1~5일 동안 5일선 터치 또는 이탈, 10일선 터치. 눌림 저가가 돌파가격을 딱 지켜야 함. 아래로 빠지면 탈락
- 재상승 50점: 다시 5일선 돌파 + 거래량 2배 50점 / 1.5배 30점 + 오늘 종가가 돌파가격 위 + 오늘 양봉

**[ 패턴 3 ] 쌍바닥 후 상승**
- 쌍바닥 형성 30점: 하향추세(30일 > 10일) 중에 오른쪽 바닥이 왼쪽 바닥보다 높을 때, 간격 7일 이상. 두 번째 바닥 거래량이 첫 번째보다 20%까지만 많아도 됨
- 쌍바닥 전고점 돌파 40점: 두 바닥 사이 고점을 돌파
- 거래량 30점: 3배 30점 / 2배 20점 / 1.5배 15점

**[ 패턴 4 ] 볼린저 스퀴즈 돌파**
- 스퀴즈 30점: 20일 이상 축소 유지, 밴드폭 10% 이내
- 상단 돌파 30점: 종가가 상단을 +1% 이상 뚫고 마감. 어제 뚫고 오늘 유지 + 오늘 뚫음 + 눌렸다가 다시 오름 중 하나면 통과
- 거래량 25점: 2배 25점 / 1.5배 20점
- 캔들 마감 15점: 고가 근처 60% 이상에서 양봉으로 닫혀야 함

**[ 패턴 5 ] 엔벨로프 하단 반등**
- 엔벨로프 하단 근접도 30점: 엔벨로프 20, 15 하단에 2% 이내 근접 또는 터치
- 우량종목 20점: KOSPI200만. 아니면 탈락
- RSI 20점: RSI 40 이하, 30 부근 과매도
- 큰 추세 유지 20점: 60일선이 우상향 중이어야 함
- 반전 캔들, 거래 진정 10점: 하단에서 거래 진정 + 양봉 + 고가 근처 50% 이상에서 마감

**공통 규칙:** 1개라도 필수 조건이 안 맞으면 탈락. 0개 나오는 날은 `오늘은 살 게 없다`는 뜻이야.
""")

st.caption("데이터: data/result.json에서 10분마다 새로고침돼요. 투자 권유가 아니에요. 패턴은 참고용이에요.")
