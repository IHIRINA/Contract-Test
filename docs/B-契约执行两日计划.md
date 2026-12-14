# B：契约执行核心，两日交付

## 第一天：基础行为与独立回归

负责文件：`contract_test/engine.py`、`contract_test/contract_runner.py`、`tests/test_engine.py`、`tests/test_runner.py`。

- 分类顺序为 `ViolationError` → `AssertionError` → 其他异常。自定义契约异常仍按实际 Python 类型分类，不从消息文本推测违约。
- 验证 `require` 失败时不执行函数体与后置条件，`ensure` 失败时函数体只执行一次。框架不为补充错误详情重新调用函数或条件。
- 契约元数据读取沿 `__wrapped__` 查找，兼容未复制 `__dict__` 的透明装饰器；同一契约对象去重，保留前置条件组内部和后置条件的原有顺序。无源码时返回 `<source unavailable>`，循环包装链抛出明确的 `ValueError`。
- runner 的异常记录统一进入 `_record_exception()`，原始消息和 traceback 完整保留，后续结构化适配可集中接入。
- 独立回归覆盖四类基础结果、预期捕获违约、失败后继续执行、`setUp` / `tearDown` / `addCleanup`、清理逆序、预期失败、意外成功和跳过。

契约实际由 `icontract` 装饰器执行，runner 仅接收 `unittest.TestResult` 回调。所有回调先调用父类，以保留标准成功判定、预期失败与清理语义。`describe_contracts()` 仅用于展示，不执行谓词；前置条件分组只为展示而展开，不改变继承时的契约执行规则。

公共 `ContractInfo`、`TestRecord`、状态值及 JSON 字段保持当前协议，便于 A、C、D 继续集成。源码文本用于说明；参数值等诊断以原始异常消息为准。

## 第二天：复杂生命周期与契约详情

1. 补齐类级和模块级夹具、失败子测试、跳过子测试、嵌套 suite 的独立回归，验证事件数与 `tests_run` 的区别。
2. 验证继承契约、绑定方法、嵌套调用、多重装饰器等边界。
3. 与 C 确定函数名、条件、参数、契约类型等可选字段；仅在可靠识别时填充，保留原文作为兜底，不依据错误字符串猜测。
4. 完成技术说明和最终集成验证。CrossHair 为可选研究，不阻塞必选功能。

## 第一天验收命令

在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_engine tests.test_runner -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py examples.math_ops_test --coverage-source examples
.\.venv\Scripts\python.exe main.py examples.demo_failures --coverage-source examples --json artifacts/b-day1-demo.json
```

前两条应全部通过，正常示例退出码为 `0`；故意失败示例退出码为 `1`，包含一次断言失败、两次契约违约和一次普通异常。
