"""Reconcile two CSV snapshots in SQLite. No customer data is persisted."""
import csv
import io
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path

ORDERS = "id,amount\nA01,19.90\nA02,100\nA03,57\nA04,35\n"
PAYMENTS = "id,amount\nA01,19.9\nA02,98\nA04,35\nA04,35\nA05,29\n"


def parse(text, source):
    rows = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    if next(rows, None) != ["id", "amount"]:
        raise ValueError(f"{source} 表头应为 id,amount")
    for row in rows:
        if (len(row) != 2 or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", row[0])
                or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", row[1])):
            raise ValueError(f"{source} 第 {rows.line_num} 行编号或金额无效")
        yield source, row[0], int(Decimal(row[1]) * 100)


def reconcile(orders, payments):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE snapshot(src TEXT, id TEXT, cents INTEGER)")
        with db:
            for label, data in [("订单", orders), ("收款", payments)]:
                db.executemany("INSERT INTO snapshot VALUES(?,?,?)", parse(data, label))
        sql = """
        SELECT id, COUNT(CASE WHEN src='订单' THEN 1 END),
                   COUNT(CASE WHEN src='收款' THEN 1 END),
                   MAX(CASE WHEN src='订单' THEN cents END),
                   MAX(CASE WHEN src='收款' THEN cents END)
        FROM snapshot GROUP BY id ORDER BY id"""
        results = []
        for key, n, m, expected, paid in db.execute(sql):
            gap = None
            if max(n, m) > 1:
                status = "重复编号待核实"
            elif not n:
                status = "无对应订单"
            elif not m:
                status = "无收款记录"
            else:
                gap = paid - expected
                status = "金额不符" if gap else "一致"
            results.append([key, n, m, status, "" if gap is None else f"{Decimal(gap)/100:.2f}"])
        return results


def report(orders, payments, destination):
    rows = reconcile(orders, payments)
    with destination.open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["编号", "订单行数", "收款行数", "核对结果", "实收减应收（元）"])
        writer.writerows(rows)
    return dict(Counter(row[3] for row in rows))


if __name__ == "__main__":
    from datetime import datetime
    try:
        if len(sys.argv) == 1:
            a, b = ORDERS, PAYMENTS
        elif len(sys.argv) == 3:
            a, b = [Path(p).read_text(encoding="utf-8-sig") for p in sys.argv[1:]]
        else:
            raise ValueError("python reconcile.py [orders.csv payments.csv]")
        target = Path(datetime.now().strftime("report-%Y%m%d-%H%M%S-%f.csv"))
        print(report(a, b, target))
        print(target.resolve())
    except (ValueError, OSError, csv.Error) as error:
        sys.exit(str(error))
