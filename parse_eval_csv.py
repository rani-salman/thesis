import csv
from collections import defaultdict
from pathlib import Path

path = Path('Agentic LLM Negotiation bot evaluation (Responses).csv')
with path.open(encoding='utf-8', newline='') as f:
    reader = csv.DictReader(f)
    rows = list(reader)

criteria = ['Relevance', 'Fluency', 'Persuasiveness', 'Specificity', 'Engagement']
columns_by_crit = defaultdict(list)
for h in reader.fieldnames:
    for c in criteria:
        if h.startswith(c):
            columns_by_crit[c].append(h)

agg = defaultdict(list)
for r in rows:
    for c, cols in columns_by_crit.items():
        for h in cols:
            v = r.get(h, '').strip()
            if v:
                try:
                    agg[c].append(float(v))
                except ValueError:
                    pass

print('num_rows', len(rows))
print({c: len(columns_by_crit[c]) for c in criteria})
for c in criteria:
    vals = agg[c]
    if vals:
        print(c, len(vals), sum(vals) / len(vals))
    else:
        print(c, 'no data')
print('total_ratings', sum(len(v) for v in agg.values()))
