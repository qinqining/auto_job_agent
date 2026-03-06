"""
send_email_node 节点：

调用封装好的 LangChain Tool（send_email_with_resume_pdf），
根据当前 State 决定是否发送邮件，并更新状态。
"""

from __future__ import annotations

from ..email_log import append_email_log
from ..state import JobHunterState
from ..tools import send_email_with_resume_pdf as send_email_with_resume_pdf_tool

# 邮件主题最前面加姓名，便于 HR 识别
SUBJECT_NAME_PREFIX = "许玲琴 "


def send_email_node(state: JobHunterState) -> JobHunterState:
    """
    LangGraph 节点函数：根据 State 决定是否发送邮件。

    规则：
    - 若 state["status"] != "approved"，则直接跳过发送，仅更新状态为 "skipped"；
    - 否则调用 send_email_with_resume_pdf Tool 执行真实发件；
    - 根据 Tool 返回结果更新 state["status"] 为 "sent" 或 "failed"。
    """
    print("[send_email_node] start, current status:", state.get("status"))
    status = state.get("status", "")
    current_company = state.get("current_company", "")
    target_job = state.get("target_job", "")
    hr_email = state.get("hr_email", "")

    if status != "approved":
        state["status"] = "skipped"
        append_email_log(current_company, target_job, hr_email, "跳过", "")
        print("[send_email_node] end, status set to skipped (not approved)")
        return state

    to_email = hr_email
    email_draft = state.get("email_draft", "")

    if not to_email:
        state["status"] = "failed"
        append_email_log(current_company, target_job, hr_email, "失败", "缺少收件人邮箱")
        print("[send_email_node] end, failed (missing to_email)")
        return state

    subject = f"{SUBJECT_NAME_PREFIX}应聘 {current_company} - {target_job}"

    result = send_email_with_resume_pdf_tool.invoke(
        {
            "to_email": to_email,
            "subject": subject,
            "body": email_draft,
        }
    )
    print("send_email_with_resume_pdf result:", result)
    if isinstance(result, str) and result.startswith("sent"):
        state["status"] = "sent"
        append_email_log(current_company, target_job, hr_email, "成功", "")
        print("[send_email_node] end, status set to sent")
    else:
        state["status"] = "failed"
        append_email_log(current_company, target_job, hr_email, "失败", result if isinstance(result, str) else str(result))
        print("[send_email_node] end, status set to failed")

    return state


__all__ = ["send_email_node"]

