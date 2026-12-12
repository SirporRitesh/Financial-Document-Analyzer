# Power BI dashboard

`metrics.csv` is an export of the four sample 10-K reports (27 rows, one per metric). The `.pbix`
and the screenshot are made by hand in Power BI Desktop using the steps below.

The committed `.pbix` is a simpler page than the layout in section 3: company and metric slicers,
value and year-on-year charts, and a detail table, with no cards or margin charts.

Refresh the CSV from a running app at `/api/export/metrics.csv` (or the "Download metrics CSV"
button) and save it over `powerbi/metrics.csv`.

## 1. Load the data

1. Install Power BI Desktop from the Microsoft Store and open a blank report.
2. **Home → Get data → Text/CSV**, choose `powerbi/metrics.csv`.
3. Set **File origin** to `65001: Unicode (UTF-8)` and **Delimiter** to `Comma`, then
   **Transform Data**.
4. Name the query `metrics`.
5. Set the column types (**Transform → Data type**). If asked, **Replace current**:

   | Column | Type |
   |---|---|
   | `report_id`, `metric_id` | Whole number |
   | `value`, `yoy_change_pct` | Decimal number (use **Using Locale → English (United States)** if your system uses decimal commas) |
   | `source_page` | Whole number (empty for the sample data) |
   | everything else | Text |

6. **Home → Close & Apply**.
7. In **Data view**, select `source_url` and set **Column tools → Data category → Web URL**.

## 2. Add the measures

**Home → Enter data**, name the empty table `_Measures`, then add each measure with
**Modeling → New measure**.

```DAX
Revenue = CALCULATE(SUM(metrics[value]), metrics[metric_name] = "Revenue")
```
```DAX
Operating Income = CALCULATE(SUM(metrics[value]), metrics[metric_name] = "Operating income")
```
```DAX
Net Income = CALCULATE(SUM(metrics[value]), metrics[metric_name] = "Net income")
```
```DAX
Operating Cash Flow = CALCULATE(SUM(metrics[value]), metrics[metric_name] = "Operating cash flow")
```
```DAX
Operating Margin = DIVIDE([Operating Income], [Revenue])
```
```DAX
Net Margin = DIVIDE([Net Income], [Revenue])
```
```DAX
Cash Conversion = DIVIDE([Operating Cash Flow], [Net Income])
```
```DAX
Revenue YoY = DIVIDE(CALCULATE(SELECTEDVALUE(metrics[yoy_change_pct]), metrics[metric_name] = "Revenue"), 100)
```

Formats (**Measure tools → Format**): the two margins and `Revenue YoY` as Percentage with 1
decimal; `Cash Conversion` as Decimal number with 2 decimals. The money measures are in
**USD millions**: set them to Whole number with a thousands separator.

`Revenue YoY` is blank on totals on purpose. Percentages of different companies don't add up.

## 3. Build one page

Name the page `Overview`. Add, top to bottom:

| Visual | Fields | Settings |
|---|---|---|
| Text box | `Annual report comparison (USD millions)` | |
| Slicer | `metrics[company_name]` | Style: Tile |
| Four cards | `Revenue`, `Net Income`, `Operating Margin`, `Cash Conversion` | |
| Clustered bar chart | Y: `company_name`, X: `Revenue`, `Operating Income`, `Net Income` | Data labels on |
| Clustered column chart | X: `company_name`, Y: `Operating Margin`, `Net Margin` | Y axis starts at 0 |
| Bar chart | Y: `company_name`, X: `Revenue YoY` | Title: Revenue change on prior year |
| Table | `company_name`, `fiscal_period`, `metric_name`, `value`, `unit`, `yoy_change_pct`, `source_url` | Set `value` and `yoy_change_pct` to **Don't summarize**; format `source_url` with URL icon |

Do not sum `value` without filtering by metric: it mixes revenue, income, cash and per-share
figures.

Say on the page that fiscal years differ: Alphabet is FY2025, the others FY2026, and each
company's year ends in a different month.

## 4. Check the numbers

With every company selected the cards should read **Revenue 1,429,447**. Per company:

| Company | Revenue | Net margin | Operating margin | Cash conversion |
|---|---|---|---|---|
| Alphabet | 402,836 | 32.8% | 32.0% | 1.25 |
| Apple | 478,834 | 27.6% | 33.0% | 1.10 |
| Microsoft | 331,839 | 40.3% | 46.8% | 1.37 |
| NVIDIA | 215,938 | 55.6% | 60.4% | 0.86 |

These match the `metrics.csv` committed here.

## 5. Save and capture

1. **File → Save as** `powerbi/financial_analytics.pbix`.
2. With all companies selected, choose **View → Fit to page**, press `Win + Shift + S`, capture
   the report canvas and save it as `docs/powerbi-dashboard.png`.
3. Before committing, open **Home → Transform data → Data source settings**. The only source
   should be `metrics.csv`, with no credentials. The file keeps the CSV's full folder path, so
   check that it shows nothing you don't want public. Don't publish the report to the Power BI
   service from this file unless you mean to.

Cash flow items and risks are not in the CSV; the export is the metrics view only.
