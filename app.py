"""
Streamlit 前端：将 LangGraph 求职邮件 Agent 包装为 Web SaaS 工具。

- 侧边栏注入 API Key / Foxmail 授权码，脱离对 .env 的强制依赖。
- 主工作区上传 jobs.xlsx、resume.md，一键批量投递。
- 在 review 节点中断时通过 session_state 接管状态机，提供 确认发送 / 拒绝跳过 / 补充说明重新生成。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# 确保项目根在 path 中，便于导入 auto_job_hunter_agent
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from auto_job_hunter_agent.email_log import append_email_log
from auto_job_hunter_agent.graph_builder import build_graph
from auto_job_hunter_agent.state import JobHunterState, build_initial_state

# ---------------------------------------------------------------------------
# 页面与布局
# ---------------------------------------------------------------------------
st.set_page_config(page_title="求职邮件 Agent", layout="wide")
st.title("求职邮件批量投递")
st.divider()

# ---------------------------------------------------------------------------
# 侧边栏：API Key 与 Foxmail 授权，动态注入环境变量
# ---------------------------------------------------------------------------
with st.sidebar:
    st.subheader("配置（可替代 .env）")
    dashscope_key = st.text_input("阿里云 DashScope API Key", type="password", key="dashscope_key")
    foxmail_user = st.text_input("Foxmail 邮箱", type="default", key="foxmail_user")
    foxmail_code = st.text_input("Foxmail 授权码", type="password", key="foxmail_code")
    if dashscope_key:
        os.environ["DASHSCOPE_API_KEY"] = dashscope_key
    if foxmail_user:
        os.environ["FOXMAIL_USER"] = foxmail_user
    if foxmail_code:
        os.environ["FOXMAIL_AUTH_CODE"] = foxmail_code
    st.divider()

# ---------------------------------------------------------------------------
# Session State 初始化（保存图执行状态与当前处理行）
# ---------------------------------------------------------------------------
if "phase" not in st.session_state:
    st.session_state.phase = "idle"  # idle | running | interrupt | done
if "current_job_index" not in st.session_state:
    st.session_state.current_job_index = 0
if "graph" not in st.session_state:
    st.session_state.graph = None
if "resume_content" not in st.session_state:
    st.session_state.resume_content = None
if "jobs_df" not in st.session_state:
    st.session_state.jobs_df = None
if "current_state" not in st.session_state:
    st.session_state.current_state = None
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None
if "last_job_feedback" not in st.session_state:
    st.session_state.last_job_feedback = ""

# ---------------------------------------------------------------------------
# 主工作区：上传文件与进度展示（jobs.xlsx、resume.md、resume.pdf）
# ---------------------------------------------------------------------------
c1, c2, c3 = st.columns(3)
with c1:
    jobs_file = st.file_uploader("上传岗位清单 jobs.xlsx", type=["xlsx"], key="jobs_upload")
with c2:
    resume_file = st.file_uploader("上传个人简历 resume.md", type=["md"], key="resume_upload")
with c3:
    resume_pdf_file = st.file_uploader("上传简历附件 resume.pdf", type=["pdf"], key="resume_pdf_upload")

# 上传的 PDF 保存到项目根目录 resume.pdf，发信节点会从此路径读取附件
if resume_pdf_file is not None:
    pdf_path = ROOT / "resume.pdf"
    pdf_path.write_bytes(resume_pdf_file.getvalue())
    st.success("已加载简历附件 PDF，发送时将随邮件附带")

# 加载数据到 session_state，供后续步骤使用
if jobs_file is not None and st.session_state.jobs_df is None:
    try:
        st.session_state.jobs_df = pd.read_excel(jobs_file)
        st.success("已加载岗位清单")
    except Exception as e:
        st.error(f"解析 jobs.xlsx 失败：{e}")
if resume_file is not None and st.session_state.resume_content is None:
    try:
        st.session_state.resume_content = resume_file.read().decode("utf-8")
        st.success("已加载简历")
    except Exception as e:
        st.error(f"读取 resume.md 失败：{e}")

# 重置：重新上传时清空状态，便于重新开始
if jobs_file is None and st.session_state.jobs_df is not None:
    st.session_state.jobs_df = None
if resume_file is None and st.session_state.resume_content is not None:
    st.session_state.resume_content = None

st.divider()

# 开始批量投递按钮：构建图并运行到第一个 interrupt
def start_batch():
    if not st.session_state.resume_content or st.session_state.jobs_df is None:
        st.error("请先上传 jobs.xlsx 与 resume.md")
        return
    if not os.environ.get("DASHSCOPE_API_KEY") or not os.environ.get("FOXMAIL_AUTH_CODE"):
        st.error("请在侧边栏填写 DashScope API Key 与 Foxmail 授权码")
        return
    # 构建图并运行到 human_review 前中断
    st.session_state.graph = build_graph()
    st.session_state.current_job_index = 0
    st.session_state.phase = "running"
    st.session_state.last_job_feedback = ""

if st.button("开始批量投递", type="primary"):
    start_batch()
    st.rerun()

# ---------------------------------------------------------------------------
# 运行阶段：phase == "running" 时执行图直到 interrupt，并写入 session_state
# 注意：Streamlit 每次交互都会 Rerun，故用 session_state 保存 thread_id 与 current_job_index
# ---------------------------------------------------------------------------
if st.session_state.phase == "running" and st.session_state.graph is not None:
    graph = st.session_state.graph
    idx = st.session_state.current_job_index
    jobs_df = st.session_state.jobs_df
    resume_content = st.session_state.resume_content
    if idx >= len(jobs_df):
        st.session_state.phase = "done"
        st.rerun()

    row = jobs_df.iloc[idx]
    current_company = str(row.get("company", "")).strip()
    hr_email = str(row.get("hr_email", "")).strip()
    target_job = str(row.get("target_job", "")).strip()
    job_description = str(row.get("job_description", "")).strip()
    if not current_company or not hr_email:
        append_email_log(current_company, target_job, hr_email, "跳过", "公司或邮箱为空")
        st.session_state.current_job_index = idx + 1
        st.rerun()

    initial_state = build_initial_state(
        resume_content=resume_content,
        current_company=current_company,
        hr_email=hr_email,
        target_job=target_job,
        job_description=job_description,
    )
    if st.session_state.last_job_feedback:
        initial_state["human_feedback"] = st.session_state.last_job_feedback
    thread_id = f"job-{idx}"
    st.session_state.thread_id = thread_id
    config = {"configurable": {"thread_id": thread_id}}

    status_placeholder = st.empty()
    with status_placeholder.status("加载数据 → 思考文案 → 等待审核…"):
        for _ in graph.stream(initial_state, config=config, stream_mode="values"):
            pass
    state_snapshot = graph.get_state(config)
    st.session_state.current_state = state_snapshot.values
    st.session_state.phase = "interrupt"
    status_placeholder.empty()
    st.rerun()

# ---------------------------------------------------------------------------
# 中断阶段（Human-in-the-loop）：邮件草稿确认卡片 + 三个分支
# 通过 session_state 完美接管状态机，与 LangGraph interrupt_before 对应
# ---------------------------------------------------------------------------
if st.session_state.phase == "interrupt" and st.session_state.current_state is not None:
    state: JobHunterState = st.session_state.current_state
    graph = st.session_state.graph
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    idx = st.session_state.current_job_index
    jobs_df = st.session_state.jobs_df
    resume_content = st.session_state.resume_content

    st.subheader("邮件草稿确认")
    st.markdown(f"**公司**：{state.get('current_company', '')} · **岗位**：{state.get('target_job', '')} · **HR**：{state.get('hr_email', '')}")
    with st.container():
        st.markdown("---")
        st.text_area("正文", value=state.get("email_draft", ""), height=280, disabled=True)
        st.markdown("---")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🟢 确认发送", type="primary"):
            state["status"] = "approved"
            graph.update_state(config, state)
            for _ in graph.stream(None, config=config, stream_mode="values"):
                pass
            st.session_state.last_job_feedback = state.get("human_feedback", "")
            st.session_state.current_job_index = idx + 1
            if st.session_state.current_job_index >= len(jobs_df):
                st.session_state.phase = "done"
            else:
                st.session_state.phase = "running"
            st.success("已发送并记录日志")
            st.rerun()

    with col2:
        if st.button("🔴 拒绝并跳过"):
            append_email_log(
                state.get("current_company", ""),
                state.get("target_job", ""),
                state.get("hr_email", ""),
                "跳过",
                "",
            )
            st.session_state.current_job_index = idx + 1
            if st.session_state.current_job_index >= len(jobs_df):
                st.session_state.phase = "done"
            else:
                st.session_state.phase = "running"
            st.info("已跳过并记录日志")
            st.rerun()

    with col3:
        feedback = st.text_input("✍️ 补充说明（可留空）", key="feedback_input")
        if st.button("🔄 重新生成"):
            existing = state.get("human_feedback", "")
            new_feedback = f"{existing}\n\n{feedback}" if existing else (feedback or "")
            state["human_feedback"] = new_feedback
            state["status"] = "revise"
            graph.update_state(config, state)
            for _ in graph.stream(state, config=config, stream_mode="values"):
                pass
            st.session_state.current_state = graph.get_state(config).values
            st.success("已按补充说明重新生成，请确认上方草稿")
            st.rerun()

    st.divider()

# ---------------------------------------------------------------------------
# 完成阶段
# ---------------------------------------------------------------------------
if st.session_state.phase == "done":
    st.success("本批次全部处理完成。")
    if st.button("重新开始"):
        st.session_state.phase = "idle"
        st.session_state.current_job_index = 0
        st.session_state.graph = None
        st.session_state.current_state = None
        st.session_state.thread_id = None
        st.rerun()
