import os
from datetime import datetime

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from crawler import DEFAULT_WISETOTO_URL, fetch_proto_odds
from telegram_notifier import send_telegram_message

load_dotenv()

st.set_page_config(page_title="Wisetoto 프로토 배당 대시보드", layout="wide")
st.title("Wisetoto 프로토 승부식 배당 모니터")

if "alerted_keys" not in st.session_state:
    st.session_state.alerted_keys = set()

with st.sidebar:
    st.header("설정")
    target_url = st.text_input("크롤링 URL", value=DEFAULT_WISETOTO_URL)
    threshold = st.number_input(
        "알림 배당 임계값(이하)",
        min_value=1.01,
        max_value=10.0,
        value=1.80,
        step=0.01,
    )
    selected_market = st.radio(
        "알림 대상",
        ["승", "무", "패", "전체(승/무/패 중 하나라도)"],
        index=3,
    )

    st.markdown("---")
    st.subheader("Telegram 설정")
    bot_token = st.text_input(
        "BOT TOKEN",
        value=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        type="password",
    )
    chat_id = st.text_input("CHAT ID", value=os.getenv("TELEGRAM_CHAT_ID", ""))

    st.caption("BOT TOKEN / CHAT ID는 .env 파일로도 설정 가능합니다.")

    st.markdown("---")
    clear_history = st.button("알림 이력 초기화")
    refresh = st.button("지금 새로고침")

if clear_history:
    st.session_state.alerted_keys = set()
    st.success("알림 이력이 초기화되었습니다.")

if refresh or "loaded_once" not in st.session_state:
    st.session_state.loaded_once = True
    try:
        data = fetch_proto_odds(target_url)
        st.session_state.current_data = data
        st.session_state.last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    except Exception as exc:
        st.error(f"크롤링 실패: {exc}")
        st.stop()

rows = st.session_state.get("current_data", [])
st.write(f"마지막 업데이트: `{st.session_state.get('last_updated', '-')}`")

if not rows:
    st.warning("수집된 배당 데이터가 없습니다. URL 또는 사이트 구조를 확인해주세요.")
    st.stop()

df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True)


def check_condition(row):
    conditions = {
        "승": row["win"] <= threshold,
        "무": row["draw"] <= threshold,
        "패": row["lose"] <= threshold,
        "전체(승/무/패 중 하나라도)": any(
            [row["win"] <= threshold, row["draw"] <= threshold, row["lose"] <= threshold]
        ),
    }
    return conditions[selected_market]


alerts = []
for _, row in df.iterrows():
    if check_condition(row):
        if selected_market == "승":
            odd_value = row["win"]
        elif selected_market == "무":
            odd_value = row["draw"]
        elif selected_market == "패":
            odd_value = row["lose"]
        else:
            odd_value = min(row["win"], row["draw"], row["lose"])

        alert_key = f"{row['match']}|{selected_market}|{odd_value:.2f}|{threshold:.2f}"
        if alert_key in st.session_state.alerted_keys:
            continue

        message = (
            f"경기명: {row['match']}\n"
            f"배당: {odd_value:.2f}\n"
            f"알림조건: {selected_market} <= {threshold:.2f}"
        )
        sent = send_telegram_message(bot_token, chat_id, message)
        if sent:
            st.session_state.alerted_keys.add(alert_key)
            alerts.append(message)

if alerts:
    st.success(f"새 알림 {len(alerts)}건을 Telegram으로 전송했습니다.")
    with st.expander("전송된 알림 보기"):
        for msg in alerts:
            st.code(msg)
else:
    st.info("현재 조건에 맞는 신규 알림이 없습니다.")
