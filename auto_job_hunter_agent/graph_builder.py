"""
使用 LangGraph.StateGraph 构建求职邮件发送工作流。

节点顺序：draft_email_node -> human_review_node -> send_email_node
岗位列表由用户自行维护 jobs.xlsx 提供。

状态机与内存说明：
- 每条职位使用独立 thread_id（如 job-0, job-1），状态隔离，不会串线。
- MemorySaver 为进程内内存存储，不落盘；大批量时每个 thread 的 checkpoint 会常驻内存。
- 建议单次批量控制在数百条以内；若需上万条可考虑分批次运行或改用可淘汰的 checkpoint 后端。
"""

from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from .nodes import draft_email_node, human_review_node, send_email_node
from .state import JobHunterState


def _route_after_review(state: JobHunterState) -> str:
    """人工审核后按 status 分支：approved→发邮件，revise→重新起草，否则→结束。"""
    status = (state.get("status") or "").strip().lower()
    if status == "approved":
        return "send_email_node"
    if status == "revise":
        return "draft_email_node"
    return "__end__"


def build_graph() -> StateGraph:
    builder = StateGraph(JobHunterState)

    # 1. 注册所有节点
    builder.add_node("draft_email_node", draft_email_node)
    builder.add_node("human_review_node", human_review_node)
    builder.add_node("send_email_node", send_email_node)

    # 2. 设置入口
    builder.set_entry_point("draft_email_node")

    # 3. 设置普通边
    builder.add_edge("draft_email_node", "human_review_node")
    builder.add_edge("send_email_node", END)

    # 4. 设置条件边 (核心修改点：加入 path_map 字典)
    # 注意：确保这行代码在函数中只出现一次！
    builder.add_conditional_edges(
        "human_review_node", 
        _route_after_review,
        {
            "send_email_node": "send_email_node",
            "draft_email_node": "draft_email_node",
            "__end__": END
        }
    )

    memory = MemorySaver()
    return builder.compile(
        checkpointer=memory,
        interrupt_before=["human_review_node"],
    )


__all__ = ["build_graph"]

