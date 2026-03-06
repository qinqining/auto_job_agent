"""
配置与环境变量管理模块。

通过 python-dotenv 读取 .env 文件中的配置，例如：
- DASHSCOPE_API_KEY
- FOXMAIL_USER
- FOXMAIL_AUTH_CODE
- EMAIL_SMTP_SERVER
- EMAIL_SMTP_PORT
- SENDER_NAME
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


load_dotenv()


@dataclass
class EmailConfig:
    """邮件发送相关配置。"""

    smtp_server: str
    smtp_port: int
    user: str
    auth_code: str
    sender_name: str


@dataclass
class LLMConfig:
    """LLM（DashScope Qwen）相关配置。"""

    api_key: str
    model_name: str = "qwen-plus"


def get_llm_config() -> LLMConfig:
    """
    获取 LLM 配置。

    如果环境变量缺失，将抛出 ValueError，提醒用户配置。
    """
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise ValueError("缺少环境变量 DASHSCOPE_API_KEY，请在 .env 中配置。")
    # 阿里云 dashscope SDK 默认读取 DASHSCOPE_API_KEY，此处仍返回方便其他组件使用
    return LLMConfig(api_key=api_key)


def get_email_config() -> EmailConfig:
    """
    获取邮件发送配置。

    默认以 Foxmail/QQ 邮箱为例，可通过环境变量覆盖：
    - EMAIL_SMTP_SERVER（默认 smtp.qq.com）
    - EMAIL_SMTP_PORT（默认 465）
    """
    user = os.getenv("FOXMAIL_USER")
    auth_code = os.getenv("FOXMAIL_AUTH_CODE")
    if not user or not auth_code:
        raise ValueError("缺少 FOXMAIL_USER 或 FOXMAIL_AUTH_CODE，请在 .env 中配置。")

    smtp_server = os.getenv("EMAIL_SMTP_SERVER", "smtp.qq.com")
    smtp_port_str: Optional[str] = os.getenv("EMAIL_SMTP_PORT", "465")
    try:
        smtp_port = int(smtp_port_str)
    except ValueError as exc:  # pragma: no cover - 非核心逻辑
        raise ValueError("EMAIL_SMTP_PORT 必须是整数。") from exc

    sender_name = os.getenv("SENDER_NAME", user)

    return EmailConfig(
        smtp_server=smtp_server,
        smtp_port=smtp_port,
        user=user,
        auth_code=auth_code,
        sender_name=sender_name,
    )


__all__ = ["EmailConfig", "LLMConfig", "get_email_config", "get_llm_config"]

