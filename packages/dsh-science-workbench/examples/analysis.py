"""Constructed demonstration data; no empirical biological conclusion."""
import csv
import json
import statistics

with open('data.csv', newline='') as source:
    rows = list(csv.DictReader(source))
groups = {}
for row in rows:
    groups.setdefault(row['group'], []).append(float(row['value']))
summary = {
    name: {'n': len(values), 'mean': statistics.mean(values), 'sd': statistics.stdev(values)}
    for name, values in groups.items()
}
result = {'data_origin': 'CONSTRUCTED_DEMONSTRATION', 'groups': summary,
          'scientific_validation': 'NOT_ASSESSED'}
with open('summary.json', 'w') as output:
    json.dump(result, output, indent=2, sort_keys=True)
print(json.dumps(result))
