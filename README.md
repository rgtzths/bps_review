# bps_review

Code and data for the paper "ML Best Practices Compliance in 6G: A Methodological Review" (Rafael Teixeira, Julio Corona, Rafael Direito, Mário Antunes, Diogo Gomes, Rui L. Aguiar). The paper reviews 157 Q1 journal papers published between 2020 and 2024 that propose ML models for 6G, and checks their compliance with 21 ML best practices (BPs). The repository includes the search exports, the crawlers, the screening workbook, the per-paper labels, and the scripts that produce the figures and statistics in the paper.

## Requirements

- Python 3.12 (pinned in `.python-version`).
- Analysis dependencies are pinned in `requirements.txt`: matplotlib 3.10.6, seaborn 0.13.2, pandas 2.3.2 and openpyxl 3.1.5.
- The crawlers additionally need `selenium`, `webdriver-manager` and Firefox. Their versions were not recorded when the searches were run (January 2025), and the database web interfaces have changed since, so the committed exports are the reference data.

Set up an environment with either tool:

```
uv venv --python 3.12 && uv pip install -r requirements.txt
```

```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Repository layout

```
bps_review/
	.python-version
	analyze_results.py
	requirements.txt
	filter_results.py
	inter_rater_agreement.py
	revision_statistics.py
	statistics_extractor.py
	crawlers/
		ieee.side
		ieeexplore_scraper.py
		scopus.side
		scopus_scraper.py
		wos.side
		wos_scraper.py
	dataset/
		complete_revision_process.xlsx
		crawler_results_cleaned.csv
		exclusion_reasons.csv
		final_results.csv
		journal_length_rules.csv
		rl_flag.csv
		scimagojr_concatenated.csv
		serban2020_adoption_ranks.xlsx
	figures/
		full_heatmap.pdf
		full_heatmap.png
		heatmap_by_category.pdf
		heatmap_by_category.png
		heatmap_by_category_old.png
		heatmap_by_parent_category.pdf
		heatmap_by_parent_category.png
		heatmap_by_parent_category.svg
		heatmap_by_year.pdf
		heatmap_by_year.png
	results_ieee/
		export2025.01.14-03.49.37.csv
		export2025.01.14-03.50.40.csv
		export2025.01.14-03.51.43.csv
		export2025.01.14-03.52.48.csv
		export2025.01.14-03.52.55.csv
		export2025.01.14-03.54.01.csv
		export2025.01.14-03.54.10.csv
		ieeexplore_export.csv
		ieeexplore_quartile_filter.csv
	results_scopus/
		scopus.csv
		scopus_export.csv
		scopus_quartile_filter.csv
	results_wos/
		savedrecs.xls
		wos_export.csv
	scimagojr/
		preprocess_scimagojr.py
		scimagojr 2019.csv
		scimagojr 2020.csv
		scimagojr 2021.csv
		scimagojr 2022.csv
		scimagojr 2023.csv
