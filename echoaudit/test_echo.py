import io
import json
import subprocess
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import server
from retrieval import Index, clean
from gaps import analyze
from replay import replay

DEMO = json.loads((Path(__file__).parent/'examples.json').read_text(encoding='utf-8'))
BASE = 'A|退款|7 个工作日'


class SearchTests(unittest.TestCase):
    def test_bilingual(self):
        self.assertEqual(Index('a|API limit|30').find('API LIMIT')['source']['id'], 'a')
        self.assertEqual(Index('b|功能设置|打开').find('功能')['status'], 'hit')

    def test_invalid(self):
        for invalid in ['no pipes','a|t|','a||test', BASE+'\n'+BASE, 8, 'a'*901, 'b\n'*501]:
            with self.subTest(invalid=str(invalid)[:12]), self.assertRaises(ValueError):
                Index(invalid)

    def test_low_overlap(self):
        self.assertEqual(Index(BASE).find('退款代金券到期能否延长')['status'], 'weak')

    def test_conflict(self):
        hit = Index(BASE+'\nB|退款|3天').find('退款')
        self.assertIsNone(hit['source'])
        self.assertEqual(hit['status'], 'ambiguous')

    def test_same_answer(self):
        self.assertEqual(Index(BASE+'\nB|退款|7 个工作日').find('退款')['status'], 'hit')

    def test_mask(self):
        self.assertEqual(clean('13800000000 a@example.org'), '[已隐藏] [已隐藏]')

    def test_empty_knowledge(self):
        self.assertEqual(analyze('', '未签收\n未签收')['flagged'], 2)

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            analyze(BASE,'  ')

    def test_cluster(self):
        result = server.dispatch('/api/gaps', DEMO[0])
        self.assertEqual((result['total'],result['flagged'],len(result['groups'])),(15,8,4))
        self.assertEqual(result['groups'][0]['count'], 5)

    def test_limit(self):
        self.assertEqual(analyze(BASE, '退款\n'*500)['total'], 500)
        with self.assertRaises(ValueError):
            analyze(BASE, '退款\n'*501)


class ReplayTests(unittest.TestCase):
    def test_examples(self):
        for sample in DEMO:
            audit = server.dispatch('/api/replay',sample)
            self.assertEqual(sum(audit['stats'].values()), audit['total'])
            self.assertGreater(audit['priority'],0)

    def test_metrics(self):
        result = server.dispatch('/api/replay', DEMO[0])
        self.assertEqual(result['stats'],dict(changed=4,gained=6,stable=2,lost=1,unresolved=2))
        self.assertEqual(result['priority'], 5)

    def test_same_amount_new_unit(self):
        self.assertEqual(replay(BASE, BASE.replace('工作日','小时'),'退款')['priority'],1)

    def test_reroute(self):
        self.assertEqual(replay(BASE, BASE.replace('A','B'),'退款')['stats'], {'rerouted':1})

    def test_no_change(self):
        self.assertEqual(replay(BASE,BASE,'退款')['stats'], {'stable':1})

    def test_empty_candidate(self):
        with self.assertRaises(ValueError):
            replay(BASE,'','退款')

    def test_cli(self):
        with TemporaryDirectory() as temp:
            fixture = Path(temp)/'case.json'
            fixture.write_text(json.dumps(DEMO[0]),encoding='utf-8')
            candidate = Path(temp)/'candidate.txt'
            candidate.write_text(DEMO[0]['kb'],encoding='utf-8')
            command = [sys.executable,'-X','utf8',server.__file__,'--check',str(fixture)]
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(command+['--candidate',str(candidate)],capture_output=True).returncode,0)
            fixture.write_text('[]',encoding='utf-8')
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,2)


class ModelTests(unittest.TestCase):
    @patch.object(server,'MODEL','')
    def test_opt_in(self):
        with self.assertRaises(ValueError):
            server.draft('退款')

    @patch.object(server,'MODEL','mock')
    def test_draft(self):
        obj = dict(message=dict(content=json.dumps({'checks':['时间？','费用？','例外？']})))
        with patch('server.urlopen',return_value=io.BytesIO(json.dumps(obj).encode())) as api:
            self.assertEqual(len(server.draft('退款 13800000000')['checks']),3)
            self.assertNotIn('13800000000',json.loads(api.call_args.args[0].data)['messages'][1]['content'])

    @patch.object(server,'MODEL','mock')
    def test_malformed(self):
        with patch('server.urlopen',return_value=io.BytesIO(b'{}')), self.assertRaises(ValueError):
            server.draft('退款')

    @patch.object(server,'MODEL','mock')
    def test_timeout(self):
        with patch('server.urlopen',side_effect=TimeoutError), self.assertRaises(ValueError):
            server.draft('退款')


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def post(self,path,body,**headers):
        conn = HTTPConnection(*self.http.server_address,timeout=5)
        response_headers = {'Content-Type':'application/json',**headers}
        conn.request('POST','/api/'+path,json.dumps(body),response_headers)
        reply = conn.getresponse()
        result = reply.status,json.load(reply)
        conn.close()
        return result

    def test_success(self):
        for path in ['gaps','replay']:
            status, data = self.post(path,DEMO[0])
            self.assertEqual((status,data['total']),(200,15))

    def test_errors(self):
        self.assertEqual(self.post('gaps',{})[0],400)
        self.assertEqual(self.post('unknown',{})[0],404)
        self.assertEqual(self.post('gaps',{},**{'Content-Type':'text/plain'})[0],415)

    def test_origin(self):
        self.assertEqual(self.post('gaps',DEMO[0],Origin='https://example.org')[0],403)
        self.assertEqual(self.post('gaps',DEMO[0],Host='example.org')[0],403)


if __name__ == '__main__':
    unittest.main()
