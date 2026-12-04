import argparse
import csv
import re
import statistics
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BP_LABELS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14.1', '14.2', '15', '16', '17', '18', '19', '20', '21']
ORDINAL = {'No': 0, 'Partial': 1, 'Yes': 2}
FIRST_BP_COLUMN = 6
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def column_index(ref):
    index = 0
    for char in re.match(r'[A-Z]+', ref).group():
        index = index * 26 + ord(char) - 64
    return index - 1


def read_sheet_rows(path, sheet_name):
    with zipfile.ZipFile(path) as archive:
        shared = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            for item in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('m:si', NS):
                shared.append(''.join(t.text or '' for t in item.iter(f"{{{NS['m']}}}t")))
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        names = [s.get('name') for s in workbook.find('m:sheets', NS)]
        sheet = ET.fromstring(archive.read(f'xl/worksheets/sheet{names.index(sheet_name) + 1}.xml'))
        rows = []
        for row in sheet.iter(f"{{{NS['m']}}}row"):
            values = {}
            for cell in row.findall('m:c', NS):
                kind = cell.get('t')
                if kind == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.iter(f"{{{NS['m']}}}t"))
                elif cell.find('m:v', NS) is None:
                    continue
                elif kind == 's':
                    value = shared[int(cell.find('m:v', NS).text)]
                else:
                    value = cell.find('m:v', NS).text
                values[column_index(cell.get('r'))] = value.strip()
            rows.append(values)
    return rows


def read_relabel_sheet(path, sheet_name='Labels'):
    rows = read_sheet_rows(path, sheet_name)
    header = rows[0]
    doi_column = next(i for i, v in header.items() if v == 'DOI')
    bp_columns = {v.replace('BP ', ''): i for i, v in header.items() if v.startswith('BP ')}
    return {r[doi_column].lower(): {bp: r.get(i, '') for bp, i in bp_columns.items()} for r in rows[1:] if r.get(doi_column)}


def read_final_labels(path):
    with open(path, encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))[2:]
    return {r[3].strip().lower(): {bp: r[FIRST_BP_COLUMN + i].strip() for i, bp in enumerate(BP_LABELS)} for r in rows if r and r[0].strip()}


def weighted_kappa(a, b, categories=3):
    n = len(a)
    observed = sum(abs(x - y) for x, y in zip(a, b)) / (categories - 1) / n
    pa = [a.count(k) / n for k in range(categories)]
    pb = [b.count(k) / n for k in range(categories)]
    expected = sum(pa[i] * pb[j] * abs(i - j) / (categories - 1) for i in range(categories) for j in range(categories))
    if expected == 0:
        return None
    return 1 - observed / expected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Linearly weighted Cohen\'s kappa between a blind relabel and the final labels, or between two relabels.')
    parser.add_argument('relabel_xlsx', type=Path)
    parser.add_argument('--input_csv', type=Path, default=Path('dataset/final_results.csv'))
    parser.add_argument('--against_xlsx', type=Path, help='second relabel workbook to compare with instead of the final labels')
    args = parser.parse_args()

    relabel = read_relabel_sheet(args.relabel_xlsx)
    if args.against_xlsx:
        final = read_relabel_sheet(args.against_xlsx)
        extra = [doi for doi in final if doi not in relabel]
        if extra:
            raise SystemExit(f'DOIs only in {args.against_xlsx}: {extra}')
    else:
        final = read_final_labels(args.input_csv)
    missing = [doi for doi in relabel if doi not in final]
    if missing:
        raise SystemExit(f'DOIs not found in the reference labels: {missing}')
    bps = [bp for bp in BP_LABELS if all(bp in labels for labels in relabel.values()) and all(bp in final[doi] for doi in relabel)]

    print(f'Papers relabeled: {len(relabel)}')
    print('BP | pairs | exact agreement | weighted kappa')
    kappas = []
    for bp in bps:
        pairs = [(final[doi][bp], labels[bp]) for doi, labels in relabel.items()]
        unlabeled = [p for p in pairs if p[1] == '']
        if unlabeled:
            raise SystemExit(f'BP {bp}: {len(unlabeled)} papers without a relabel')
        ordinal = [(ORDINAL[x], ORDINAL[y]) for x, y in pairs if x in ORDINAL and y in ORDINAL]
        agreement = sum(x == y for x, y in pairs) / len(pairs)
        kappa = weighted_kappa([x for x, _ in ordinal], [y for _, y in ordinal]) if ordinal else None
        if kappa is not None:
            kappas.append(kappa)
        shown = 'undefined (no variation)' if kappa is None else f'{kappa:.2f}'
        print(f'{bp} | {len(ordinal)} | {agreement:.2f} | {shown}')
    if not kappas:
        raise SystemExit('No BP has a defined kappa')
    print(f'Median kappa over {len(kappas)} BPs: {statistics.median(kappas):.2f} (range {min(kappas):.2f} to {max(kappas):.2f})')