```

## Scripts

- analyze_results.py: generates heatmaps from the final results CSV and can plot year-based averages.
- filter_results.py: filters and cleans raw crawler outputs.
- statistics_extractor.py: extracts aggregate statistics for reporting.
- revision_statistics.py: prints the not-applicable counts, yearly averages, per-BP yearly means, the sensitivity table (non-compliant labels scored 0.5), the Spearman correlations, the magazine comparison and the blind relabel totals quoted in the paper. Standard library only.
- inter_rater_agreement.py: computes a linearly weighted Cohen's kappa per BP between a blind relabel workbook and the final labels. Standard library only.
- crawlers/*: scrapers for IEEE Xplore, Scopus, and Web of Science.
- scimagojr/preprocess_scimagojr.py: prepares ScimagoJR data for filtering.

## Usage

Run the commands from the repository root with the environment activated.

Generate Figs. 5, 6, 8 and 9 from the final dataset (written to `figures/`; Fig. 7 needs its own flag, see the table):

```
python analyze_results.py --all
```

Figures in the paper and the commands that produce them:

| Paper figure | Command | Output file |
|---|---|---|
| Fig. 5, compliance by telecommunication category | `python analyze_results.py --heatmap_by_category` | `heatmap_by_category.pdf` |
| Fig. 6, compliance by year | `python analyze_results.py --heatmap_by_year` | `heatmap_by_year.pdf` |
| Fig. 7, BP correlation | `python analyze_results.py --plot_bp_correlation_heatmap` | `bp_correlation_heatmap.pdf` |
| Fig. 8, compliance by ML pipeline section with the General ML row | `python analyze_results.py --heatmap_by_parent_category` | `heatmap_by_parent_category.pdf` |
| Fig. 9, per-paper labels | `python analyze_results.py --full_heatmap` | `full_heatmap.pdf` |

Statistics reported in the text:

```
python analyze_results.py --print_results_by_year
python analyze_results.py --print_compliance_by_telecom_category
python analyze_results.py --print_bp_correlations
python revision_statistics.py
```

The correlation heatmap and the printed correlations use Spearman's rank correlation by default. Each pair uses the works labeled on both of its BPs, so not-applicable labels remove a work only from the pairs that involve them.

Inter-reviewer agreement on the blind relabel of the first 20 papers:

```
python inter_rater_agreement.py <relabel workbook>.xlsx
```

The blind relabel of the first 20 papers is `dataset/blind_relabel_first20.xlsx`; `python inter_rater_agreement.py dataset/blind_relabel_first20.xlsx` reproduces `dataset/blind_relabel_kappa.txt`, the per-BP agreement reported in the paper.

To compare two independent relabels of the same papers instead of a relabel and the final labels:

```
python inter_rater_agreement.py <first workbook>.xlsx --against_xlsx <second workbook>.xlsx
```

`dataset/rl_flag.csv` flags each work as reinforcement learning (RL) when its title or abstract reports an RL method, with the matched text as evidence; `revision_statistics.py` uses it for the RL against non-RL comparison.

`dataset/journal_length_rules.csv` lists the article-length rule of each of the 32 journals in the sample, with its source and the date it was checked. IEEE journals with page allowances come from the 2026 IEEE Article Processing Charge list.

The General ML row of Fig. 8 is computed from `dataset/serban2020_adoption_ranks.xlsx`, the per-practice adoption shares of Serban et al. (2020), "Adoption and Effects of Software Engineering Best Practices in Machine Learning", ESEM 2020. The scores come from the raw responses in the "full data" sheet: the answers Not at all, Partially, Mostly and Completely are scored 0, 1/3, 2/3 and 1, blank answers and answers stating that a practice does not apply are excluded, "Our training objectives change per experiment" is scored as Not at all, and each pipeline section averages its practices. `revision_statistics.py` prints the same values with the standard library. The telecommunications average row is the unweighted mean of the seven searched categories, without Security and Privacy, which is drawn below a separator.

Re-run the Q1 filter and de-duplication of the search exports. The script writes `crawler_results_cleaned.csv` to `--output_dir` and also rewrites the `*_quartile_filter.csv` files next to each export:

```
python filter_results.py --output_dir filtered_results
```

Record counts at each selection stage (PRISMA 2020 flow):

| Stage | Records |
|---|---|
| Identified: IEEE Xplore / Scopus / Web of Science | 505 / 276 / 172 (953) |
| Removed: journal not Q1 in 2019 to 2023 | 583 |
| Removed: duplicate DOI | 126 |
| Screened on title and abstract (`Initial Screening Abstract` sheet) | 244 |
| Excluded at screening | 76 |
| Assessed in full text | 168 |
| Excluded after full-text reading | 11 |
| Included (`dataset/final_results.csv`) | 157 |

The flow diagram in the paper (Fig. 4) is `figures/prisma_flow.tex`, built with `pdflatex figures/prisma_flow.tex`.

The exclusion reason for each of the 87 excluded records is in `dataset/exclusion_reasons.csv` (stage `title/abstract screening` or `full-text eligibility`).

Customize input and output paths:

```
python analyze_results.py --all --input_csv dataset/final_results.csv --output_dir figures
```

## Data flow (high level)

1. Crawler exports land in results_ieee/, results_scopus/, and results_wos/.
2. filter_results.py cleans and consolidates crawler outputs into dataset/crawler_results_cleaned.csv.
3. Based on the crawler_results_cleaned.csv the complete_revision_process.xlsx is created.
4. The Excel has five sheets
 - one for abstract filtering 'Initial Screening Abstract', 
 - the second extracts the valid papers from the second,
 - the third/fourth frezes the results extracted from the second and provides a second in-depth filter after full-read and categorization
 - the fifth removes any paper that was filtered out in the fourth sheet leaving only the works that were fully categorized.
5. The fifth sheet is extracted from the excel and is named final_results.csv
6. The analyze_results.py creates plots based on the final_results.csv.

## Notes

- Plots are saved into the figures/ directory.
- Some files are large; keep raw exports under their respective results_* folders.


