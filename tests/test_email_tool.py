"""
对邮件发送 Tool 的组装逻辑进行简单测试。

使用临时文件模拟 resume.pdf，不实际连接 SMTP 服务器。
"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

from auto_job_hunter_agent.tools.email_sender_tool import send_email_with_resume_pdf


@mock.patch("auto_job_hunter_agent.tools.email_sender_tool.get_email_config")
@mock.patch("auto_job_hunter_agent.tools.email_sender_tool.smtplib.SMTP_SSL")
def test_send_email_tool_builds_message_and_calls_smtp(mock_smtp, mock_get_email_config, tmp_path):
    # 模拟配置
    mock_get_email_config.return_value = type(
        "Cfg",
        (),
        {
            "smtp_server": "smtp.example.com",
            "smtp_port": 465,
            "user": "user@example.com",
            "auth_code": "auth",
            "sender_name": "Tester",
        },
    )()

    # 创建临时 resume.pdf
    resume_pdf = tmp_path / "resume.pdf"
    resume_pdf.write_bytes(b"%PDF-1.4 test content")

    # 调用 Tool
    result = send_email_with_resume_pdf.invoke(
        {
            "to_email": "hr@example.com",
            "subject": "测试邮件",
            "body": "这是一个测试邮件正文。",
            "resume_pdf": str(resume_pdf),
        }
    )

    # 验证 SMTP 被调用
    assert mock_smtp.called
    assert "sent to hr@example.com" in result

