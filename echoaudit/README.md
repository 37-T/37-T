# EchoAudit · 知识库体检

**改了一条退款规则，哪些旧答案会出错？上周问得最多、手册却没有覆盖的又是什么？**

Paste real questions, spot FAQ gaps and replay them against a proposed update. Local Python, no dependencies or API key. Chinese and English examples included.

[缺口雷达](#缺口雷达) · [版本回放](#版本回放) · [命令行与工作流](#命令行与工作流) · [English](#quick-start)

![同一批问题对比两版答案](play.png)

## 60 秒运行

需要 Python 3.10 或更新版本。下载仓库 ZIP，完整解压后进入 `echoaudit`。Windows 双击 `start.cmd`，其他系统运行下方命令。

```sh
python server.py
```

打开 http://127.0.0.1:8846/ ，按 Ctrl+C 停止。端口占用可用 `python server.py --port 8877`。不需要数据库、账号或外部 API。无需向服务器上传文件。

1. 默认的电商售后样例中，展开「换货怎么改地址」，查看 5 次提问中的 4 种问法。
2. 切换「版本回放」，点「优先检查」。退款时限从 7 个工作日变成 3 个，电子发票条款被删掉了。
3. 在新版草稿末尾另起一行，粘贴 `R03 | 电子发票 开票 | 在订单详情中下载电子发票。`，再次回放。优先检查从 5 次降至 4 次。
4. 把右上角场景改为团队制度或 SaaS 产品，点击「载入示例」。所有示例均为虚构，数字按问题出现次数统计。

## 缺口雷达

![缺口按提问频次排序](gaps.png)

左边上框每行一个问题，可重复。下框每行一条 FAQ，用半角竖线分隔，编号须唯一。建议标题包含业务关键词和同义词，不要只写编号。支持粘贴或导入 UTF-8 纯文本。

```text
R01 | 退款 退钱 到账 | 审核通过后 7 个工作日内原路退回。
R02 | 退货 运费 | 质量问题由商家承担退回运费。
```

- **未命中**：没有共享检索词，确认业务规则后可直接补录到新版草稿。
- **依据偏弱**：问题中的有效检索词命中比例小于 40%，优先检查是否有额外条件。
- **多条竞争**：不同答案的得分很接近，先查看编号、原文和行号，再明确适用范围。
- **已匹配**：有领先候选。点击对应筛选查看证据。这里只测检索覆盖，不代表事实正确。

[独立使用 gaps.py](gaps.py) 时调用 `analyze(kb, questions)`。适用于售后、入职手册、产品支持、课程答疑。默认只读内存，不保存历史。

## 版本回放

[replay.py](replay.py) 让同一批问题分别检索新旧知识库，比较命中条目和答案文本。区分失去依据、答案变更、来源切换、新增覆盖、仍待确认和未变化。丢失命中，或答案变化涉及数字与部分限制词时，排到优先复核区。它不能判断哪版政策正确。

| 电商样例结果 | 提问次数 |
| --- | ---: |
| 旧答案发生变化 | 4 |
| 失去依据 | 1 |
| 新增覆盖 | 6 |
| 未变化 | 2 |
| 两版均需确认 | 2 |

导出报告为 Markdown。缺口报告包含待复核组，回放报告包含全部问法，与当前筛选无关。导出测试集会保存**原始文本**。请先自行去除敏感信息，勿把真实记录提交到 Git。

## 命令行与工作流

从回放页导出测试集后，后续可以只替换新版文本。下列命令需在本目录执行，路径按文件的实际保存位置填写。

```sh
python -X utf8 server.py --check sample.json
python -X utf8 server.py --check sample.json --candidate corrected.txt
python -m unittest -v
```

第一条故意演示拦截，退出码为 1。第二条用旧版作对照，退出码为 0。判定依据是旧版已命中问题的答案或来源是否改变。0 代表旧命中保持不变，1 代表有变动需审核，2 表示输入或调用出错。合法改动也需要复核，确认后手动更新基线。可将输出重定向到 JSON 文件。

本机 HTTP API 使用 JSON。以下示例启动服务器后可单独运行。

```python
import json
from urllib.request import Request, urlopen
from pathlib import Path
case = Path("sample.json").read_bytes()
for endpoint in ("gaps", "replay"):
    req = Request("http://127.0.0.1:8846/api/" + endpoint,
                  data=case, headers={"Content-Type": "application/json"})
    print(json.load(urlopen(req, timeout=10)))
```

| POST | 输入字符串字段 | 主要输出 |
| --- | --- | --- |
| /api/gaps | kb, questions | groups, covered, flagged |
| /api/replay | kb, next, questions | rows, stats, priority |
| /api/draft | question | checks，需启用可选模型 |

**n8n 示例**：将 [n8n-demo.json](n8n-demo.json) 导入与本工具运行在同一主机、同一网络环境的本地 n8n。手动执行后，样例应返回退款和发票两条待复核记录。使用前请检查节点内容。模板未在真实 n8n 环境中联调。容器及云端运行器不能直接访问本机回环地址。

**可选本地模型**：已有 Ollama 和支持 JSON 的本地模型时，将环境变量 `ECHO_MODEL` 设为已安装的模型名，重启本工具。点击「本地 AI 生成追问」仅发送当前问题至本机 11434 端口，尝试生成三个待确认问题。模型不会写入政策或更改检测结果。自动测试使用模拟响应。没有安装模型时所有核心检查均可用。

## 检索边界

中文按连续双字切分，英文按单词切分。用去重词项的 BM25 对标题排序。竞争阈值为首位得分的 86%。未覆盖问法按词项集合的 Jaccard 系数与组内首条比较，阈值为 0.35，采用贪心归组。长度、词序、近义词和录入顺序可能造成漏检或误判。适合小批量 FAQ 审核，不做语义蕴含判断，也不评估生成模型的答案准确率。

每个输入框最多 500 行，单行不超过 900 字，单次 API 请求最多 2 MB。仅允许本机访问。程序对部分手机号、邮箱和长数字作简单遮盖，长数字业务编号也可能误遮盖。浏览器输入、下载的测试集和外部工作流执行记录可能保留原文。仅使用已获授权、脱敏的数据。

## Quick start

Run `python server.py` in this folder. Choose the SaaS preset, click 载入示例, then select 版本回放. For an English-friendly automation interface, call the JSON endpoints above. Each FAQ line is `id | keywords | answer`. One question per line, repeats count. Run `python -X utf8 server.py --check sample.json` for a deliberately failing regression fixture. The UI is in Chinese. Feedback is welcome with synthetic examples and expected matches. Please keep customer data private.
