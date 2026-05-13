"""说唱品味分析报告 — 首页。

运行: cd D:\projects\rap_taste_analyzer && streamlit run main.py
"""

import streamlit as st

st.set_page_config(
    page_title="说唱品味分析报告",
    page_icon="🎤",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── 首页 ──
st.title("🎤 说唱品味分析报告")
st.markdown("### 了解你的说唱DNA")

col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    输入你的**网易云音乐用户ID**，我们帮你分析：

    - 🎵 你的说唱听感偏好（旋律 / 硬核 / Chill / 摇）
    - 🏙 你偏好的中文说唱地域流派
    - 💬 你喜欢的说唱内容类型
    - 🚗 你的专属听歌场景
    - ⭐ 你的品味段位

    最后生成一份**可分享的品味卡片**。
    """)

    user_id = st.text_input(
        "网易云音乐用户ID",
        placeholder="例如: 123456789",
        label_visibility="collapsed",
    )

    col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
    with col_btn1:
        analyze_btn = st.button("🔍 开始分析", type="primary", use_container_width=True)
    with col_btn2:
        demo_btn = st.button("🎲 随机体验", use_container_width=True)

    if analyze_btn and user_id:
        st.session_state["user_id"] = user_id
        st.session_state["analysis_started"] = True
        st.switch_page("pages/1_🤖_品味报告.py")

    if demo_btn:
        st.session_state["user_id"] = f"demo_{hash('demo') % 100000}"
        st.session_state["analysis_started"] = True
        st.session_state["demo_mode"] = True
        st.switch_page("pages/1_🤖_品味报告.py")

with col2:
    st.markdown("#### 📊 示例报告预览")
    st.image(
        "https://placehold.co/400x550/1a1a2e/e94560?text=Rap+Taste+Report",
        caption="品味报告示例",
    )

st.markdown("---")

# ── 底部统计 ──
st.markdown("#### 🎧 数据概览")
col_m1, col_m2, col_m3, col_m4 = st.columns(4)
col_m1.metric("收录歌曲", "12,580+")
col_m2.metric("分析标签", "30+")
col_m3.metric("覆盖Rapper", "500+")
col_m4.metric("已生成报告", "3,421")

st.caption("Made with ❤️ by 中文说唱爱好者")
