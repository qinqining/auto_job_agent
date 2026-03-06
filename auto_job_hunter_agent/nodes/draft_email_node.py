"""
draft_email_node 节点：

使用 Qwen-Plus 根据简历内容与岗位描述生成不超过 200 字的求职冷邮件草稿，
并更新 State 中的 email_draft 与 status 字段。
"""

from __future__ import annotations

from typing import cast

from ..llm_client import generate_cold_email
from ..state import JobHunterState

# 统一加在生成邮件正文的开头与结尾（不占 LLM 字数），中英文各一套
DEFAULT_PHONE = "18125947267"
DEFAULT_UNIVERSITY = "深圳技术大学"
# 毕业院校紧接在「我是 XXX」之后
DEFAULT_NAME = "许玲琴"


def _strip_leading_hello(body: str) -> str:
    """去掉正文开头的「您好！」/「您好，」等，避免与固定开头重复。"""
    body = body.strip()
    for prefix in ("您好！", "您好，", "您好！ ", "您好， ", "您好 "):
        if body.startswith(prefix):
            body = body[len(prefix) :].strip()
            break
    if body.startswith("您好"):
        body = body[2:].strip()
    return body


def _insert_university_after_name(body: str, language: str) -> str:
    """将「毕业于深圳技术大学」紧接在「我是许玲琴」之后。"""
    if language == "zh":
        old = f"我是{DEFAULT_NAME}"
        new = f"我是{DEFAULT_NAME}，毕业于{DEFAULT_UNIVERSITY}"
        if old in body:
            return body.replace(old, new, 1)
    else:
        # 英文：紧接在 I'm Xu Lingqin / I am Xu Lingqin 之后
        for old in (f"I'm {DEFAULT_NAME}", f"I am {DEFAULT_NAME}"):
            if old in body:
                return body.replace(
                    old, f"{old}, graduated from {DEFAULT_UNIVERSITY} (Shenzhen Technology University)", 1
                )
    return body


def draft_email_node(state: JobHunterState) -> JobHunterState:
    """
    LangGraph 节点函数：生成求职冷邮件草稿。

    输入：
    - state["resume_content"]
    - state["job_description"]
    - state["target_job"]
    - state["current_company"]

    输出：
    - state["email_draft"]
    - state["status"] = "draft_generated"
    """
    print("[draft_email_node] start, current status:", state.get("status"))
    resume_content = cast(str, state.get("resume_content", ""))
    job_description = cast(str, state.get("job_description", ""))
    target_job = cast(str, state.get("target_job", ""))
    current_company = cast(str, state.get("current_company", ""))
    human_feedback = cast(str, state.get("human_feedback", ""))
    company_background = cast(str, state.get("company_background", ""))

    if not resume_content or not job_description:
        # 简单兜底，避免空输入导致 LLM 调用失败
        state["email_draft"] = "（生成失败：缺少简历内容或岗位描述）"
        state["status"] = "draft_failed"
        print("[draft_email_node] end (failed: missing resume or job_description)")
        return state

    language = "zh"  # 若后续 state 支持 language 字段可改为 state.get("language", "zh")
    try:
        email_body = generate_cold_email(
            resume_content=resume_content,
            job_description=job_description,
            target_job=target_job,
            current_company=current_company,
            language=language,
            human_feedback=human_feedback,
            company_background=company_background,
        )
    except Exception as exc:
        # 大模型限流/超时/断网等：写入兜底文案，不抛异常，避免单条拖死整批
        state["email_draft"] = "（生成失败：网络或服务异常，请稍后重试或手动撰写）"
        state["status"] = "draft_failed"
        print(f"[draft_email_node] end (draft_failed): {exc}")
        return state

    body = _strip_leading_hello(email_body)
    body = _insert_university_after_name(body, language)
    if language == "zh":
        opening = f"{current_company}的招聘负责人您好！\n\n"
        closing = f"\n\n联系手机：{DEFAULT_PHONE}"
    else:
        opening = f"Dear Hiring Manager at {current_company},\n\n"
        closing = f"\n\nPhone: {DEFAULT_PHONE}"
    state["email_draft"] = opening + body + closing
    state["status"] = "draft_generated"
    print("[draft_email_node] end, status set to draft_generated")
    return state


__all__ = ["draft_email_node"]

