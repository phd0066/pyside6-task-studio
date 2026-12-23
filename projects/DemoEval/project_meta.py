# -*- coding: utf-8 -*-
PROJECT_META = {
    "use_unified_ui": True,
    "execution_mode": "batch",
    "show_invite_code": False,
    "show_batch_fields": True,
    "task_modes": {
        0: "HTTP/API 批量接口评测",
        1: "定时状态巡检（循环模式）",
    },
    "task_execution_modes": {
        0: "batch",
        1: "loop",
    },
    "task_registry": {
        0: "projects.DemoEval.eval_batch_task.EvalBatchTask",
        1: "projects.DemoEval.loop_monitor_task.LoopMonitorTask",
    },
    "save_rules": {
        "eval_batch_done": [
            {"file": "eval_results", "fields": ["info_1", "info_2", "info_3"]},
        ],
        "loop_check_done": [
            {"file": "monitor_results", "fields": ["info_1", "data"]},
        ],
    },
    "extra_fields": [
        {
            "key": "api_endpoint",
            "label": "目标接口",
            "type": "text",
            "placeholder": "https://httpbin.org/get",
            "default": "https://httpbin.org/get",
            "persist": True,
        },
        {
            "key": "timeout_sec",
            "label": "超时(秒)",
            "type": "int",
            "min": 1,
            "max": 60,
            "default": 5,
        },
        {
            "key": "retry_times",
            "label": "失败重试",
            "type": "int",
            "min": 0,
            "max": 5,
            "default": 1,
        },
        {
            "key": "offline_mock",
            "label": "离线演示",
            "type": "checkbox",
            "text": "启用本地模拟响应（无需联网即可演示）",
            "default": True,
        },
    ],
}
