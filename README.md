# Auto Job Hunter Agent

基于 **LangGraph**、**LangChain** 与 **阿里云通义千问 (DashScope)** 的求职冷邮件助手：根据你的简历与目标岗位自动生成邮件草稿，经人工确认后通过 SMTP 发送，并支持多轮修改与投递记录。

---

## 功能概览

- **简历驱动**：读取本地 `resume.md` 作为全局简历，结合每条岗位信息生成针对性邮件。
- **岗位列表**：从项目根目录的 `jobs.xlsx` 读取目标岗位，**由用户自行填写或维护**。
- **大模型撰写**：使用 Qwen-Plus 生成 200 字以内的求职冷邮件，支持固定开头/结尾与毕业院校等占位。
- **人工审核**：在发送前中断流程，展示草稿；支持「发送 / 放弃 / 补充说明后重新生成」三种操作，且支持多轮补充说明。
- **真实发信**：通过 LangChain Tool 封装 SMTP（如 Foxmail/QQ 邮箱），发送正文并附带 `resume.pdf` 附件。
- **投递日志**：所有结果（成功 / 跳过 / 失败）写入 `email_log.csv`，便于统计与回溯。
- **可选 Web 端**：提供 Streamlit 应用 `app.py`，可在浏览器中上传文件、批量投递并完成人机交互。

---

## 技术栈

| 类别     | 技术 |
|----------|------|
| 工作流   | LangGraph（StateGraph、MemorySaver、interrupt_before） |
| 大模型   | LangChain + 通义千问 (DashScope) |
| 发信     | SMTP（Foxmail/QQ 等）、Python `email.mime` |
| 数据     | Pandas（jobs.xlsx）、openpyxl |
| 前端     | Streamlit（可选） |

---

## 环境要求

- Python 3.10+
- 阿里云 DashScope API Key（用于 Qwen）
- 支持 SMTP 的邮箱及授权码（如 Foxmail/QQ 邮箱）

---

## 安装

```bash
git clone <your-repo-url>
cd auto_job_hunter_agent
pip install -r requirements.txt
```

---

## 配置

1. 复制环境变量示例并编辑：

   ```bash
   cp .env.example .env
   ```

2. 在 `.env` 中填写：

   | 变量 | 说明 |
   |------|------|
   | `DASHSCOPE_API_KEY` | 阿里云 DashScope API Key |
   | `DASHSCOPE_MODEL_NAME` | 模型名称，如 `qwen-plus` |
   | `FOXMAIL_USER` | 发信邮箱账号 |
   | `FOXMAIL_AUTH_CODE` | 邮箱授权码（非登录密码） |
   | `EMAIL_SMTP_SERVER` | SMTP 服务器，如 `smtp.qq.com` |
   | `EMAIL_SMTP_PORT` | 端口，如 `465` |
   | `SENDER_NAME` | 发件人显示名称（如你的姓名） |

3. 准备简历与岗位表：

   - **resume.md**：简历正文（Markdown），程序会据此生成邮件内容。
   - **resume.pdf**：PDF 简历，将作为邮件附件发送。
   - **jobs.xlsx**：目标岗位列表，**需用户自行填写**（见下节）。

---

## 岗位表 jobs.xlsx

程序从项目根目录读取 `jobs.xlsx`，按行处理。请自行维护该文件。

### 表头与列说明

支持**中文**或**英文**表头，程序会自动识别：

| 中文表头           | 英文表头           | 说明 |
|--------------------|--------------------|------|
| 公司名             | company            | 目标公司名称（必填） |
| 岗位名称           | target_job         | 岗位标题 |
| 岗位职责/工作要求  | job_description   | 岗位描述或 JD，用于生成邮件 |
| 公司背景           | company_background | 公司简介（可选，有则用于增强邮件针对性） |
| 投递链接           | apply_link         | 申请链接（可选） |
| HR邮箱             | hr_email           | HR 邮箱（**必填**才参与自动发信） |

- 若某行 **HR邮箱** 为空，该行会被跳过（仅生成草稿或仅记录链接时可不填）。
- 首次使用可运行 `python mock_data.py` 生成示例 `jobs.xlsx` 与 `resume.md`，再按需修改。

---

## 运行方式

### 命令行（推荐先试用）

```bash
# 可选：生成示例 jobs.xlsx 与 resume.md
python mock_data.py

# 启动主流程：按 jobs.xlsx 逐行生成草稿 → 终端确认 → 发信
python -m auto_job_hunter_agent.runner
```

流程说明：

1. 读取 `resume.md` 与 `jobs.xlsx`。
2. 对每一行岗位生成邮件草稿并在终端展示。
3. 根据提示输入：
   - `y` / `yes`：确认发送；
   - `n` / `no`：不发送并跳过该岗位；
   - 其他内容：作为「补充说明」触发重新生成，可多轮。
4. 确认发送后通过 SMTP 发信并附带 `resume.pdf`，结果写入 `email_log.csv`。

### Web 端（Streamlit）

```bash
streamlit run app.py
```

在浏览器中上传 `jobs.xlsx`、`resume.md`、`resume.pdf`，在侧栏配置 API Key 与邮箱信息后，点击「开始批量投递」，在页面上完成草稿确认与发送。

---

## 项目结构

```
auto_job_hunter_agent/
├── README.md
├── requirements.txt
├── .env.example
├── mock_data.py              # 生成示例 jobs.xlsx、resume.md
├── app.py                    # Streamlit Web 入口
├── resume.md                 # 简历正文（用户维护）
├── resume.pdf                # 简历 PDF 附件（用户准备）
├── jobs.xlsx                 # 岗位列表（用户填写）
├── email_log.csv             # 投递日志（程序生成）
├── auto_job_hunter_agent/
│   ├── __init__.py
│   ├── config.py             # 配置与 .env 加载
│   ├── state.py              # LangGraph 状态与 build_initial_state
│   ├── llm_client.py         # 通义千问调用与邮件生成
│   ├── email_log.py         # email_log.csv 写入
│   ├── graph_builder.py     # StateGraph 构建（draft → review → send）
│   ├── runner.py            # 命令行主流程
│   ├── nodes/
│   │   ├── draft_email_node.py
│   │   ├── human_review_node.py
│   │   └── send_email_node.py
│   └── tools/
│       └── email_sender_tool.py   # SMTP 发信 Tool
├── scripts/
│   └── draw_graph.py         # 将工作流图导出为 PNG
└── tests/
    ├── conftest.py
    ├── test_graph_basic.py
    └── test_email_tool.py
```

---

## 工作流与状态说明

- **图结构**：`draft_email_node` → `human_review_node`（此处中断）→ `send_email_node` → 结束；审核时选择「重新生成」会回到 `draft_email_node`。
- **状态隔离**：每条岗位使用独立 `thread_id`（如 `job-0`、`job-1`），状态不串线。
- **Checkpoint**：使用内存版 MemorySaver，不落盘；单次建议控制在数百条岗位以内。
- **容错**：单条岗位异常（如大模型超时、发信失败）会写入 `email_log.csv` 并跳过，不影响后续岗位。

---

## 测试

```bash
pytest tests/ -v
```

需在 `.env` 中配置 `DASHSCOPE_API_KEY` 等，部分测试会调用真实接口。

---

## 许可证与免责

本项目仅供学习与个人求职使用。使用本程序发送邮件前请确认符合目标公司及当地法律与招聘规范；发信行为及后果由使用者自行承担。
