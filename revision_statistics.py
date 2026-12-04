import argparse
import csv
import itertools
import statistics
from pathlib import Path

ENCODING = {'Yes': 1.0, 'Partial': 0.5, 'No': 0.0}
NOT_APPLICABLE = {'NA', 'N/A'}
BP_LABELS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14.1', '14.2', '15', '16', '17', '18', '19', '20', '21']
PIPELINE_SECTIONS = {
    'Conceptualization': BP_LABELS[0:5],
    'Data Handling': BP_LABELS[5:8],
    'Model Development & Evaluation': BP_LABELS[8:17],
    'Model Deployment': BP_LABELS[17:18],
    'Publication': BP_LABELS[18:22],
}
FIRST_BP_COLUMN = 6


def load(path):
    with open(path, encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    return [row for row in rows[2:] if row and row[0].strip()]


def score(label, non_compliant=0.0):
    label = label.strip()
    if label in NOT_APPLICABLE:
        return None
    if label == 'No':
        return non_compliant
    return ENCODING[label]


def column(label):
    return FIRST_BP_COLUMN + BP_LABELS.index(label)


def bp_mean(papers, label, non_compliant=0.0):
    values = [score(p[column(label)], non_compliant) for p in papers]
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def average_compliance(papers, labels=BP_LABELS, non_compliant=0.0):
    means = [bp_mean(papers, label, non_compliant) for label in labels]
    return statistics.mean([m for m in means if m is not None])


def by_group(papers, key):
    groups = {}
    for paper in papers:
        groups.setdefault(key(paper), []).append(paper)
    return dict(sorted(groups.items()))


def print_not_applicable(papers):
    print('Not-applicable labels per BP:')
    total = 0
    for label in BP_LABELS:
        count = sum(p[column(label)].strip() in NOT_APPLICABLE for p in papers)
        total += count
        if count:
            print(f'  BP {label}: {count}')
    print(f'  total: {total} of {len(papers) * len(BP_LABELS)}')


def print_by_year(papers):
    print('Average compliance per year (mean of per-BP averages):')
    for year, group in by_group(papers, lambda p: p[1]).items():
        print(f'  {year}: {average_compliance(group):.2f} ({len(group)} works)')


def print_sensitivity(papers):
    categories = by_group(papers, lambda p: p[5])
    print('Compliance per pipeline section, mean over telecommunication categories:')
    print('  section | reported | non-compliant as 0.5')
    for section, labels in PIPELINE_SECTIONS.items():
        reported = statistics.mean(average_compliance(g, labels, 0.0) for g in categories.values())
        lenient = statistics.mean(average_compliance(g, labels, 0.5) for g in categories.values())
        print(f'  {section} | {reported:.2f} | {lenient:.2f}')


def print_correlations(papers, threshold=0.4, weak=0.3):
    pairs = []
    sizes = []
    for a, b in itertools.combinations(BP_LABELS, 2):
        both = [(score(p[column(a)]), score(p[column(b)])) for p in papers]
        both = [(x, y) for x, y in both if x is not None and y is not None]
        x = [v for v, _ in both]
        y = [v for _, v in both]
        if statistics.pstdev(x) == 0 or statistics.pstdev(y) == 0:
            continue
        pairs.append((a, b, statistics.correlation(x, y, method='ranked')))
        sizes.append(len(both))
    print(f'Spearman correlations over the works labeled on both BPs of each pair ({min(sizes)} to {max(sizes)} works):')
    print(f'  computable pairs: {len(pairs)}')
    print(f'  pairs with |rho| <= {weak}: {sum(abs(r) <= weak for _, _, r in pairs)}')
    for a, b, r in sorted(pairs, key=lambda t: -abs(t[2])):
        if abs(r) >= threshold:
            print(f'  BP {a} and BP {b}: {r:.2f}')


def print_rl_comparison(papers, rl_csv):
    with open(rl_csv, encoding='utf-8') as f:
        rl = {row['DOI'].strip().lower(): row['RL'] == 'Yes' for row in csv.DictReader(f)}
    groups = {'RL': [], 'not RL': []}
    for paper in papers:
        groups['RL' if rl[paper[3].strip().lower()] else 'not RL'].append(paper)
    print(f"RL works: {len(groups['RL'])} of {len(papers)}")
    without_division = [p for p in papers if p[column('7')].strip() == 'No']
    print(f"Works without data division (BP 7 = No): {len(without_division)}, of which RL: {sum(rl[p[3].strip().lower()] for p in without_division)}")
    for label in ('3', '7', '14.1'):
        print(f"  BP {label}: RL {bp_mean(groups['RL'], label):.2f}, not RL {bp_mean(groups['not RL'], label):.2f}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Statistics quoted in the revised manuscript.')
    parser.add_argument('--input_csv', type=Path, default=Path('dataset/final_results.csv'))
    parser.add_argument('--rl_csv', type=Path, default=Path('dataset/rl_flag.csv'))
    args = parser.parse_args()
    papers = load(args.input_csv)
    print(f'Works: {len(papers)}')
    print(f'Average compliance across all BPs: {average_compliance(papers):.2f}')
    print_not_applicable(papers)
    print_by_year(papers)
    print_sensitivity(papers)
    print_correlations(papers)
    print_rl_comparison(papers, args.rl_csv)
