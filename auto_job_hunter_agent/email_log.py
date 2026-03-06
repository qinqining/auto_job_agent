"""
统一邮件投递结果日志：成功 / 跳过 / 失败 均追加写入 email_log.csv。

字段：Timestamp, Company, Target_Job, HR_Email, Status, Message
- Status: 成功 | 跳过 | 失败
- Message: 报错信息或空
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path


def _log_path() -> Path:
    """项目根目录下的 email_log.csv。"""
    # 本文件在 auto_job_hunter_agent/email_log.py，parents[1] = 项目根
    return Path(__file__).resolve().parents[1] / "email_log.csv"


FIELDNAMES = ("Timestamp", "Company", "Target_Job", "HR_Email", "Status", "Message")

# 当前表头行（用于检测旧格式，避免新行与旧表头错位）
_EXPECTED_HEADER = ",".join(FIELDNAMES)


def _migrate_old_log_to_new_format(log_path: Path) -> None:
    """将旧版 email_log.csv（date,datetime,company,...）读入并按新表头写回，保证 Target_Job 不错位。"""
    text = log_path.read_text(encoding="utf-8")
    lines = text.strip().splitlines()
    if not lines:
        return
    first = lines[0].strip().lower()
    if first != "date,datetime,company,hr_email,target_job,status":
        return
    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # 跳过表头
    migrated = []
    for row in reader:
        if len(row) < 6:
            continue
        # 若第一列含 'T' 视为已是新格式顺序：Timestamp, Company, Target_Job, HR_Email, Status, Message
        if "T" in row[0] and ":" in row[0]:
            migrated.append({
                "Timestamp": row[0],
                "Company": row[1],
                "Target_Job": row[2],
                "HR_Email": row[3],
                "Status": row[4],
                "Message": row[5] if len(row) > 5 else "",
            })
        else:
            # 旧格式：date, datetime, company, hr_email, target_job, status
            migrated.append({
                "Timestamp": row[1] or row[0],
                "Company": row[2],
                "Target_Job": row[4],
                "HR_Email": row[3],
                "Status": row[5],
                "Message": "",
            })
    with log_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(migrated)


def append_email_log(
    company: str,
    target_job: str,
    hr_email: str,
    status: str,
    message: str = "",
) -> None:
    """
    追加一条投递结果到 email_log.csv。
    若文件不存在则创建并写入表头；若已存在但表头是旧格式，则先迁移为新表头再追加，保证 Target_Job 等列不错位。

    :param company: 公司名称
    :param target_job: 目标岗位
    :param hr_email: HR 邮箱
    :param status: 成功 | 跳过 | 失败
    :param message: 报错信息或空
    """
    log_path = _log_path()
    log_exists = log_path.is_file()
    need_header = True

    if log_exists:
        first_line = log_path.read_text(encoding="utf-8").splitlines()[0].strip()
        if first_line == _EXPECTED_HEADER:
            need_header = False
        else:
            # 旧表头会导致新行错位，迁移为新课头并保留原数据
            _migrate_old_log_to_new_format(log_path)
            need_header = False  # 迁移后已有表头

    row = {
        "Timestamp": datetime.now().isoformat(timespec="seconds"),
        "Company": company or "",
        "Target_Job": target_job or "",
        "HR_Email": hr_email or "",
        "Status": status,
        "Message": message or "",
    }
    with log_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not log_exists or need_header:
            writer.writeheader()
        writer.writerow(row)


__all__ = ["append_email_log", "FIELDNAMES"]
