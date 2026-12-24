# 王毅达：覆盖率与集成说明

本文件是王毅达（覆盖率与集成）的模块说明与验收记录，供课程报告“王毅达部分”和最终答辩引用。运行环境与复现步骤见[环境搭建](环境搭建.md)，整体交付清单见[项目交付汇总](项目交付汇总.md)。

## 1. 王毅达负责的链路

王毅达把栗明宇的加载器、马鑫蕊的执行器、刘思泽的报告器串成一条可以交付的命令行链路，并负责“电表”和“出厂检验”：

1. **覆盖率生命周期**（`coverage_tracker.py`）：在导入目标模块之前开始记录，测试结束（包括失败与加载异常）在 `finally` 里停表、存盘；可按需导出 HTML。
2. **命令行与退出码**（`cli.py`、`main.py`、`__main__.py`）：参数解析、流程编排、把结果翻译成进程退出码。
3. **发行包**（`pyproject.toml`、`MANIFEST.in`、`requirements.txt`）：依赖声明、控制台入口、wheel 与 sdist 的打包边界。
4. **集成测试**（`tests/test_e2e.py`、`tests/test_cli.py`、`tests/test_coverage.py`）：用子进程跑真实入口，守住 README 里的命令、退出码和产物。
5. **环境说明与最终复现**（`docs/环境搭建.md`）：conda / venv 两条路径、Windows 上的坑、验收命令与版本矩阵。

## 2. 覆盖率生命周期

调用顺序是硬约束：**先启动测量，再导入目标模块**。被测模块在 import 期间执行的行（例如函数定义前的常量、类体）如果晚一步启动就会永久漏记。`tests/test_framework.py` 中的 `test_coverage_in_a_fresh_process_includes_module_import` 用子进程验证了第 1 行被计入且未标为缺失。

失败路径同样要落盘：`cli.py` 用 `try/finally` 包住加载与执行，无论测试通过、失败还是加载抛错，只要测量已经启动，就会先停表存盘，再生成报告。HTML 报告在 `stop()` 之后调用，因此故意失败的运行也会产出 `htmlcov/index.html`（`test_html_report_is_written_for_failing_run`）。

### source 与 omit

| 规则 | 行为 |
| --- | --- |
| `--coverage-source` | 指定测量范围，可重复；不指定时退回当前工作目录，并在 stderr 给出警告 |
| 默认排除 | `contract_test/`、`tests/`、`main.py`、`test_*.py`、`*_test.py`、`examples/demo_failures.py`、虚拟环境目录 |
| 框架自测 | 以 `contract_test` 为 source 时自动不再排除框架；测整个目录（`--coverage-source .`）时用 `--include-framework` 强制纳入 |
| 未知 source | 只提示 `No target source lines were recorded`，不崩溃、不生成假报告 |

### 覆盖率口径

百分比的分母是 `--coverage-source` 范围内的**所有文件**，不是“这轮测试碰过的文件”。`examples` 包里 `batch_ops.py` 只有 `complex_contracts_test` 会触发，因此同一套命令会得到三个数：

| 命令 | 整包 | 说明 |
| --- | --- | --- |
| `math_ops_test --coverage-source examples` | 40% | `math_ops.py` 89%，`batch_ops.py` 本轮未触发 |
| `complex_contracts_test --coverage-source examples` | 100% | 覆盖两个文件，5 个测试 |
| `math_ops_test --coverage-source examples.math_ops` | 89% | 单文件口径 |

报告与演示引用百分比时必须带上口径；项目概述里“每条测试覆盖率 +12%”是展示设想，未实现，报告中的指标一律使用实测整轮行覆盖率。

## 3. 退出码约定

| 退出码 | 含义 | 典型场景 |
| --- | --- | --- |
| 0 | 测试通过（允许跳过、预期失败） | `examples.math_ops_test` |
| 1 | 测试失败（断言失败 / 契约违约 / 普通异常 / unexpected success） | `examples.demo_failures` |
| 2 | 这一轮没有完整交付：参数、加载、文件读写、报告写入错误 | 不存在的模块、空测试模块、`--json` 指向目录、`--output-dir` 指向文件、目标模块 import 时 `sys.exit()` |

