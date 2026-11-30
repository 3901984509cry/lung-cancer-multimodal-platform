"""Gradio entry point for the platform readiness dashboard."""

from __future__ import annotations

import gradio as gr

from common.registry import create_default_registry


STATUS_LABELS = {
    "planned": "待开发",
    "blocked": "受阻",
    "experimental": "实验中",
    "ready": "已验收",
}


def build_app() -> gr.Blocks:
    registry = create_default_registry()
    catalog = registry.catalog()
    online_ready = registry.online_ready()

    rows = [
        [
            module.display_name,
            module.task_type,
            STATUS_LABELS.get(module.status, module.status),
            "在线推理" if module.online else "离线实验",
            module.owner_role,
            module.summary,
        ]
        for module in catalog
    ]

    with gr.Blocks(title="肺癌多模态平台", analytics_enabled=False) as app:
        gr.Markdown("# 肺癌多模态分析平台")
        if online_ready:
            gr.Markdown(f"在线模块就绪：{len(online_ready)} 个")
        else:
            gr.Markdown(
                "当前没有通过验收的在线模块。模块完成资产核验、适配和测试后将在这里启用。"
            )

        with gr.Tabs():
            with gr.Tab("模块状态"):
                gr.Dataframe(
                    value=rows,
                    headers=["模块", "任务类型", "状态", "形态", "负责人", "当前说明"],
                    datatype=["str", "str", "str", "str", "str", "str"],
                    interactive=False,
                    wrap=True,
                )
            with gr.Tab("推理任务"):
                if online_ready:
                    gr.Markdown("存在已验收模块；接入模块专属输入表单后开放推理。")
                    gr.Dropdown(
                        choices=[
                            (module.display_name, module.module_id)
                            for module in online_ready
                        ],
                        label="模块",
                        interactive=False,
                    )
                else:
                    gr.Markdown("暂无可运行模块。")
                    gr.Button("提交推理", interactive=False)

    return app


if __name__ == "__main__":
    build_app().launch(server_name="127.0.0.1", server_port=7860)
