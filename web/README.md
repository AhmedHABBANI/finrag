# finrag web

Next.js interface of finrag. It calls the FastAPI server in `src/finrag/api.py`.

```bash
npm install        # also copies the pdf.js worker into public/
npm run dev        # http://localhost:3000, with the API on http://localhost:8000
npm run typecheck
```

Set `NEXT_PUBLIC_API_URL` if the API runs elsewhere.