两个需要组内知道的取舍：

- **2 优先于 1**：测试已经失败（本应返回 1），但 `--json` 或 `--html-dir` 写不出去时返回 2。理由是本轮报告没有完整交付，不能对使用者谎报“只是一般失败”。对应测试 `test_unwritable_json_reports_configuration_error_after_failure`。
- **import 期 `SystemExit` 不算通过**：早期版本里目标模块在 import 时调 `sys.exit(0)` 会让进程退出 0 且没有任何报告；现在 loader 将其包成 `TestLoadError`，CLI 返回 2，并保留自己的 `SystemExit` 兜底作为第二层防御。

## 4. 发行包

| 产物 | 内容 | 验证 |
| --- | --- | --- |
| wheel | 仅 `contract_test/` + 元数据 + `entry_points.txt`（约 14.7 KB） | 装进 3.11.5 干净 venv，仓库外目录运行控制台入口成功 |
| sdist | `MANIFEST.in` 收齐源码、`examples/`、`docs/`、`demo.ipynb`、`requirements.txt` 等 46 个文件（约 98 KB） | 从 sdist 离线安装进干净 venv，仓库外运行 `contract-test` 成功（2 个测试、100%、HTML/JSON 齐全） |

控制台入口的一个修复：console script 启动时 `sys.path[0]` 是 `Scripts\`，不像 `python main.py` 那样自带当前目录，导致安装后找不到用户自己的测试模块。现在 CLI 启动时把当前工作目录前置进 `sys.path`（见 `test_module_next_to_working_directory_is_importable`）。

sdist 元数据生成要求 `setuptools>=68`；本机干净 venv 自带的 65.5.0 会报 `metadata-generation-failed`，离线升级 setuptools 后通过。

## 5. 集成测试清单

| 文件 | 覆盖 | 用例数 |
| --- | --- | --- |
| `tests/test_e2e.py` | README 里的命令、栗明宇的新示例、JSON 中契约详情与马鑫蕊/刘思泽的联动、Notebook 目标模块存在性、报告产物齐全 | 10 |
| `tests/test_cli.py` | argparse 错误、告警、深路径 JSON、不可写报告、空模块、import 期 sys.exit、`-m contract_test`、同级模块导入 | 13 |
| `tests/test_coverage.py` | 数据落盘、未知 source 退化、HTML（成功/失败）、框架覆盖开关、`--no-coverage` 无产物、加载失败仍保存数据 | 10 |
| 其他（栗明宇/马鑫蕊/刘思泽与基线） | `test_framework.py`（8）、`test_loader.py`（9）、`test_engine.py`（12）、`test_runner.py`（12）、`test_reporter.py`（4） | 45 |

合计 **78 个用例**，在 Python 3.10.22 / 3.11.5 / 3.12.16 / 3.13.18 上全部通过（icontract 2.7.3；coverage 7.16.0 与 7.18.0），耗时约 10–11 秒。

## 6. 合并前的集成检查单

1. `python -m unittest discover -s tests` → 全绿；
2. `python main.py examples.math_ops_test --coverage-source examples --html-dir artifacts/htmlcov` → 退出 0、整包 40%、HTML 存在；
3. `python main.py examples.demo_failures --coverage-source examples --json artifacts/demo.json` → 退出 1、四类事件、JSON 与 console 一致；
4. `python main.py examples.not_found --no-coverage` → 退出 2；
5. `python main.py examples.complex_contracts_test --coverage-source examples` → 退出 0、整包 100%；
6. 在装有 nbclient/ipykernel 的内核里整本执行 `demo.ipynb` → 6 个代码单元无错误，产物落在 `artifacts/notebook-demo/`。

## 7. 未完成与边界

- 单条测试的覆盖率增量统计（“+12%”）未实现，属于 Future Work；契约运行时检查不等于自动生成测试数据。
- CrossHair 未引入，可选入口未做；按分工文档作为 Future Work。
- sdist 已验证可离线安装与运行；未发布到 PyPI，也未做 Windows 之外的平台验证。
- 覆盖率数据文件同目录并发运行会互相覆盖，本课程按串行使用，未做 combine。
