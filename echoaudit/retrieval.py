"""Small, deterministic BM25 index for Chinese/English FAQ titles."""
import math
import re
import unicodedata
from collections import Counter, defaultdict

MAX_LINES = 500
PII = re.compile(r'[\w.+-]+@[\w.-]+\.\w+|(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)|(?<!\d)\d{8,}[Xx]?')
NOISE = re.compile(r'请问|怎么办|可不可以|能不能|怎么|如何|是否|可以|为什么|什么时候|什么|多久|几天|多少|哪里|在哪|能否|我想|[的吗呀呢啊了]')


def clean(s):
    return PII.sub('[已隐藏]', unicodedata.normalize('NFKC', s)).strip()


def lines(text):
    if not isinstance(text, str):
        raise ValueError('请输入纯文本')
    pairs = [(n, clean(s)) for n, s in enumerate(text.lstrip('\ufeff').splitlines(), 1) if s.strip()]
    if len(pairs) > MAX_LINES or any(len(s) > 900 for _, s in pairs):
        raise ValueError('每个输入框最多 500 行，每行最多 900 字')
    return pairs


def tokens(text):
    text = NOISE.sub(' ', text.lower().replace('[已隐藏]', ' '))
    words = re.findall(r'[\u3400-\u9fff]+|[a-z0-9]+', text)
    out = []
    for w in words:
        if w.isascii():
            if w not in {'a','the','can','how','i','is','do','to','my','what','for'}:
                out.append(w)
        else:
            out.extend(w[i:i+2] for i in range(len(w)-1))
    return set(out)


def questions(text):
    q = [s for _, s in lines(text)]
    if not q:
        raise ValueError('请至少提供一条问题')
    return q


class Index:
    def __init__(self, text):
        self.docs = {}
        self.postings = defaultdict(list)
        for n, line in lines(text):
            parts = [s.strip() for s in line.split('|', 2)]
            if len(parts) != 3 or not all(parts):
                raise ValueError(f'第 {n} 行应为 编号 | 问法或关键词 | 答案')
            key, title, answer = parts
            if key in self.docs:
                raise ValueError(f'第 {n} 行编号 {key} 重复')
            ts = tokens(title)
            if not ts:
                raise ValueError(f'第 {n} 行缺少可检索的关键词')
            self.docs[key] = dict(id=key, title=title, answer=answer, line=n)
            for t in ts:
                self.postings[t].append((key, len(ts)))
        self.size = len(self.docs)
        self.avg = sum(map(len, self.postings.values())) / (self.size or 1)

    def find(self, question):
        ts = tokens(question)
        rank, matches = Counter(), Counter()
        for t in sorted(ts):
            hits = self.postings.get(t, ())
            idf = math.log(1 + (self.size-len(hits)+0.5)/(len(hits)+0.5))
            for key, length in hits:
                rank[key] += idf * 2.2 / (1+1.2*(0.25+0.75*length/self.avg))
                matches[key] += 1
        order = sorted(rank, key=lambda k: (-rank[k], k))
        candidates = [dict(self.docs[k], coverage=round(matches[k]/len(ts), 3)) for k in order[:3]]
        if not order:
            status = 'missing'
        elif matches[order[0]]/len(ts) < 0.40:
            status = 'weak'
        elif len(order)>1 and rank[order[1]] >= rank[order[0]]*0.86 and any(
                rank[x] >= rank[order[0]]*0.86 and self.docs[x]['answer'] != self.docs[order[0]]['answer']
                for x in order[1:]):
            status = 'ambiguous'
        else:
            status = 'hit'
        return dict(status=status, candidates=candidates,
                    source=candidates[0] if status == 'hit' else None)
