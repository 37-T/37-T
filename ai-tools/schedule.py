"""Check a CSV export before scheduling live events."""
import csv
import io
from datetime import datetime


def audit(text):
    rows = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    if rows.fieldnames != ["id", "channel", "start", "end", "reward"]:
        raise ValueError("表头应为 id,channel,start,end,reward")
    issues, seen, slots = [], set(), {}
    count = 0
    for row in rows:
        count += 1
        line = rows.line_num
        if count > 500:
            raise ValueError("每批最多 500 条")
        if None in row or not all(v and v.strip() for v in row.values()):
            issues.append(f"第 {line} 行列数错误或字段为空")
            continue
        key, channel, start, end, reward = (v.strip() for v in row.values())
        if key in seen:
            issues.append(f"第 {line} 行 ID 重复 ({key})")
        seen.add(key)
        if not positive_integer(reward):
            issues.append(f"第 {line} 行奖励必须为正整数")
        try:
            a, b = (datetime.strptime(t, "%Y-%m-%d %H:%M") for t in (start, end))
        except ValueError:
            issues.append(f"第 {line} 行日期无效")
            continue
        if a >= b:
            issues.append(f"第 {line} 行开始时间须早于结束时间")
            continue
        prior = slots.setdefault(channel, [])
        clashes = [str(n) for x, y, n in prior if x < b and a < y]
        if clashes:
            issues.append(f"第 {line} 行与第 {','.join(clashes)} 行同渠道时间冲突")
        prior.append((a, b, line))
    if not count:
        raise ValueError("至少需要一行配置")
    return {"活动数": count, "检查通过": not issues, "问题": issues}


def positive_integer(value):
    return value.isascii() and value.isdigit() and bool(value.strip("0"))
