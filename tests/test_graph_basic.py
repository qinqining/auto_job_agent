"""
对图的基础构建与状态流转进行简单测试。

这里不会真实调用 DashScope 或 SMTP，仅验证图是否能被正常构建与执行。
"""

from __future__ import annotations

from auto_job_hunter_agent.graph_builder import build_graph
from auto_job_hunter_agent.state import build_initial_state


def test_graph_build_and_run_smoke():
    graph = build_graph()

    state = build_initial_state(
        resume_content="测试简历",
        current_company="测试公司",
        hr_email="hr@example.com",
        target_job="测试岗位",
        job_description="测试 JD",
    )

    # 使用一个固定的 thread_id 以便 MemorySaver 正常工作
    config = {"configurable": {"thread_id": "test-thread"}}

    # 执行一次直到 human_review_node 前中断
    last_values = None
    for values in graph.stream(state, config=config, stream_mode="values"):
        last_values = values

    assert last_values is not None
    # 至少应包含 email_draft 与 status 字段
    assert "email_draft" in last_values
    assert "status" in last_values

