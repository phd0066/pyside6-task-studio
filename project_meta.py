# -*- coding: utf-8 -*-
# projects/MyPlugin/project_meta.py 插件配置模板
PROJECT_META = {
    "use_unified_ui": True,
    "execution_mode": "batch",       # "batch"=批量跑测一遍 | "loop"=循环巡检
    "show_invite_code": False,

    # 顶部「执行模式」下拉框及对应的任务类路径
    "task_modes": {
        0: "批量接口评测",
        1: "循环状态巡检",
    },
    "task_execution_modes": {
        0: "batch",
        1: "loop",
    },
    "task_registry": {
        0: "projects.MyPlugin.eval_batch_task.EvalBatchTask",
        1: "projects.MyPlugin.loop_monitor_task.LoopMonitorTask",
    },

    # 返回 {"status": "success", "step": "eval_batch_done"} 时自动追加到对应文件
    "save_rules": {
        "eval_batch_done": [
            {"file": "eval_results", "fields": ["info_1", "info_2", "info_3"]},
        ],
    },

    # 自动渲染到「参数配置 → 项目专属参数」面板
    # 支持 type: "text" | "password" | "int" | "checkbox" | "select"
    "extra_fields": [
        {
            "key": "api_endpoint",
            "label": "目标接口",
            "type": "text",
            "placeholder": "https://httpbin.org/get",
            "default": "",
            "persist": True,
        },
        {
            "key": "retry_times",
            "label": "失败重试",
            "type": "int",
            "min": 0,
            "max": 10,
            "default": 2,
        },
        {
            "key": "validate_json",
            "label": "JSON 校验",
            "type": "checkbox",
            "text": "校验返回体是否为合法 JSON",
            "default": True,
        },
        {
            "key": "env_mode",
            "label": "运行环境",
            "type": "select",
            "options": [("本地模拟", "mock"), ("联调环境", "staging")],
            "default": "mock",
        },
    ],
}
