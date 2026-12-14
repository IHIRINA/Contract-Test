# Contract-Test：契约感知的 Python 测试框架

根据 [项目概述.md](项目概述.md) 创建的初步工程，适合四人课程项目。当前提供可运行的核心流程，后续各成员可在模块接口确定的基础上并行完善。

技术栈：Python 3.10+、`unittest`、`icontract`、`coverage`。已在 Python 3.10.22 / 3.11.5 / 3.12.16 / 3.13.18 上跑通回归测试，依赖为 `icontract` 2.7.3 + `coverage` 7.16–7.18；环境准备（含 conda 与离线安装兜底）见 [docs/环境搭建.md](docs/环境搭建.md)。

## 先看这三份文档

- [架构设计](docs/架构设计.md)：目录、模块依赖、接口、数据流与实现边界。
- [四人分工](docs/四人分工.md)：文件归属、每周任务、验收标准和协作规则。
- [环境搭建](docs/环境搭建.md)：conda / venv 两条路、Windows 上的坑与验收命令。

## 快速运行（Windows PowerShell）

在项目根目录执行；直接调用虚拟环境解释器，无需修改 PowerShell 执行策略。

若本机使用 conda（推荐，详见 [环境搭建](docs/环境搭建.md)），不需要 venv：

```powershell
conda create -n contract-test -c conda-forge python=3.12 icontract coverage -y
conda activate contract-test
python main.py examples.math_ops_test --coverage-source examples
```

以下为 venv 方式：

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

不打 PyPI 也能验证发行包：`python -m pip wheel . -w dist --no-build-isolation --no-deps` 生成 wheel，装进干净环境后 `contract-test 模块名` 即可运行（会自动把当前目录加入导入路径）。详见 [环境搭建](docs/环境搭建.md) 第 8 节。

命令接收**可导入的模块名**，例如 `examples.math_ops_test`，暂不接收 `.py` 文件路径或文件夹。请从仓库根目录运行示例。

## 命令行参数

| 参数 | 作用 |
| --- | --- |
| `module` | 测试模块的点分导入路径 |
| `--coverage-source PACKAGE_OR_PATH` | 指定被测源码，可重复传入；不指定时以当前工作目录为源并给出警告 |
| `--include-framework` | 把 `contract_test` 自身计入覆盖率；默认排除，直接以 `contract_test` 为 source 时自动启用 |
| `--no-coverage` | 关闭覆盖率收集（同时忽略 `--coverage-source`、`--html-dir`、`--include-framework`） |
| `--output-dir PATH` | 覆盖率数据目录，默认 `artifacts/`；不存在时自动创建 |
| `--html-dir DIR` | 额外输出 HTML 覆盖率报告到 DIR |
| `--json PATH` | 保存结构化测试报告；父目录不存在时自动创建 |
| `--verbose` | 额外显示完整异常堆栈 |

退出码：`0` 为测试通过（允许跳过和预期失败），`1` 为测试失败，`2` 为参数、模块加载或文件读写错误。报告写不出去（例如 `--json` 指向一个已存在的目录）时返回 `2`，即使测试本身已经失败——`2` 优先于 `1`，表示这一轮没有完整交付。未预料的框架内部异常保留堆栈，便于排查。

## 初版已经具备

- 动态导入模块，按类名、方法名排序发现本模块定义的 `TestCase`；继承的 `test_*` 方法也会执行。
- 通过 `icontract` 装饰器执行前置、后置条件；提供 `describe_contracts()` 用于查看契约元数据。
- 分别记录测试通过、断言失败、契约违约、普通异常、跳过及预期失败等结果。
- 保留契约异常原文中的条件、参数值和源码位置；可输出 JSON 与完整堆栈。
- 在导入目标模块前启动覆盖率，测试结束后停止并输出行覆盖率；可选用 `--html-dir` 生成 HTML 报告（本轮结束即落盘，失败运行同样出报告）。
- 覆盖率默认排除框架自身、`tests/` 与 `main.py`；需要自测框架时用 `--include-framework`。
- 提供通过与失败两套示例（含嵌套契约、类方法、边界输入），以及框架回归测试（`tests/` 下五个文件，共 47 个用例）。

## 小组接下来完善

- 将契约报告提取为结构化字段：函数、条件、参数、前置/后置类型。初版统一标记 `contract_violation`，原文中保留具体条件，不猜测类型。
- 丰富继承、多重契约、类方法、装饰器叠加等边界测试。
- 改进控制台展示：结果分类更醒目、契约详情分层（HTML 覆盖率报告已由 D 完成）。
- 制作 `demo.ipynb`、运行截图及课程报告。
- 核心功能稳定后，再评估 `crosshair-tool`；当前未引入该依赖。

概述中的“每条测试覆盖率 +12%”仅是展示设想，初版提供整轮测试的行覆盖率，没有实现单条测试增量统计。契约的运行时检查不等于自动生成测试数据。
