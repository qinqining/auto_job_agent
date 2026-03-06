import textwrap
from pathlib import Path

import pandas as pd


def generate_jobs_excel(path: Path) -> None:
    """
    生成一个示例 jobs.xlsx，用于测试。
    列包含：
    - company: 公司名称
    - hr_email: HR 邮箱
    - target_job: 目标岗位名称
    - job_description: 岗位描述
    """
    data = [
        {
            "company": "示例科技有限公司",
            "hr_email": "hr@example.com",
            "target_job": "资深 AI Agent 架构师",
            "job_description": "负责基于大模型和 LangGraph 设计智能 Agent 流程，优化求职自动化、业务自动化等场景。",
        },
        {
            "company": "未来智能股份有限公司",
            "hr_email": "talent@example.com",
            "target_job": "LLM 应用工程师",
            "job_description": "参与大模型落地项目，开发 LangChain/LangGraph 应用，提升企业内部效率。",
        },
    ]
    df = pd.DataFrame(data)
    df.to_excel(path, index=False)


def generate_resume_md(path: Path) -> None:
    """
    生成一个示例 resume.md，用于测试。
    实际使用时建议用你的真实简历覆盖该文件。
    """
    content = textwrap.dedent(
        """
        # 张三 - 资深 AI Agent 架构师

        - 十年后端与架构经验，三年大模型与 LangChain/LangGraph 实战经验
        - 熟悉 Python / 微服务 / 云原生，擅长系统设计与性能优化
        - 主导过多个人工智能应用落地，包括自动化客服、文档问答、任务编排 Agent 等

        ## 技能
        - 编程语言：Python, Go, TypeScript
        - AI/LLM：LangChain, LangGraph, OpenAI, Qwen, DashScope
        - 数据处理：Pandas, SQL, NoSQL

        ## 项目经历
        - 基于 LangGraph 构建企业级多 Agent 协同平台，支持审批流自动化、报告生成等场景
        - 搭建自动化求职邮件发送 Agent，支持多岗位批量投递与个性化优化
        """
    ).strip() + "\n"
    path.write_text(content, encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent

    jobs_path = root / "jobs.xlsx"
    resume_md_path = root / "resume.md"

    generate_jobs_excel(jobs_path)
    print(f"已生成示例职位文件: {jobs_path}")

    generate_resume_md(resume_md_path)
    print(f"已生成示例简历文件: {resume_md_path}")

    print("请将你的真实 PDF 简历命名为 'resume.pdf' 放在项目根目录。")


if __name__ == "__main__":
    main()

