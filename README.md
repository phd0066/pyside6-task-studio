# TaskStudio

基于 **PySide6** 的插件化多线程桌面任务与接口评测工作台。只需编写一个 `project_meta.py` 配置文件，即可自动生成任务模式切换、专属参数表单、多线程调度与结果落盘规则。

## 核心特性

- **插件化任务注册**：通过 `projects/<Plugin>/project_meta.py` 声明模式名称、任务类路径、动态表单字段与自动保存规则，无需手改 UI 文件。
- **双执行引擎**：内置 `batch`（`QThreadPool` 并发批处理）和 `loop`（`QThread` 循环巡检）两种运行模式，支持协作式停止与任务状态实时刷新。
- **统一现代化桌面 UI**：基于 `gui/studio_ui.py` + `gui/main.ui` 提供极光/暮色双主题工作台、表格搜索过滤、实时日志面板与参数配置弹窗。
- **线程安全配置与网络层**：`core/app_settings.py` 与 `utils/tools.py` 支持跨进程文件锁与原子写入；`core/network.py` 封装代理检测与网络会话管理。
- **开箱即用示例插件**：内置 `projects/DemoEval`，默认开启本地离线模拟模式，无需联网即可体验 HTTP/API 批量评测与循环巡检两种流程。

## 目录结构

```text
pyside6-task-studio/
├── app.py                     # 应用启动入口（支持 --project / --settings）
├── project_meta.py            # 插件配置模板示例
├── requirements.txt           # Python 依赖清单
├── core/
│   ├── app_settings.py        # 配置持久化与默认值管理
│   ├── controller.py          # 主控制器（任务生命周期、表格/日志绑定）
│   ├── default_batch_task.py  # 默认批量任务执行器
│   ├── network.py             # 网络会话与代理工具
│   ├── project_registry.py    # 动态插件发现、AST 扫描与元数据加载
│   ├── run_controller.py      # 运行态启停控制
│   ├── signals.py             # Qt 信号定义
│   ├── yanghao_loop_thread.py # 循环模式线程封装
│   └── yanghao_runnable.py    # 批处理 QRunnable 封装
├── gui/
│   ├── main.ui                # 通用界面模板
│   ├── studio_ui.py           # 现代化工作台主窗口
│   ├── settings_dialogs.py    # 设置对话框
│   ├── ui_effects.py          # 主题视觉特效与状态提示
│   └── img.py / img.qrc       # Qt 资源文件
├── projects/
│   └── DemoEval/              # 示例插件（批量接口评测 + 循环状态巡检）
├── resources/images/          # 背景图与图标资源
└── utils/                     # 文件锁、路径解析、随机值与请求辅助
```

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py --project DemoEval
```

- 在「参数配置 → 项目专属参数」中默认勾选 **离线演示**，点击开始即可离线体验多线程执行与表格实时更新。
- 取消勾选 **离线演示** 后，可填入任意测试 HTTP/JSON 接口地址进行真实请求延迟与 JSON 解析校验。

## 10 行配置新增插件

1. 在 `projects/<YourPlugin>/` 下创建 `project_meta.py`（可参考根目录 [project_meta.py](project_meta.py)）。
2. 在插件目录中实现一个带 `run_one(self, stop_flag=None) -> dict` 方法的任务类。
3. 运行 `python app.py --project <YourPlugin>`，框架会自动扫描、生成表单并绑定多线程执行引擎。
