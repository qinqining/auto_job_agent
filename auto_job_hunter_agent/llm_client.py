"""
封装阿里云 DashScope (Qwen) 的 LLM 客户端。

这里使用 LangChain Community 的 ChatTongyi 接口，以便在 LangGraph 节点中直接调用。
"""

from __future__ import annotations

import time
from typing import List

from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from .config import get_llm_config


def get_qwen_chat_model() -> BaseChatModel:
    """
    获取一个配置好的 Qwen-Plus 对话模型实例。

    注意：
    - ChatTongyi 会自动从环境变量 `DASHSCOPE_API_KEY` 中读取 API Key。
    """
    llm_conf = get_llm_config()
    llm = ChatTongyi(
        model=llm_conf.model_name,
        model_kwargs={
            "temperature": 0.4,
            "max_tokens": 512,
        },
    )
    return llm


def generate_cold_email(
    *,
    resume_content: str,
    job_description: str,
    target_job: str,
    current_company: str,
    language: str = "zh",
    human_feedback: str = "",
    company_background: str = "",
) -> str:
    """
    使用 Qwen-Plus 根据简历与岗位描述生成不超过 200 字的专业求职冷邮件。
    强调针对该公司与该岗位一一对应，体现对公司和岗位的了解。

    :param resume_content: 求职者的简历内容（markdown 文本）。
    :param job_description: 目标岗位的 JD 描述。
    :param target_job: 目标岗位名称。
    :param current_company: 目标公司名称。
    :param language: 输出语言（默认为中文 "zh"）。
    :param human_feedback: 人工补充说明（多轮会合并为多行），每条都须在正文中落实。
    :param company_background: 可选的公司简介/背景，有则写入提示词以便写出更贴公司的邮件。
    :return: 邮件正文纯文本。
    """
    llm = get_qwen_chat_model()

    system_prompt = (
        "你是一名资深的求职顾问，擅长根据真实简历与岗位要求撰写高度匹配的求职冷邮件。"
        "请严格控制在 200 字以内，语气专业真诚，重点突出人岗匹配度与可落地的经验。"
        "你必须针对「该公司」与「该岗位」单独撰写，做到一一对应：让 HR 感觉候选人了解过本公司、认真看过该岗位 JD，而不是泛泛的模板话术。"
        "若有人工补充说明，其中每一条都必须完整体现在邮件正文中，不可遗漏。"
    )

    feedback_block = ""
    if human_feedback:
        lines = [s.strip() for s in human_feedback.strip().split("\n") if s.strip()]
        if lines:
            numbered = "\n".join(f"{i+1}. {line}" for i, line in enumerate(lines))
            feedback_block = f"""
【必须全部体现的补充要求】（以下每条都须在正文中落实，不可遗漏）：
{numbered}
"""

    company_block = ""
    en_company_block = ""
    if company_background and company_background.strip():
        raw = company_background.strip()
        company_block = f"""
【公司背景】（请结合此信息体现你对本公司的了解）：
{raw}
"""
        en_company_block = f"""
[Company Background] (use to show you've looked into the company):
{raw}
"""

    if language == "zh":
        user_prompt = f"""
根据以下候选人简历与岗位信息，帮我撰写一封中文求职冷邮件正文（不超过 200 字，不要包含称呼中的 HR 姓名）：

【候选人简历】（markdown）：
{resume_content}

【目标公司】：
{current_company}
{company_block}
【目标岗位】：
{target_job}

【岗位描述 JD】：
{job_description}
{feedback_block}
要求：
- 直接输出邮件正文内容，无需额外解释；
- 针对「目标公司」与「目标岗位」分析后撰写，体现你对该公司与该岗位的了解，做到一一对应，避免模板化、泛泛而谈；
- 明显体现候选人与岗位在经验和技能上的匹配；
- 语气真诚、简洁、专业，适合直接发送给 HR；
- 若上方有「必须全部体现的补充要求」，每条都必须写入正文，不可遗漏。
""".strip()
    else:
        en_feedback = ""
        if feedback_block:
            en_feedback = "\n[Requirements that must all appear in the body]:\n" + feedback_block
        user_prompt = f"""
You are writing a professional cold email (within 200 words) for a job application.

[Candidate Resume] (markdown):
{resume_content}

[Target Company]:
{current_company}
{en_company_block}

[Target Job Title]:
{target_job}

[Job Description]:
{job_description}
{en_feedback}

Please:
- Output only the email body without explanations;
- Tailor the email to this specific company and role; show that the candidate has looked into the company and the JD (one-to-one, not generic);
- Emphasize the strong match between the candidate and the role;
- Use concise, sincere, and professional tone;
- If there are requirement items above, include every one in the body.
""".strip()

    messages: List = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    # 限流/超时/断网时指数退避重试，最多 3 次（2、4、8 秒）
    last_exc = None
    for attempt in range(3):
        try:
            resp = llm.invoke(messages)
            return resp.content.strip()
        except Exception as exc:
            last_exc = exc
            if attempt < 2:
                delay = 2 ** (attempt + 1)
                time.sleep(delay)
    raise last_exc


__all__ = ["get_qwen_chat_model", "generate_cold_email"]

