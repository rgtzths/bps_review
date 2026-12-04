import argparse
import csv
import itertools
import statistics
from pathlib import Path

from inter_rater_agreement import ORDINAL, read_final_labels, read_relabel_sheet, read_sheet_rows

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
MAGAZINE_ISSNS = {'08908044', '1558156X', '15361284', '01636804', '10897801'}
SERBAN_QUESTIONS = {
    'Conceptualization': ['Q37'],
    'Data Handling': ['Q32', 'Q35', 'Q33', 'Q34', 'Q40', 'Q41'],
    'Model Development & Evaluation': ['Q80', 'Q42', 'Q48', 'Q38'],
    'Model Deployment': ['Q44', 'Q59', 'Q56', 'Q60', 'Q61', 'Q62', 'Q63'],
    'Publication': ['Q36', 'Q47'],
}
SERBAN_ANSWER_SCORES = {'Not at all': 0.0, 'Our training objectives change per experiment': 0.0, 'Partially': 1 / 3, 'Mostly': 2 / 3, 'Completely': 1.0}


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


def print_bp_by_year(papers, high=0.7, low=0.3):
    years = by_group(papers, lambda p: p[1])
    print(f'Mean compliance per BP and year (high above {high}, low below {low}):')
    print('  BP | ' + ' | '.join(years))
    for label in BP_LABELS:
        print(f'  {label} | ' + ' | '.join(f'{bp_mean(group, label):.3f}' for group in years.values()))


def searched_categories(papers):
    return {c: g for c, g in by_group(papers, lambda p: p[5]).items() if not c.startswith('Security')}


def print_sensitivity(papers):
    categories = searched_categories(papers)
    print(f'Compliance per pipeline section, unweighted mean over the {len(categories)} searched telecommunication categories:')
    print('  section | reported | non-compliant as 0.5')
    for section, labels in PIPELINE_SECTIONS.items():
        reported = statistics.mean(average_compliance(g, labels, 0.0) for g in categories.values())
        lenient = statistics.mean(average_compliance(g, labels, 0.5) for g in categories.values())
        print(f'  {section} | {reported:.2f} | {lenient:.2f}')


def spearman(papers, a, b):
    both = [(score(p[column(a)]), score(p[column(b)])) for p in papers]
    both = [(x, y) for x, y in both if x is not None and y is not None]
    return statistics.correlation([x for x, _ in both], [y for _, y in both], method='ranked')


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


def print_magazines(papers):
    groups = {'magazines': [], 'other journals': []}
    for paper in papers:
        groups['magazines' if paper[2].strip().zfill(8) in MAGAZINE_ISSNS else 'other journals'].append(paper)
    print('Magazine articles against other journals:')
    for name, group in groups.items():
        means = ', '.join(f'BP {l} {bp_mean(group, l):.2f}' for l in ('4', '6', '9', '12', '13'))
        print(f'  {name}: {len(group)} works, average compliance {average_compliance(group):.2f}, {means}')
    gaps = sorted(((bp_mean(groups['other journals'], l) - bp_mean(groups['magazines'], l), l) for l in BP_LABELS), reverse=True)
    print('  largest gaps (other journals minus magazines): ' + ', '.join(f'BP {l} {gap:.2f}' for gap, l in gaps[:5]))


def print_general_ml(workbook):
    rows = read_sheet_rows(workbook, 'full data')
    header = {v: k for k, v in rows[0].items()}
    print('General ML (Serban et al.), raw responses, not-applicable answers excluded:')
    for section, questions in SERBAN_QUESTIONS.items():
        per_question = []
        for q in questions:
            values = [SERBAN_ANSWER_SCORES[r[header[q]]] for r in rows[1:] if r.get(header[q]) in SERBAN_ANSWER_SCORES]
            per_question.append(statistics.mean(values))
        print(f'  {section}: {statistics.mean(per_question):.2f}')


def print_relabel_totals(relabel_xlsx, input_csv):
    relabel = read_relabel_sheet(relabel_xlsx)
    final = read_final_labels(input_csv)
    pairs = [(final[doi][bp], labels[bp]) for doi, labels in relabel.items() for bp in BP_LABELS if bp in labels]
    disagreements = [(f, r) for f, r in pairs if f != r]
    ordinal = [(ORDINAL[f], ORDINAL[r]) for f, r in disagreements if f in ORDINAL and r in ORDINAL]
    print(f'Blind relabel of {len(relabel)} papers against the final labels:')
    print(f'  pairs: {len(pairs)}, agreements: {len(pairs) - len(disagreements)}, disagreements: {len(disagreements)}')
    print(f'  relabel higher: {sum(r > f for f, r in ordinal)}, relabel lower: {sum(r < f for f, r in ordinal)}, involving not applicable: {len(disagreements) - len(ordinal)}')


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
    print('Spearman correlations within each group:')
    for a, b in (('3', '14.1'), ('7', '14.1'), ('3', '7')):
        print(f"  BP {a} and BP {b}: RL {spearman(groups['RL'], a, b):.2f}, not RL {spearman(groups['not RL'], a, b):.2f}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Statistics quoted in the revised manuscript.')
    parser.add_argument('--input_csv', type=Path, default=Path('dataset/final_results.csv'))
    parser.add_argument('--rl_csv', type=Path, default=Path('dataset/rl_flag.csv'))
    parser.add_argument('--serban_workbook', type=Path, default=Path('dataset/serban2020_adoption_ranks.xlsx'))
    parser.add_argument('--relabel_xlsx', type=Path, default=Path('dataset/blind_relabel_first20.xlsx'))
    args = parser.parse_args()
    papers = load(args.input_csv)
    print(f'Works: {len(papers)}')
    print(f'Average compliance across all BPs: {average_compliance(papers):.2f}')
    print_not_applicable(papers)
    print_by_year(papers)
    print_bp_by_year(papers)
    print_sensitivity(papers)
    print_correlations(papers)
    print_rl_comparison(papers, args.rl_csv)
    print_magazines(papers)
    print_general_ml(args.serban_workbook)
    print_relabel_totals(args.relabel_xlsx, args.input_csv)
