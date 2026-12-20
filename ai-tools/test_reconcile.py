import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from reconcile import ORDERS, PAYMENTS, reconcile, report


class ReconcileTests(unittest.TestCase):
    def test_sample(self):
        self.assertEqual([r[3] for r in reconcile(ORDERS, PAYMENTS)],
                         ["一致", "金额不符", "无收款记录", "重复编号待核实", "无对应订单"])

    def test_exact_difference(self):
        self.assertEqual(reconcile("id,amount\nA,0.30", "id,amount\nA,0.29")[0][-1], "-0.01")

    def test_duplicate_no_gap(self):
        self.assertEqual(reconcile(ORDERS, PAYMENTS)[3][-1], "")

    def test_invalid(self):
        for bad in ["=1,12", "A,1.123", "B,-9", "C,NaN", "D,1,2"]:
            with self.assertRaises(ValueError):
                reconcile("id,amount\n" + bad, PAYMENTS)

    def test_export(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.csv"
            self.assertEqual(sum(report(ORDERS, PAYMENTS, output).values()), 5)
            self.assertIn("A02,1,1,金额不符,-2.00", output.read_text(encoding="utf-8-sig"))
            with self.assertRaises(FileExistsError):
                report(ORDERS, PAYMENTS, output)
