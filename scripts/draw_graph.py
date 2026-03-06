"""
将本项目的 LangGraph 图转为 PNG 并显示；同时保存到本脚本所在目录（scripts/）。
"""

from __future__ import annotations

from pathlib import Path

from IPython.display import Image, display
from langchain_core.runnables.graph import MermaidDrawMethod

from auto_job_hunter_agent.graph_builder import build_graph

graph = build_graph()
png_bytes = graph.get_graph().draw_mermaid_png(
    draw_method=MermaidDrawMethod.API
)

# 保存到 scripts/ 下
_script_dir = Path(__file__).resolve().parent
out_path = _script_dir / "graph.png"
out_path.write_bytes(png_bytes)
print(f"已保存: {out_path}")

display(Image(png_bytes))
