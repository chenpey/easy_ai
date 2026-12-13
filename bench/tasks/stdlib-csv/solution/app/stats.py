import csv
from collections import Counter


def column_counts(path, column):
    with open(path, newline="", encoding="utf-8") as handle:
        return dict(Counter(row[column] for row in csv.DictReader(handle)))
