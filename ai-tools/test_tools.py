import io
import json
import os
import threading
import unittest
from unittest.mock import patch
from http.client import HTTPConnection

import app
import faq
from feedback import analyze
from schedule import audit

HEADER = "id,channel,start,end,reward\n"
ROW = "a,web,2026-01-01 09:00,2026-01-01 10:00,5\n"


@patch.dict(os.environ, {"LLM_KEY": "", "LLM_MODEL": ""})
class Cases(unittest.TestCase):
    def test_source(self):
        self.assertEqual(faq.answer("退款不到账")["来源"], "PAY-01")

    def test_unknown(self):
        self.assertEqual(faq.answer("发票")["模式"], "转人工")

    def test_tie(self):
        self.assertEqual(faq.answer("闪退和退款")["模式"], "转人工")

    def test_generation(self):
        os.environ.update(LLM_KEY="mock", LLM_MODEL="mock")
        body = {"choices": [{"message": {"content": "草稿"}}]}
        with patch("faq.urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as api:
            self.assertEqual(faq.answer("退款")["生成草稿"], "草稿")
            self.assertIn("订单详情", json.loads(api.call_args.args[0].data)["messages"][1]["content"])

    def test_timeout(self):
        os.environ.update(LLM_KEY="mock", LLM_MODEL="mock")
        with patch("faq.urlopen", side_effect=TimeoutError):
            self.assertIn("原文", faq.answer("验证码"))

    def test_merge(self):
        self.assertEqual(analyze("闪退！\n闪退")["工单"][0]["次数"], 2)

    def test_tags(self):
        self.assertEqual(set(analyze("登录后闪退")["工单"][0]["分类"]), {"登录", "稳定性"})

    def test_blank(self):
        with self.assertRaises(ValueError):
            analyze(" ！")

    def test_overlap(self):
        self.assertEqual(len(audit(HEADER + ROW * 2)["问题"]), 2)

    def test_adjacent(self):
        self.assertTrue(audit(HEADER + ROW + "b,web,2026-01-01 10:00,2026-01-01 11:00,1")["检查通过"])

    def test_bad_date_and_amount(self):
        self.assertEqual(len(audit(HEADER + ROW.replace("-01-", "-13-").replace(",5", ",0"))["问题"]), 2)

    def test_http(self):
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                for path, value, status in [("feedback", "闪退", 200), ("faq", "退货", 200),
                                            ("schedule", HEADER + ROW, 200), ("faq", 42, 400),
                                            ("other", "", 404)]:
                    with self.subTest(path=path, status=status):
                        client = HTTPConnection(*server.server_address, timeout=3)
                        client.request("POST", "/api/" + path, json.dumps({"text": value}),
                                       {"Content-Type": "application/json"})
                        response = client.getresponse()
                        self.assertEqual(response.status, status)
                        self.assertTrue(json.load(response))
                        client.close()
            finally:
                server.shutdown()
