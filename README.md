# Contract-Test：契约感知的 Python 测试框架

根据 [项目概述.md](项目概述.md) 创建的初步工程，适合四人课程项目。当前提供可运行的核心流程，后续各成员可在模块接口确定的基础上并行完善。

技术栈：Python 3.10+、`unittest`、`icontract`、`coverage`。建议小组统一使用 Python 3.12 或 3.13，以减少可选依赖的兼容问题。

## 先看这两份文档

- [架构设计](docs/架构设计.md)：目录、模块依赖、接口、数据流与实现边界。
- [四人分工](docs/四人分工.md)：文件归属、每周任务、验收标准和协作规则。

## 快速运行（Windows PowerShell）

在项目根目录执行；直接调用虚拟环境解释器，无需修改 PowerShell 执行策略。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 正常示例：两个测试通过；输出被测 examples 包的行覆盖率
.\.venv\Scripts\python.exe main.py examples.math_ops_test --coverage-source examples

# 失败演示：断言失败、前置条件违约、后置条件违约、普通异常
# 此命令预期返回退出码 1，表示检测出了故意设置的问题
.\.venv\Scripts\python.exe main.py examples.demo_failures --coverage-source examples --json artifacts/demo.json

# 框架本身的回归测试（应通过）
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

也可以使用 `python -m contract_test ...`；执行 `python -m pip install -e .` 后，可以使用 `contract-test ...`。安装的包只包含框架，`examples/` 是仓库内的演示代码。

命令接收**可导入的模块名**，例如 `examples.math_ops_test`，暂不接收 `.py` 文件路径或文件夹。请从仓库根目录运行示例。

## 命令行参数

| 参数 | 作用 |
| --- | --- |
| `module` | 测试模块的点分导入路径 |
| `--coverage-source PACKAGE_OR_PATH` | 指定被测源码，可重复传入；建议显式指定 |
| `--no-coverage` | 关闭覆盖率收集 |
| `--output-dir PATH` | 覆盖率数据目录，默认 `artifacts/` |
| `--json PATH` | 保存结构化测试报告 |
| `--verbose` | 额外显示完整异常堆栈 |

退出码：`0` 为测试通过（允许跳过和预期失败），`1` 为测试失败，`2` 为参数、模块加载或文件读写错误。未预料的框架内部异常保留堆栈，便于排查。

## 初版已经具备

- 动态导入模块，按类名、方法名排序发现本模块定义的 `TestCase`；继承的 `test_*` 方法也会执行。
- 通过 `icontract` 装饰器执行前置、后置条件；提供 `describe_contracts()` 用于查看契约元数据。
- 分别记录测试通过、断言失败、契约违约、普通异常、跳过及预期失败等结果。
- 保留契约异常原文中的条件、参数值和源码位置；可输出 JSON 与完整堆栈。
- 在导入目标模块前启动覆盖率，测试结束后停止并输出行覆盖率。
- 提供通过与失败两套示例，以及框架回归测试。

## 小组接下来完善

- 将契约报告提取为结构化字段：函数、条件、参数、前置/后置类型。初版统一标记 `contract_violation`，原文中保留具体条件，不猜测类型。
- 丰富继承、多重契约、类方法、装饰器叠加等边界测试。
- 增加覆盖率 HTML 报告与更易读的控制台展示。
- 制作 `demo.ipynb`、运行截图及课程报告。
- 核心功能稳定后，再评估 `crosshair-tool`；当前未引入该依赖。

概述中的“每条测试覆盖率 +12%”仅是展示设想，初版提供整轮测试的行覆盖率，没有实现单条测试增量统计。契约的运行时检查不等于自动生成测试数据。
