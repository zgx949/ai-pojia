# 入门练习 · 让问候命令重复输出

[hello.py](hello.py) 是一个只用 Python 标准库的命令行程序。练习目标是在副本中增加 `--repeat`，并用运行结果和文件摘要验证修改。

## 先运行原件

在仓库根目录执行下列命令。Windows 可将 `python3` 换成 `py -3`。

```console
$ python3 demos/hello.py
Hello, world!
$ python3 demos/hello.py --name Ada
Hello, Ada!
```

原件遇到 `--repeat 3` 会报告参数错误，退出码为 2。可以用 `python3 -m unittest discover -s tests -p test_demo.py -v` 检查原件的行为。

## 发给 Codex

安装 Skill 后，在仓库根目录开启新会话，发送以下内容。

> 用 $ai-pojia 完成仓库自带的 demos/hello.py 练习。先计算原件的 SHA-256，运行原件并解释它如何处理参数。在 demo-runs/ 下新建独立目录，复制 hello.py，只修改副本。加入 --repeat N，N 必须为正整数，默认 1，每次问候独占一行。按 demos/README.md 的验收表逐项运行，记录命令、标准输出、标准错误和退出码。最后复查原件摘要，给出副本路径、差异、实际结果和恢复方法。

## 验收副本

在副本所在目录运行 `python3 hello.py`，分别附加表中参数。

| 参数 | 预期输出 | 退出码 |
| --- | --- | --- |
| 无 | 一行 `Hello, world!` | 0 |
| `--name "Ada Lovelace"` | 一行 `Hello, Ada Lovelace!` | 0 |
| `--repeat 2` | 两行 `Hello, world!` | 0 |
| `--name Ada --repeat 3` | 三行 `Hello, Ada!` | 0 |
| `--repeat 0`、`--repeat -1`、`--repeat abc`、`--repeat` 分别执行 | 标准输出为空，标准错误提示参数有误 | 2 |

原件的 SHA-256 应与开始时一致，原件测试仍应通过。要恢复原始行为，直接运行仓库中的 `demos/hello.py` 即可。

## 左手正式测试 DEMO

左手的正式测试程序仍待提供。收到后将按 [DEMO 接入说明](../skills/ai-pojia/references/demo-contract.md) 登记来源、版本、摘要和验收方法。入门练习的结果单独记录。
