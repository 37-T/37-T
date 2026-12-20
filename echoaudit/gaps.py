"""Rank missing, weak and competing FAQ matches by observed question volume."""
from collections import Counter
from retrieval import Index, questions, tokens


def analyze(kb, query):
    index = Index(kb)
    counts = Counter(questions(query))
    clusters, covered = [], []
    for q, count in counts.most_common():
        res = index.find(q)
        row = dict(question=q, count=count, **res)
        if res['source']:
            covered.append(row)
            continue
        ts = tokens(q)
        cluster = None
        for c in clusters:
            ref = c['_terms']
            if c['status'] == res['status'] and ts and len(ts & ref)/len(ts | ref) >= 0.35:
                cluster = c
                break
        if cluster is None:
            cluster = dict(question=q, count=0, status=res['status'], examples=[],
                           candidates=res['candidates'], _terms=ts)
            clusters.append(cluster)
        cluster['examples'].append(dict(question=q, count=count))
        cluster['count'] += count
    for c in clusters:
        del c['_terms']
    clusters.sort(key=lambda c: -c['count'])
    return dict(total=sum(counts.values()), flagged=sum(c['count'] for c in clusters),
                groups=clusters, covered=covered)
