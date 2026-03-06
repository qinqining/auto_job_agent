"""
邮件发送 Tool：使用 Foxmail 邮箱通过 SMTP 发送邮件，并挂载本地 resume.pdf 作为附件。

该模块会被封装为 LangChain Tool，供 LangGraph 节点调用。
"""

from __future__ import annotations

import os
import smtplib
import time
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path

from langchain.tools import tool

from ..config import get_email_config


def _build_email_message(
    *,
    to_email: str,
    subject: str,
    body: str,
    resume_pdf_path: Path,
) -> MIMEMultipart:
    """
    构造带有文本正文与 PDF 附件的邮件对象。
    """
    email_conf = get_email_config()

    msg = MIMEMultipart()
    # 发件人显示名若含中文等非 ASCII，需按 RFC2047 编码，否则 QQ 等邮箱会拒收
    display_name = (email_conf.sender_name or "").strip() or email_conf.user
    encoded_name = Header(display_name, "utf-8").encode()
    msg["From"] = formataddr((encoded_name, email_conf.user))
    msg["To"] = to_email
    msg["Subject"] = Header(subject, "utf-8").encode() if subject else ""

    # 文本正文（使用 UTF-8 编码）
    msg.attach(MIMEText(body, "plain", "utf-8"))

    if not resume_pdf_path.is_file():
        print(f"[email_sender_tool] 附件路径不存在: {resume_pdf_path}")
        raise FileNotFoundError(f"未找到简历附件文件: {resume_pdf_path}")

    # 附件：PDF 简历，"rb" 是文件打开模式，表示二进制读取，PDF、图片、视频属于二进制文件
    with resume_pdf_path.open("rb") as f:
        pdf_bytes = f.read()
    print(f"[email_sender_tool] 附件文件: {resume_pdf_path}, 大小: {len(pdf_bytes)} 字节")
    part = MIMEApplication(pdf_bytes, _subtype="pdf")
    part.add_header("Content-Disposition", "attachment", filename=resume_pdf_path.name)
    msg.attach(part)
    print(f"[email_sender_tool] 邮件已添加附件, 当前 MIME 部分数: {len(msg.get_payload())}")

    return msg


@tool("send_email_with_resume_pdf", return_direct=False)
def send_email_with_resume_pdf(
    to_email: str,
    subject: str,
    body: str,
    resume_pdf: str = "resume.pdf",
) -> str:
    """
    使用 Foxmail SMTP 发送带有 resume.pdf 附件的邮件。

    参数：
    - to_email: 收件人邮箱（HR 邮箱）
    - subject: 邮件主题
    - body: 邮件正文（纯文本）
    - resume_pdf: 简历 PDF 文件名或路径（默认项目根目录下的 'resume.pdf'）

    返回：
    - 简单的状态字符串（例如 "sent" 或错误信息）
    """
    email_conf = get_email_config()

    # 解析附件路径：优先认为是绝对路径，否则认为相对当前工作目录
    resume_pdf_path = Path(resume_pdf)
    if not resume_pdf_path.is_absolute():
        resume_pdf_path = Path(os.getcwd()) / resume_pdf_path
    print(f"[email_sender_tool] 当前工作目录: {os.getcwd()}, 解析后附件路径: {resume_pdf_path.resolve()}, 文件存在: {resume_pdf_path.is_file()}")

    msg = _build_email_message(
        to_email=to_email,
        subject=subject,
        body=body,
        resume_pdf_path=resume_pdf_path,
    )

    raw_message = msg.as_string()
    print(f"[email_sender_tool] 待发送邮件总大小: {len(raw_message)} 字节 (含正文+附件)")

    # 瞬时网络/超时错误可重试，认证/收件人错误不重试
    def _is_transient(exc: BaseException) -> bool:
        msg = str(exc).lower()
        if "535" in msg or "auth" in msg or "550" in msg or "invalid" in msg:
            return False
        if isinstance(exc, (TimeoutError, OSError, ConnectionError)):
            return True
        if "timeout" in msg or "connection" in msg or "reset" in msg or "refused" in msg:
            return True
        return False

    last_exc = None
    for attempt in range(3):
        try:
            with smtplib.SMTP_SSL(email_conf.smtp_server, email_conf.smtp_port) as server:
                server.login(email_conf.user, email_conf.auth_code)
                server.sendmail(email_conf.user, [to_email], raw_message)
            return f"sent to {to_email}"
        except Exception as exc:  # pragma: no cover - 依赖外部网络与 SMTP
            last_exc = exc
            if attempt < 2 and _is_transient(exc):
                time.sleep(2 + attempt)
                continue
            return f"failed: {exc}"
    return f"failed: {last_exc}"  # 三次均为瞬时错误后仍失败时


__all__ = ["send_email_with_resume_pdf"]

