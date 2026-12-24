# 马鑫蕊：契约执行核心交付记录

本说明只覆盖马鑫蕊负责的执行引擎、契约元数据适配、独立回归和技术说明；`models.py`、报告、CLI、加载器及示例保持各自负责人的边界。

## 第一天：基础契约行为与回归（已完成）

交付文件：`contract_test/engine.py`、`contract_test/contract_runner.py`、`tests/test_engine.py`、`tests/test_runner.py`。

- 异常分类优先识别 `ViolationError`，再识别 `AssertionError`，其余为普通错误。自定义异常按实际 Python 类型分类，不根据异常文本猜测契约违约。
- 验证 `require` 失败不会执行函数体和 `ensure`；`ensure` 失败时函数体只执行一次。框架不会为重建错误信息再次运行目标函数或条件。
- 契约元数据适配沿 `__wrapped__` 查找，支持未复制 `__dict__` 的透明包装器，并对重复契约对象去重。无法读取条件源码时保留 `<source unavailable>`。
- runner 将异常记录集中到 `_record_exception()`；原始异常消息及 traceback 原样保存，测试失败后仍交由 `unittest` 继续清理和运行后续用例。
- 第一日独立回归覆盖四种基本结果、捕获违约、契约异常优先级、源码不可用、包装器、清理顺序、预期失败、意外成功和跳过。

## 第二天：生命周期、继承与元数据适配（已完成）

- 通过原生 `TestSuite.run()` 保留模块/类级 `setUp`、`tearDown`、`addModuleCleanup`、`addClassCleanup` 及其调用顺序；不在 runner 中另行实现夹具调度。
- 覆盖嵌套 `TestSuite`、类/模块夹具异常、失败的 teardown、清理继续执行、子测试事件与 `tests_run` 的区别，以及子测试失败后后续用例继续运行。
- 使用 `icontract.DBC` 验证继承前置条件按“或”组合、后置条件按“且”组合；覆盖绑定方法、嵌套调用、多个装饰器和原始违约消息。
- 新增马鑫蕊内部的 `ContractDetail` 与 `describe_contract_details()`，可读出函数名、函数参数名、条件类型/源码/参数名和装饰器位置。`describe_contracts()` 仍适配现有 `ContractInfo` 三字段接口，公共模型及 JSON 格式没有改变，刘思泽可在后续协商后选择接入扩展字段。
- `icontract` 抛出的 `ViolationError` 仅携带格式化消息，当前 runner 不会从消息猜测结构化参数；报告继续使用原文，其中包含的条件和实参值不会丢失。源码不可用时元数据降级为占位文本，运行时异常仍保留原始文本和 traceback。

## 执行原理与扩展点

`icontract.require` / `ensure` 装饰器负责运行前后检查；`engine.py` 隔离 icontract 元数据读取和异常分类。`ContractTestResult` 继承 `unittest.TestResult`，每个回调先调用父类，再写入公共 `TestRecord`。`run_suite()` 只调用标准 suite 并组装 `RunSummary`，因此预期失败、子测试和夹具仍遵循 `unittest` 语义。

扩展点是 `describe_contract_details()`（只读契约信息）、`classify_exception()`（异常状态适配）和 `_record_exception()`（runner 异常记录适配）。新增报告字段前应先与刘思泽确认公共模型和 JSON 协议；马鑫蕊的内部详情类型不会自动进入 JSON。条件源码只是展示信息，不代表实际判定结果；实际结果以装饰器抛出的异常为准。

CrossHair 属于可选工作。本仓库环境未安装 CrossHair 或 `icontract-hypothesis`，本次未增加依赖或 CLI 参数；`examples.math_ops.buggy_multiply_by_two` 可作为后续候选。若要接入命令行，由王毅达维护入口，避免马鑫蕊修改王毅达的文件。

## 验收命令

从仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_engine tests.test_runner -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py examples.math_ops_test --coverage-source examples
.\.venv\Scripts\python.exe main.py examples.demo_failures --coverage-source examples --json artifacts/b-day1-demo.json
```

正常示例退出码为 `0`；故意失败示例退出码为 `1`，结果包含一次断言失败、两次契约违约和一次普通异常。
