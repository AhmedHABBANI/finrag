# Error analysis: the 21 wrong answers

Run `results/step3-reliable-shared` (thorough mode, all 366 filings searched, 150 FinanceBench questions):
119 correct, 21 wrong, 7 declined, 3 clarification requests. A model judge graded the answers; it agreed with
human graders on 97.3% of 150 checked cases.

I read every wrong answer next to the question and the FinanceBench reference, then sorted them by cause.
The sorting is my own reading, not a measurement: where a case could fit two causes, it is listed under the one
that decided the outcome.

| Cause | Answers | Share |
|---|---|---|
| 1. A different formula or line item than the reference | 9 | 43% |
| 2. The wrong filing, or the right page never found | 5 | 24% |
| 3. Right figures, wrong reasoning or conclusion | 3 | 14% |
| 4. Reference or question open to debate | 4 | 19% |

Every figure used in these 21 answers is printed on the page cited. The check that finrag runs (each number
must appear on its page) does not catch any of them: it proves a number was read, not that it was the right one.

## 1. A different formula or line item (9)

The numbers are read correctly, but the calculation uses a definition that differs from the reference's.
Financial ratios have no single definition, and FinanceBench's references follow their own conventions.

| Question | finrag | Reference | What differs |
|---|---|---|---|
| AES inventory turnover, FY2022 | 12.1 | 9.5 | Average inventory vs year-end inventory (10,069 / 1,055 = 9.5) |
| AES return on assets, FY2022 | -1.42% | -0.02 | Consolidated net loss (-505), probably vs the loss attributable to AES (-546) |
| 3M quick ratio, Q2 2023 | 0.85 | 0.96 | Which current assets count as "quick" |
| Amcor quick ratio, FY2022 to FY2023 | 0.53 to 0.57 | 0.67 to 0.69 | Same, both say it improved |
| Netflix EBITDA margin, FY2015 | 56.8% | 5.4% | finrag added content amortization ($3.4bn) to D&A |
| JPMorgan value per share in liquidation, Q1 2021 | $82.31 | $66.56 | Book value vs tangible book value per share |
| Corning working capital, FY2022 | $2,278m | $831m | Reported working capital vs operating items only |
| PayPal working capital, FY2022 | $12,416m | $1.6bn | Reported current items vs a narrower set the reference does not name (finrag flagged the customer funds) |
| Best Buy store count, Q2 FY2023 to Q2 FY2024 | 930 to 907 | 982 to 969 | Best Buy-branded stores vs all stores |

Netflix is the most serious: adding streaming content amortization turns a 5% margin into 57%, a reading no
analyst would accept. The others are defensible formulas that differ from the reference.

## 2. The wrong filing, or the right page never found (5)

| Question | What happened |
|---|---|
| "What are three main companies acquired by Pfizer mentioned in this 10K report?" | No year given: finrag answered from a 2023 10-Q, the reference uses the 2021 10-K |
| "How much does Pfizer expect to pay to spin off Upjohn in the future?" | No year given: finrag used the 2021 10-K, the reference a 2023 10-Q |
| Johnson & Johnson adjusted EPS growth, FY2023 | The FY2022 Q4 earnings release was not found; finrag used later 2023 guidance |
| Block operating cash flow, FY2020 | Read from the 2022 10-K instead of the 2020 one, and the wrong figure |
| Boeing's primary customers, FY2022 | The page with "US government, 40% of revenue" was not retrieved; the answer stays generic |

The two Pfizer questions name no period. finrag asks which company when none is named, but not which period.

## 3. Right figures, wrong reasoning or conclusion (3)

- **Boeing effective tax rate**: 0.6% in FY2022 and a 14.7% benefit in FY2021, as in the reference, but the
  change is reported as a 14.1-point decrease. Going from -14.7% to +0.6% is a 15.3-point increase: the sign of a
  benefit was lost.
- **Verizon quick ratio, FY2022**: 0.54, exactly the reference's figure, but finrag calls it typical for a
  telecom operator, where the reference concludes the liquidity is not healthy.
- **CVS Health capital intensity, FY2022**: the same 5.6% fixed assets to total assets as the reference, but the
  opposite conclusion (finrag says not capital intensive).

## 4. Reference or question open to debate (4)

- **Best Buy category that "performed the best (by top line)"**: finrag gives the largest revenue (Computing and
  Mobile Phones); the reference gives the fastest growth (Entertainment).
- **PepsiCo restructuring costs "directly outlined in the income statement", "if not explicitly outlined then
  state 0"**: finrag answers 0 because the income statement has no such line; the reference takes $411m from a note.
- **Pfizer spinning off a large segment as of Q2 2023**: the reference says yes (Upjohn); finrag says the Upjohn
  spin-off was completed in 2020.
- **Verizon capital intensity, FY2022**: finrag and the reference both say yes; the judge marked it wrong, probably
  because the ratios differ.

These answers count as wrong in every score published by this project: changing the references would make the
results incomparable with FinanceBench and with other systems.

## What this suggests

1. **State the formula before calculating**, and follow the textbook definition when the question does not give
   one (year-end vs average, which items are "quick"). Causes 1 and 3 account for 12 of the 21.
2. **Ask for the period** when a question names none, as finrag already does for the company. *Done after
   v1.0: the two Pfizer questions now get a request for the period
   ([results/step5-period-shared](../results/step5-period-shared/report.json)).*
3. **Carry signs explicitly**: a tax benefit or a loss should enter the calculation as a negative number.

These are candidates for the next versions; none has been measured yet.
