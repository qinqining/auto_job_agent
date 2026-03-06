"""
定义 LangGraph 使用的 State 结构。

根据需求，State 至少包含以下字段：
- resume_content: 全局简历记忆（字符串）
- current_company: 当前目标公司的名称
- hr_email: HR 邮箱
- target_job: 目标岗位名称
- job_description: 岗位描述
- email_draft: 生成的求职邮件草稿
- status: 当前状态（例如：init / draft_generated / approved / rejected / sent / failed）
"""

from __future__ import annotations

from typing import TypedDict


class JobHunterState(TypedDict, total=False):
    """求职 Agent 的状态字典结构。"""

    resume_content: str
    current_company: str
    hr_email: str
    target_job: str
    job_description: str
    email_draft: str
    status: str
    human_feedback: str
    company_background: str  # 可选，公司简介/背景，用于生成更贴公司的邮件


def build_initial_state(
    *,
    resume_content: str,
    current_company: str,
    hr_email: str,
    target_job: str,
    job_description: str,
    company_background: str = "",
) -> JobHunterState:
    """
    构造单条职位的初始 State。

    该函数在 runner 中被调用，将全局简历记忆与当前职位信息组合为图的输入。
    """
    state: JobHunterState = {
        "resume_content": resume_content,
        "current_company": current_company,
        "hr_email": hr_email,
        "target_job": target_job,
        "job_description": job_description,
        "email_draft": "",
        "status": "init",
    }
    if company_background:
        state["company_background"] = company_background
    return state


__all__ = ["JobHunterState", "build_initial_state"]

