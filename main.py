"""说唱品味分析报告 — 首页。

支持三种方式：
  1. 输入网易云用户数字 ID
  2. 搜索用户名/昵称
  3. Demo 体验（示例数据）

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
    通过你的**网易云音乐歌单**，我们帮你分析：

    - 🎵 你的说唱听感偏好（旋律 / 硬核 / Chill / 摇）
    - 🏙 你偏好的中文说唱地域流派
    - 💬 你喜欢的说唱内容类型
    - 🚗 你的专属听歌场景
    - ⭐ 你的品味段位

    最后生成一份**可分享的品味卡片**。
    """)

    # ── 搜索方式切换 ──
    search_mode = st.radio(
        "选择查找方式",
        ["🔢 网易云用户 ID", "👤 搜索用户名"],
        horizontal=True,
        key="search_mode",
    )

    # 从 session_state 读取已选中的用户（跨 rerun 持久化）
    resolved_uid = st.session_state.get("resolved_uid")

    if search_mode.startswith("🔢"):
        user_id_str = st.text_input(
            "输入网易云用户数字ID",
            placeholder="例如: 504920562（在网易云个人主页的网址里找 id= 后面的数字）",
            label_visibility="collapsed",
            key="id_input",
        )
        if user_id_str.strip().isdigit():
            resolved_uid = int(user_id_str.strip())
            st.session_state["resolved_uid"] = int(user_id_str.strip())
        else:
            # 用户清空输入时清除选中
            st.session_state.pop("resolved_uid", None)
            resolved_uid = None
    else:
        username_input = st.text_input(
            "输入网易云用户名/昵称",
            placeholder="例如: 网易云里的昵称",
            label_visibility="collapsed",
            key="name_input",
        )
        if username_input.strip():
            # 搜索用户
            with st.spinner("🔍 正在搜索用户..."):
                from src.crawler.netease_api import search_users
                result = search_users(username_input.strip(), limit=8)
                if result and result.get("code") == 200:
                    users = result.get("result", {}).get("userprofiles", [])
                    if users:
                        st.markdown("#### 搜索结果 — 点击选择你的账号")
                        cols = st.columns(min(len(users), 4))
                        for i, u in enumerate(users):
                            with cols[i % 4]:
                                uid = u.get("userId")
                                nickname = u.get("nickname", "未知")
                                avatar = u.get("avatarUrl", "")
                                sig = u.get("signature", "")[:30] or "无签名"

                                # 高亮已选中的用户
                                selected = st.session_state.get("resolved_uid") == uid
                                border = "#e94560" if selected else "transparent"
                                card_html = f"""
                                <div style="background:#1e1e2e;padding:12px;border-radius:10px;
                                            text-align:center;margin-bottom:4px;
                                            border:2px solid {border};">
                                    <img src="{avatar}" style="width:60px;height:60px;border-radius:50%;
                                              object-fit:cover;margin-bottom:6px;"
                                         onerror="this.style.display='none'">
                                    <div style="color:#eee;font-weight:bold;font-size:0.85em;">{nickname}</div>
                                    <div style="color:#888;font-size:0.7em;">{sig}</div>
                                    <div style="color:#666;font-size:0.65em;">ID: {uid}</div>
                                </div>
                                """
                                st.markdown(card_html, unsafe_allow_html=True)
                                label = f"✅ {nickname}" if selected else f"选 {nickname}"
                                if st.button(label, key=f"pick_{uid}", use_container_width=True,
                                            type="primary" if selected else "secondary"):
                                    st.session_state["resolved_uid"] = uid
                                    resolved_uid = uid
                                    st.rerun()
                    else:
                        st.warning("未找到匹配的用户，请检查昵称是否正确。")
                        st.session_state.pop("resolved_uid", None)
                        resolved_uid = None
                else:
                    st.error("搜索接口暂时不可用，请改用数字ID方式。")

    # ── 选中状态提示 ──
    if resolved_uid and search_mode.startswith("👤"):
        st.success(f"已选中用户 ID: {resolved_uid}")

    # ── 按钮行 ──
    col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
    with col_btn1:
        go_btn = st.button(
            "🔍 开始分析",
            type="primary",
            use_container_width=True,
            disabled=(resolved_uid is None),
        )
    with col_btn2:
        demo_btn = st.button("🎲 Demo 体验", use_container_width=True)

    if go_btn and resolved_uid:
        st.session_state["user_id"] = str(resolved_uid)
        st.session_state["analysis_started"] = True
        st.session_state["demo_mode"] = False
        st.session_state.pop("force_recrawl", None)
        st.session_state.pop("resolved_uid", None)
        st.switch_page("pages/1_🤖_品味报告.py")

    if demo_btn:
        st.session_state["user_id"] = "504920562"
        st.session_state["analysis_started"] = True
        st.session_state["demo_mode"] = True
        st.session_state.pop("resolved_uid", None)
        st.switch_page("pages/1_🤖_品味报告.py")

with col2:
    st.markdown("#### 📊 示例报告预览")
    st.image(
        "https://placehold.co/400x550/1a1a2e/e94560?text=Rap+Taste+Report",
        caption="品味报告示例",
    )

st.markdown("---")

# ── 底部 ──
st.markdown("#### 💡 找不到你的ID？")
st.markdown("""
1. 打开 [music.163.com](https://music.163.com) 并登录
2. 点击右上角头像 → **我的主页**
3. 看浏览器地址栏：`.../user/home?id=**504920562**`
4. 那个数字就是你的用户 ID
""")

st.caption("Made with ❤️ by 中文说唱爱好者")
