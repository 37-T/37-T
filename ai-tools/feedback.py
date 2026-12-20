"""Group repeated customer feedback and route each group to an owner."""
import re
from collections import Counter

ROUTES = {
    "支付": ("退款", "扣款", "到账", "支付"),
    "稳定性": ("闪退", "崩溃", "黑屏", "卡死"),
    "登录": ("登录", "验证码", "登陆"),
    "售后": ("退货", "换货", "物流"),
}


def analyze(text):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    groups = Counter(re.sub(r"[，。！？!?\s]+", "", s).lower() for s in lines)
    tickets = []
    for msg, count in groups.most_common():
        if not msg:
            continue
        tags = [tag for tag, keys in ROUTES.items() if any(k in msg for k in keys)]
        urgent = bool({"支付", "稳定性"} & set(tags))
        tickets.append({"反馈": msg, "次数": count, "分类": tags or ["待复核"],
                        "优先级": "高" if urgent or count >= 3 else "普通"})
    if not tickets:
        raise ValueError("请填写有效反馈，每行一条")
    return {"有效反馈": sum(t["次数"] for t in tickets), "合并后": len(tickets),
            "工单": sorted(tickets, key=lambda t: t["优先级"] != "高")}

