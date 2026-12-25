# finrag

[![Check](https://github.com/AhmedHABBANI/finrag/actions/workflows/check.yml/badge.svg)](https://github.com/AhmedHABBANI/finrag/actions/workflows/check.yml)

**Ask questions about company filings and get answers you can check.** finrag searches 366 SEC filings
(10-K, 10-Q, 8-K, earnings releases) from 41 US companies, computes ratios in code rather than in the
model, marks every figure it uses on the filing page it comes from, and says so when the filings don't
hold the answer.

**Live demo: [finrag-nine.vercel.app](https://finrag-nine.vercel.app)** · **Code:
[github.com/AhmedHABBANI/finrag](https://github.com/AhmedHABBANI/finrag)**

The demo runs on free hosting: after a quiet period the server takes about a minute to wake up, and each visitor
can ask 10 questions per hour.

![finrag answering a liquidity question: the quick ratio is computed line by line, and each figure is marked on AMD's balance sheet](Docs/images/answer.png)

## Results

Evaluated on the 150 public questions of [FinanceBench](https://github.com/patronus-ai/financebench), searching
all 366 filings (53,901 pages) without being told which one holds the answer.

| System | Correct | Wrong | Declined | Asked which company |
|---|---|---|---|---|
| **finrag, thorough mode** (default) | **119 (79.3%)** | 21 | 7 | 3 |
| finrag, fast mode | 111 (74.0%) | 31 | 5 | 3 |
| GPT-4 Turbo with retrieval, published by FinanceBench (2023) | 29 (19.3%) | 20 | 101 | – |

- **Not tuned on the test set.** Settings were chosen on 45 questions (split by company). On the other 105:
  82 correct (78.1%).
- **It declines when it should.** On 60 questions written for this project whose answer is not in the
  filings (company not covered, period not published, detail never disclosed), finrag declined all 60. A
  version without finrag's checks also declines all 60: this comes mostly from the model and the instructions.
- **Asking for the period.** Since v1.0, finrag asks which period a question means when it names none and
  the answer depends on it. On the same run, 3 questions now get that request instead of an answer: two
  that were wrong (Pfizer, "this 10K report") and one that was declined. The table above stays the v1.0
  measure; with the period request: 119 correct, 19 wrong, 6 declined, 6 requests
  ([results/step5-period-shared](results/step5-period-shared/report.json)).
- **Answer model.** The table was measured with `nemotron-3-ultra`, which NVIDIA stopped serving in December 2026.
  finrag now answers with `nemotron-3.5-super`. Same run, with the period request: 119 correct, 17 wrong,
  8 declined, 6 requests; 81 of the 105 untuned questions; all 60 unanswerable questions declined; median
  31 s per question in evaluation, against 38 s for Ultra
  ([results/step6-super-shared](results/step6-super-shared/report.json)). Fast mode was not remeasured.
- **Speed**, one user, median of 8 questions: 58 s in thorough mode, about 11 s in fast mode.
- **Grading.** finrag's answers are graded by a model (Qwen4 35B), which agreed with FinanceBench's human
  graders on 97.3% of 150 checked cases. The GPT-4 Turbo row uses the human grades published with FinanceBench.
  Newer models explain part of the gap with 2023, not only the retrieval.

Every number in this README comes from a recorded run in [`results/`](results/).

## How it works

```mermaid
flowchart LR
    Q[Message] --> W[Rewrite a follow-up<br/>as a full question]
    W --> I{Sort the message}
    I -->|greeting, about, off topic| X[Direct reply]
    I -->|question on filings| P[Plan<br/>company, period,<br/>filing type, queries]
    P -->|no company, or no period<br/>when it matters| C[Ask which company<br/>or which period]
    P --> S[Hybrid search<br/>BM25 + embeddings,<br/>fused by rank]
    S --> F[Filter and weight<br/>by company and period]
    F --> R[LLM reranking<br/>top 40 to top 15]
    R --> A[Answer<br/>figures copied with their page]
    A --> K[Arithmetic in code,<br/>each figure looked up<br/>on its page]
    K --> O[Answer, calculation<br/>and sources]
    K -->|evidence missing| D[Decline, list the<br/>latest filings]
```

1. **Read follow-ups.** In a conversation, a fast model rewrites a message such as "And in 2021?" into a full
   question, using the last three exchanges; a complete question or a greeting is kept as written. On 40
   conversations written for the project, 38 rewrites are right, including 17 of the 19 kept out of tuning
   ([results/followups-v4](results/followups-v4/report.json)). Only the rewritten question goes further: the
   answer model never sees the conversation.
2. **Sort the message.** Greetings, questions about finrag and off-topic requests get a direct reply
   instead of a search. All 150 FinanceBench questions and 59 of the 60 unanswerable ones stay on the
   filings path; 52 of 56 messages written for the project are sorted right
   ([results/intents-v4](results/intents-v4/report.json)).
3. **Understand the question.** A fast model, helped by rules in code, extracts the company, fiscal year,
   quarter and filing type, and writes short search queries. When a covered company is named without a period
   and the answer depends on one ("What was AMD's revenue?"), finrag asks which period and offers the filings;
   questions about the business in general, trends or "the latest" use the most recent filing. On 30
   questions written for the project, 29 decisions are right
   ([results/periods-v3](results/periods-v3/report.json)).
4. **Find the pages.** Each page of each filing is one chunk. Pages are ranked by keywords (BM25) and by
   meaning (1,024-dimension embeddings), the rankings are fused (reciprocal rank fusion), pages from other
   companies are dropped and matching periods are weighted up. A model then reorders the top 40.
5. **Answer with figures, not prose.** The model copies each figure it uses with its page and writes the
   formula; **Python does the arithmetic**. Each figure must be found on the page it cites, otherwise the
   model gets one chance to fix it or must decline.
6. **Show the evidence.** The web app marks every figure on the PDF page, so a reader can check it in one click.

### What each search component adds

Measured with a single-call answer, before the calculation and checks were added.

| Variant | Right page in top 10 | Correct (150) | Correct, untuned 105 |
|---|---|---|---|
| BM25 on the raw question | 12.7% | 27 (18.0%) | 14 (13.3%) |
| + company, period and targeted queries | 62.0% | 99 (66.0%) | 69 (65.7%) |
| + semantic search | 85.3% | 119 (79.3%) | 83 (79.0%) |
| + LLM reranking | 88.0% | 122 (81.3%) | 84 (80.0%) |

Understanding the question before searching did most of the work. With the right filing handed over, the
same answerer gets 125: retrieval is no longer the main limit. The last step's gain (3 questions) is too small
to be conclusive.

## Where it fails

When finrag answers, it is wrong 15% of the time. I read all 21 wrong answers
([full analysis](Docs/error-analysis.md)):

| Cause | Answers |
|---|---|
| A different formula or line item than the reference (average vs year-end inventory, book vs tangible book value…) | 9 |
| The wrong filing, or the right page never found (two questions name no period) | 5 |
| Right figures, wrong reasoning (a tax benefit's sign lost, opposite conclusions from the same ratio) | 3 |
| Reference or question open to debate | 4 |

Every figure in those 21 answers is printed on the cited page. Checking that a number is on its page proves it
was read, not that it was the right number for the question. The checks did not clearly reduce mistakes either
(21 wrong answers vs 24 without them, same retrieval): their value today is traceability.

## Design choices

- **One chunk per page.** Financial tables stay whole, a citation is a page you can open, and FinanceBench
  annotates evidence by page.
- **No vector database.** 53,901 × 1,024 vectors fit in a 221 MB NumPy file; an exact search takes about 9 ms.
  A database would add a service and speed up nothing noticeable.
- **No LLM framework.** Plain HTTP calls to an OpenAI-compatible API, so each step stays visible and measurable.
  Every model call is cached on disk, so runs are reproducible and repeated questions cost nothing.
- **Free models** from NVIDIA's API catalogue: `nemotron-3.5-super` answers, `nemotron-3.5-lightning` plans and
  reranks. Each model is one line in `src/finrag/config.py`.
- **Embeddings computed locally.** When NVIDIA stopped serving `nemotron-3.5-embed-1b` for free, finrag switched
  to the same model's open weights, run on the CPU: on 153 queries the local vectors match the API's
  (cosine similarity ≥ 0.9999), so the index and the results stay valid. A question takes about 1.6 s to embed.
- **Honest evaluation.** FinanceBench's answers and evidence are used only to grade, never in the index or the
  prompts. The model judge was checked against human grades before being trusted.

Decisions and their reasons are logged, in French, in [Docs/decisions.md](Docs/decisions.md).

## Web app

![Home page of finrag with four example questions](Docs/images/home.png)

A chat interface built with Next.js and FastAPI:

- **Live steps** while the answer is written: the question as understood, the 15 pages selected (readable after
  about 3 seconds), then the reading and the checks.
- **Answer** with the key figure, the calculation line by line and the result of the checks.
- **Sources panel**: the filing page with each figure marked; select a figure to jump to it.
- **Follow-up questions**: "And in 2019?" or "Same for Intel" are understood, and the question as finrag read it
  is shown under the message.
- **No answer, said clearly**: what is missing and the latest filings available. With no company named, finrag
  asks which one instead of guessing, and the same for the period when the answer depends on it.
- **History** kept in the browser, and an **evaluation page** with the scores and all 21 mistakes.
- **Example questions** on the home page play back answers recorded from the live system, step by step, so
  they work even while the server sleeps ([deploy/record_examples.py](deploy/record_examples.py)).

![Evaluation page: 119 of 150 correct, compared with GPT-4 Turbo, and what each search component adds](Docs/images/evaluation.png)

## Hosting

Free, with no paid plan:

- **Web app** on Vercel (Hobby plan).
- **API** in a Hugging Face Space. The free plan only runs Gradio apps (on ZeroGPU hardware), so finrag's FastAPI
  routes are added to a minimal Gradio app ([deploy/space/app.py](deploy/space/app.py)). The GPU is only lent to
  Gradio calls, so query embeddings run on the Space's CPU: about 0.2 s per question.
- **Data** (index, page text, filings) in a private Hugging Face dataset, downloaded when the Space starts. A cold
  start takes about 50 s: 17 s for the 1.2 GB of data, 19 s to load the index and the embedding model.
- **Keys** stay in the Space's secrets: the NVIDIA key, and a read-only Hugging Face key limited to the dataset.
- **Usage limits** protect the free NVIDIA key: 10 questions per hour per visitor and 200 per day overall
  ([src/finrag/limits.py](src/finrag/limits.py)). Off when running locally.

`uv run python deploy/push_space.py` sends a new version of the API code to the Space.

## Run it

Requirements: [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 20+, and a free
[NVIDIA API key](https://build.nvidia.com) in `.env` (see `.env.example`). The first search downloads the embedding model
(3 GB) into `data/models/`.

Copy `data/*.jsonl` and `pdfs/` from the [FinanceBench repository](https://github.com/patronus-ai/financebench)
into `data/financebench/`, then build the index:

```bash
uv sync
uv run python -m finrag.extract      # text of every PDF page
uv run python -m finrag.retrieval    # BM25 index
uv run python -m finrag.embed        # page embeddings (several hours on a CPU; FINRAG_EMBED=api to use an API)
```

Start the app, in two terminals:

```bash
uv run uvicorn finrag.api:app --port 8000     # API: search, answers, PDFs, results
cd web && npm install && npm run dev          # http://localhost:3000
```

Evaluate and check:

```bash
uv run python -m finrag.evaluate --name my-run              # the 150 FinanceBench questions
uv run python -m finrag.evaluate --traps --name my-traps    # the 60 unanswerable questions
bash checks/check.sh                                        # lint, tests, web type check
```

## Project layout

```
src/finrag/    extraction, search (plan, retrieval, embed, search, rerank), answers (reliable, calc,
               numbers), evaluation (evaluate, judge, judge_check) and the API
web/           Next.js app
deploy/        the Hugging Face Space that hosts the API, and the script that updates it
eval/          the 60 unanswerable questions
results/       every recorded run: report.json and answers.jsonl
tests/         unit and API tests
Docs/          specification, decisions log, error analysis
```

## Next steps

- **Fewer formula mistakes**: state the definition before calculating, and check that a result is plausible
  (a 57% EBITDA margin for Netflix should not pass).
- **Signs**: carry losses and tax benefits as negative numbers through the calculation.

## Data

FinanceBench (Patronus AI) is licensed CC BY-NC 4.0 and is not redistributed in this repository. The live demo
shows the filings with credit to FinanceBench, for non-commercial use. The filings are public SEC documents.
