"""
主程序入口：

1. 读取本地 resume.md 作为全局简历记忆；
2. 使用 pandas 读取 jobs.xlsx；
3. 逐行构造 State，并调用 LangGraph 工作流执行；
4. 在 human_review_node 前通过 interrupt_before 中断，打印草稿并询问是否发送；
5. 根据用户输入 y/n 更新 State.status，恢复图执行，最终决定是否调用真实发件节点。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from .email_log import append_email_log
from .graph_builder import build_graph
from .state import JobHunterState, build_initial_state


def _load_resume_md(root: Path) -> str:
    """读取项目根目录下的 resume.md 作为全局简历记忆。"""
    resume_path = root / "resume.md"
    if not resume_path.is_file():
        raise FileNotFoundError(f"未找到简历文件: {resume_path}，请先运行 mock_data.py 或自行创建。")
    return resume_path.read_text(encoding="utf-8")


def _load_jobs_excel(root: Path) -> pd.DataFrame:
    """读取项目根目录下的 jobs.xlsx。若文件损坏或格式错误则抛出明确异常。"""
    jobs_path = root / "jobs.xlsx"
    if not jobs_path.is_file():
        raise FileNotFoundError(
            f"未找到职位文件: {jobs_path}。请自行准备 jobs.xlsx 或运行 mock_data.py 生成示例数据。"
        )
    try:
        return pd.read_excel(jobs_path)
    except Exception as e:
        raise ValueError(
            f"读取 jobs.xlsx 失败，请确认文件为合法 Excel 格式且未被占用。错误: {e}"
        ) from e


def _row_to_job_fields(row: pd.Series) -> Dict[str, str]:
    """
    将 Excel 一行转为统一字段（支持中文表头与英文表头）。
    表头对应：公司名/company, 岗位名称/target_job, 岗位职责/工作要求/job_description,
    公司背景/company_background, 投递链接/apply_link, HR邮箱/hr_email。
    """
    def get(key_choices: tuple[str, ...]) -> str:
        for k in key_choices:
            if k in row.index:
                v = row.get(k)
                if pd.isna(v):
                    return ""
                return str(v).strip()
        return ""

    return {
        "company": get(("公司名", "company")) or "",
        "target_job": get(("岗位名称", "target_job")) or "",
        "job_description": get(("岗位职责/工作要求", "job_description")) or "",
        "company_background": get(("公司背景", "company_background")) or "",
        "apply_link": get(("投递链接", "apply_link")) or "",
        "hr_email": get(("HR邮箱", "hr_email")) or "",
    }


def _print_email_draft(state: JobHunterState) -> None:
    """在终端中打印当前邮件草稿及关键信息，便于人工审核。"""
    print("\n================= 邮件草稿预览 =================")
    print(f"目标公司: {state.get('current_company', '')}")
    print(f"目标岗位: {state.get('target_job', '')}")
    print(f"HR 邮箱 : {state.get('hr_email', '')}")
    print("----------------------------------------------")
    print(state.get("email_draft", "（暂无邮件草稿）"))
    print("==============================================")


def _ask_user_decision() -> tuple[str, str]:
    """
    询问用户对当前草稿的处理方式：
    - 'y' 或 'yes'：发送邮件；
    - 'n' 或 'no'：不发送并结束该职位流程；
    - 其他任意非空输入：视为希望「重新生成」，该输入作为 human_feedback 传回状态。

    返回：(decision, human_feedback)
    decision 取值：
    - 'send'：发送；
    - 'discard'：不发送直接结束；
    - 'revise'：带人工反馈重新生成草稿。
    """
    print("请输入指令：")
    print("  y / yes  ->  发送当前邮件")
    print("  n / no   ->  不发送，结束该职位")
    print("  其他任意内容 ->  作为补充说明，重新生成邮件草稿")

    while True:
        user_input = input("你的选择（或补充说明）：").strip()
        lower = user_input.lower()

        if lower in {"y", "yes"}:
            return "send", ""
        if lower in {"n", "no"}:
            return "discard", ""
        if user_input:
            # 任意非空自定义文本，视为人工补充说明，用于重新生成
            return "revise", user_input

        print("输入为空，请重新输入。")


def _ask_apply_previous_feedback(prev_feedback: str) -> bool:
    """
    询问用户是否将上一轮职位的人工补充说明应用到当前职位。

    返回 True 表示应用，False 表示不应用。
    """
    print("\n--- 跨职位沿用 ---")
    print(f"上一轮补充说明：{prev_feedback}")
    while True:
        choice = input("是否应用到本职位？(y/n): ").strip().lower()
        if choice in {"y", "yes"}:
            return True
        if choice in {"n", "no"}:
            return False
        print("请输入 y 或 n。")


def run_once_for_job(
    *,
    graph,
    initial_state: JobHunterState,
    thread_id: str,
) -> JobHunterState:
    """
    针对单条职位记录执行图，可多轮人工反馈：
    - 每一轮执行至 human_review_node 前自动中断；
    - 人工审核后可选择：发送 / 放弃 / 带补充说明重新生成草稿；
    - 若选择重新生成，则带着 human_feedback 再跑一轮 draft_email_node。
    """
    config = {"configurable": {"thread_id": thread_id}}

    # 当前状态，初始为 initial_state，后续在「重新生成」时会被更新
    current_state: JobHunterState = initial_state

    while True:
        last_values: Dict[str, Any] | None = None

        # 执行图：从当前状态出发，直到 human_review_node 前被中断
        for values in graph.stream(current_state, config=config, stream_mode="values"):
            last_values = values

        # 从 Checkpointer 中获取最新状态
        state_snapshot = graph.get_state(config)
        current_state = state_snapshot.values  # type: ignore[assignment]

        # 打印草稿并让用户决定下一步
        _print_email_draft(current_state)
        decision, human_feedback = _ask_user_decision()

        if decision == "send":
            current_state["status"] = "approved"
            if human_feedback:
                current_state["human_feedback"] = human_feedback

            # 更新状态并继续执行剩余节点（human_review_node -> send_email_node）
            graph.update_state(config, current_state)  # type: ignore[arg-type]

            for values in graph.stream(None, config=config, stream_mode="values"):
                last_values = values

            if last_values is not None:
                final_state = JobHunterState(**last_values)
            else:
                final_state = graph.get_state(config).values  # type: ignore[assignment]

            print(f"本次投递最终状态: {final_state.get('status')}")
            return final_state

        if decision == "discard":
            current_state["status"] = "rejected"
            append_email_log(
                current_state.get("current_company", ""),
                current_state.get("target_job", ""),
                current_state.get("hr_email", ""),
                "跳过",
                "",
            )
            graph.update_state(config, current_state)  # type: ignore[arg-type]
            print("用户选择不发送该邮件，流程结束。")
            return current_state

        # decision == "revise"：带人工补充说明重新生成草稿（累积多轮反馈，不覆盖）
        current_state["status"] = "revise"
        existing_feedback = current_state.get("human_feedback", "")
        if existing_feedback:
            current_state["human_feedback"] = f"{existing_feedback}\n\n{human_feedback}"
        else:
            current_state["human_feedback"] = human_feedback
        graph.update_state(config, current_state)  # type: ignore[arg-type]
        print("已记录人工补充说明，将根据反馈重新生成邮件草稿。")
        # 循环继续，使用更新后的 current_state 再跑一轮 draft_email_node -> human_review_node


def main() -> None:
    root = Path(__file__).resolve().parents[1]

    try:
        resume_content = _load_resume_md(root)
    except FileNotFoundError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"读取 resume.md 失败: {e}")
        sys.exit(1)

    try:
        jobs_df = _load_jobs_excel(root)
    except (FileNotFoundError, ValueError) as e:
        print(f"错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"加载 jobs.xlsx 失败，请确认文件为合法 Excel。{e}")
        sys.exit(1)

    graph = build_graph()

    print("已构建 LangGraph 工作流，开始逐行处理 jobs.xlsx 中的职位信息...\n")

    last_job_feedback: str = ""
    for idx, row in jobs_df.iterrows():
        fields = _row_to_job_fields(row)
        current_company = fields["company"]
        hr_email = fields["hr_email"]
        target_job = fields["target_job"]
        job_description = fields["job_description"]
        company_background = fields["company_background"]

        if not current_company:
            print(f"[跳过] 第 {idx} 行：公司名为空。")
            continue
        if not hr_email:
            print(f"[跳过] 第 {idx} 行：HR 邮箱为空（仅投递链接的岗位需人工投递）。")
            continue

        print(f"\n========= 处理第 {idx} 行职位 =========")
        print(f"公司: {current_company}")
        print(f"岗位: {target_job}")
        print(f"HR 邮箱: {hr_email}")

        initial_state = build_initial_state(
            resume_content=resume_content,
            current_company=current_company,
            hr_email=hr_email,
            target_job=target_job,
            job_description=job_description,
            company_background=company_background,
        )

        if last_job_feedback:
            if _ask_apply_previous_feedback(last_job_feedback):
                initial_state["human_feedback"] = last_job_feedback

        thread_id = f"job-{idx}"
        try:
            result_state = run_once_for_job(
                graph=graph, initial_state=initial_state, thread_id=thread_id
            )
            last_job_feedback = result_state.get("human_feedback", "")
        except KeyboardInterrupt:
            print("\n用户中断执行，程序退出。")
            sys.exit(1)
        except Exception as e:
            # 单条失败不拖死整批：记录日志并继续下一家
            append_email_log(
                current_company,
                target_job,
                hr_email,
                "失败",
                str(e),
            )
            print(f"[失败] 第 {idx} 行处理异常，已记录并跳过: {e}")
            continue


if __name__ == "__main__":
    main()

