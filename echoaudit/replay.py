"""Compare evidence for a fixed traffic sample across two FAQ versions."""
import re
from collections import Counter
from retrieval import Index, questions

FLAGS = re.compile(r'\d+(?:\.\d+)?%?|工作日|自然日|小时|分钟|不得|不可|禁止|不再|免费|收费|仅限|必须|无需|允许|不能|不支持|不允许|\bnot\b|\bfree\b|\bmust\b', re.I)


def classify(a, b):
    old, new = a['source'], b['source']
    if old and not new:
        return 'lost'
    if new and not old:
        return 'gained'
    if not old:
        return 'unresolved'
    if old['answer'] != new['answer']:
        return 'changed'
    if old['id'] != new['id']:
        return 'rerouted'
    return 'stable'


def replay(kb, next_kb, query):
    old, new = Index(kb), Index(next_kb)
    if not old.size or not new.size:
        raise ValueError('回放需要新旧两个非空版本，防止误用空白输入')
    rows, stats = [], Counter()
    for q, count in Counter(questions(query)).most_common():
        a, b = old.find(q), new.find(q)
        label = classify(a, b)
        stats[label] += count
        def flags(hit):
            return FLAGS.findall((hit['source'] or {}).get('answer', ''))
        high = label == 'lost' or (label == 'changed' and flags(a) != flags(b))
        rows.append(dict(question=q, count=count, status=label, before=a['source'],
                         after=b['source'], old_state=a['status'], new_state=b['status'],
                         review=high))
    rows.sort(key=lambda x: (not x['review'], x['status'] == 'stable', -x['count']))
    return dict(total=sum(stats.values()), stats=dict(stats), rows=rows,
                priority=sum(r['count'] for r in rows if r['review']))
