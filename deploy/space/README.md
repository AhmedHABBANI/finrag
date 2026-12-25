---
title: finrag API
emoji: 📊
colorFrom: red
colorTo: gray
sdk: gradio
sdk_version: 6.34.0
python_version: "3.12"
app_file: app.py
pinned: false
license: cc-by-nc-4.0
short_description: API of finrag, Q&A over SEC filings with citations
---

# finrag API

Backend of finrag, an assistant that answers questions about SEC filings (10-K, 10-Q, 8-K), computes ratios
in code, cites the page of every figure and declines when the filings don't hold the answer.

The routes live under `/api/` (`/api/ask`, `/api/pdf/{doc}`, `/api/companies`, `/api/results`,
`/api/health`) and are called by the web app. Filings and questions come from
[FinanceBench](https://github.com/patronus-ai/financebench) (CC BY-NC 4.0); questions are answered by free
NVIDIA models.

- Web app: [finrag-nine.vercel.app](https://finrag-nine.vercel.app)
- Source code, evaluation and design notes: [github.com/AhmedHABBANI/finrag](https://github.com/AhmedHABBANI/finrag)
