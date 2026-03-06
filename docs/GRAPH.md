# 求职邮件 Agent 图结构说明

## 流程图（Mermaid）

```mermaid
flowchart LR
    START([开始]) --> DRAFT
    DRAFT[draft_email_node<br/>入口 · 生成草稿]
    DRAFT --> REVIEW
    REVIEW[human_review_node<br/>中断 · 人工审核]
    REVIEW -->|🟢 确认发送| SEND
    REVIEW -->|🔴 拒绝并跳过| E([结束])
    REVIEW -->|✍️ 补充说明<br/>重新生成| DRAFT
    SEND[send_email_node<br/>email_sender_tool 发邮件]
    SEND --> E

    style DRAFT fill:#e1f5fe
    style REVIEW fill:#fff3e0
    style SEND fill:#e8f5e9
```

**技术栈**：LangGraph · LLM（Qwen/DashScope）· SMTP（Foxmail）· Streamlit/CLI · email_log.csv

## 节点与边

| 节点 | 说明 |
|------|------|
| **draft_email_node** | **入口（Entry）**。根据简历 + 岗位描述生成冷邮件草稿，可带入多轮 `human_feedback`。 |
| **human_review_node** | 图在此处 **中断**（`interrupt_before`），等待人工选择。 |
| **send_email_node** | 仅当 `status=approved` 时调用 **email_sender_tool** 发邮件（含 PDF 附件），并写 `email_log.csv`。 |

## human_review_node 的三个选项

| 选项 | 行为 |
|------|------|
| 🟢 **确认发送** | 将 `status` 设为 `approved`，图继续执行 → `send_email_node` → 调用 **email_sender_tool** → 结束。 |
| 🔴 **拒绝并跳过** | 不进入 `send_email_node`，直接记一条「跳过」到 `email_log.csv`，本职位结束。 |
| ✍️ **补充说明 + 重新生成** | 将反馈追加到 `human_feedback`，`status=revise`，从 **draft_email_node** 重新跑一遍，再回到审核。 |

## 边与起止

- **START → draft_email_node**：入口由 `set_entry_point("draft_email_node")` 指定，你的理解正确。
- **draft_email_node → human_review_node**：固定边。
- **human_review_node → send_email_node**：仅在用户选择「确认发送」后由运行时接续。
- **send_email_node → END**：固定边。
- **human_review_node → draft_email_node**：通过「补充说明 + 重新生成」时，由 Runner/Streamlit 更新状态后重新从入口执行，图中无显式回边。

## 技术栈（简要）

- **LangGraph**：状态图、MemorySaver、interrupt
- **LLM**：通义千问（DashScope）
- **发信**：email_sender_tool（SMTP / Foxmail）、附件 resume.pdf
- **前端**：Streamlit（Web）或 `runner.py`（CLI）
- **日志**：`email_log.csv`（成功/跳过/失败）
