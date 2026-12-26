# Can we trace a merged galaxy measurement to its paper?

SCI-ETL Core 0.7.0 · [UDG catalogue snapshot e085acc](https://github.com/xueromll/udg-catalogue/tree/e085accee070578bac2d4855ae8066d2ee7288b3)

## How much evidence is available?

Of 1,031 rows, 800 have both coordinates, 765 a radius, 658 a distance,
410 a stellar mass and just 27 a dark matter fraction. Only 20 carry all
six numbers. A complete-case analysis would discard 98.1% of the catalogue.

| Papers listed per galaxy | Complete | Total | Complete share |
|---|---:|---:|---:|
| One | 2 | 821 | 0.24% |
| Several | 18 | 210 | 8.57% |

Galaxies with several sources account for 20.4% of entries but 90% of
complete entries. Merging can itself fill gaps. These proportions describe
the saved catalogue and cannot establish a physical difference between groups.

## A check against one paper

I selected all three rows citing [arXiv 2111.01140v2, pp. 5–6](https://arxiv.org/pdf/2111.01140#page=5).
The reference file links the two tables by row number. I compared central
values in decimal degrees, kpc, solar masses (table value × 100 million)
and dark matter fraction within one effective radius (percentage ÷ 100).
Distance is excluded because the tables do not give individual distances.
The script compares decimal values exactly after conversion. Differences
include rounding and require review. It counts missing values separately.

| Galaxy | Table row | Equal fields | Differences, catalogue versus paper |
|---|---:|---:|---|
| GMP 2662 | 16 | 5/5 | None |
| GMP 2673 | 13 | 3/5 | Radius 3.8 vs 3.70 kpc, stellar mass 156 vs 310 million solar masses |
| GMP 2552 | 14 | 4/5 | Stellar mass 64 vs 130 million solar masses |

Both discrepant rows cite four papers. The [merge procedure](https://github.com/xueromll/udg-catalogue/blob/e085acc/README.md#how-it-works)
keeps the first available value per field. The final CSV only lists sources
at galaxy level. We cannot tell which source supplied either mass.
The 12 agreements in 15 comparisons describe this one paper. They do
not estimate extraction accuracy, recall or the reliability of other rows.

## Next experiment

Retain the source ID, table location, original value, unit and conversion
for each selected field. Recover the pre-merge rows for these two galaxies
and check which source supplied each difference. For a broader study,
randomly sample papers before extraction, reserve a held-out set, and have
two reviewers independently label all eligible objects and values.
Agree on units and tolerances before scoring. Report missed objects,
unsupported values and field-level precision and recall separately.
Resample papers as groups for uncertainty intervals because values from
the same paper share formatting and extraction conditions.

## Reproduction

From the Core root with the catalogue checked out alongside it, run

```sh
python benchmarks/catalogue/audit_catalogue.py ../udg-catalogue/data/udg_database_sorted.csv
python -m pytest -q benchmarks/catalogue
python benchmarks/run_throughput.py --sizes 1000 10000 --repeats 3 --exporters csv jsonl --output /tmp/core-throughput.json
```

The [local run](measured.json) used Python 3.14.10 and three entities per
synthetic record. Median elapsed times for 1,000 and 10,000 records were
0.054 and 0.524 seconds for CSV, 0.053 and 0.485 seconds for JSONL.
Per-record time stayed within the existing 1.5× threshold for both.
The benchmark excludes network requests, paper parsing and model inference.
