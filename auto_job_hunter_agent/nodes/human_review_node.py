"""
human_review_node 节点：

由于项目要求在该节点 **之前** 使用 LangGraph 的 interrupt_before 机制中断，
实际的人机交互（打印草稿 & 等待 y/n）会在 runner 中完成。

因此该节点本身的逻辑可以非常轻量，仅作为状态流转的占位节点。
"""

from __future__ import annotations

from ..state import JobHunterState


def human_review_node(state: JobHunterState) -> JobHunterState:
    """
    LangGraph 节点函数：人工审核占位节点。

    按当前设计：
    - 在执行到本节点之前，工作流会被 interrupt_before 中断；
    - runner 程序会从 Checkpointer 中读取最新 State，打印邮件草稿并询问用户是否发送；
    - 用户选择后，runner 会更新 State["status"]（例如 "approved"/"rejected"），然后恢复图执行；
    - 本节点可以简单地原样返回状态，也可以根据 status 做日志记录等。
    """
    print("[human_review_node] start, current status:", state.get("status"))
    # 这里不做任何修改，直接返回 state。
    print("[human_review_node] end, status unchanged:", state.get("status"))
    return state


__all__ = ["human_review_node"]

