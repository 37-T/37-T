# Python 业务工具台

三个可独立导入的 Python 模块，共用一个本地网页和 JSON API。面向客服、用户反馈和运营排期，示例均为虚构。使用 Codex 辅助开发。

## 本地运行

下载仓库 ZIP 并解压，进入 ai-tools 目录。使用 Python 3.10 或以上版本，无第三方依赖。Windows 可双击 start.cmd，或执行下面的命令。

```sh
python -m unittest -v
python app.py
```

打开 http://127.0.0.1:8765/ ，按 Ctrl+C 关闭。仅供本机演示，没有鉴权、持久化或生产部署配置。

## 三分钟演示

1. 知识库问答。输入「退款还没到账」，核对 PAY-01 原文。改问「开发票」会提示转人工。修改 faq.py 的 DOCS 后重启即可添加条目。检索按中文连续双字重合数排序，最高分为零或并列时拒答。单个词匹配也可能误判，不能直接用于自动回复。
2. 反馈分流。运行默认数据，五条反馈合并为四组。查看闪退计数和登录后扣款的双标签。规则只合并大小写、标点与空格归一化后相同的文本。未知反馈保留待复核。可修改 feedback.py 的 ROUTES。
3. 排期校验。运行示例，定位第 3 行的奖励和冲突问题。把 11:00 改成 12:00，奖励改成 1，再次运行。区间左闭右开，相邻不冲突。表头固定为 id,channel,start,end,reward，时间为同一时区，奖励为正整数。逐对比较，最坏 O(n²)，每批限制 500 条。

## 可选大模型

默认只返回本地原文。需要生成草稿时，启动前在当前终端环境设置 LLM_KEY、LLM_MODEL，可用 LLM_URL 指向可信的 OpenAI 兼容 Chat Completions 完整地址。默认地址为 https://api.openai.com/v1/chat/completions 。密钥只放在本地环境变量，勿写入源码。启用后匹配的问题和资料将发给服务商，可能产生费用。生成内容须人工复核，超时或解析失败时回退原文。单元测试使用模拟响应，无需外部服务。

## 接口

三个接口均用 POST 和 application/json，输入为字符串字段 text，请求体最多 64 KiB。成功返回 JSON，输入错误返回 400，路径错误返回 404，过大返回 413，媒体类型错误返回 415。

| 路径 | text | 返回 |
| --- | --- | --- |
| /api/faq | 1 至 500 字问题 | 模式、命中来源与原文，或转人工提示 |
| /api/feedback | 每行一条反馈 | 有效条数、合并数与工单列表 |
| /api/schedule | 带表头的 CSV | 活动数、通过状态、按行列出的问题 |

```python
import json
from urllib.request import Request, urlopen

req = Request("http://127.0.0.1:8765/api/faq",
              data=json.dumps({"text": "怎么退货"}).encode(),
              headers={"Content-Type": "application/json"})
print(json.load(urlopen(req)))
```
