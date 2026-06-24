# Frontend (Vite + Svelte 5)

## Setup
```bash
cd frontend
npm install
```

## Dev
```bash
npm run dev          # http://localhost:5173, proxies /api + /assets → :8000
```

## Build
```bash
npm run build        # outputs dist/, picked up by FastAPI on http://localhost:8000
```

## Structure
- `src/App.svelte` — top-level layout, polling health, run/cancel
- `src/Dropzone.svelte` — drag-drop + paste + file input
- `src/Result.svelte` — streamed Markdown + figure gallery
- `src/lib/stream.js` — fetch reader → typed callbacks (chunk/image/done/error)
- `src/lib/marked.js` — marked + DOMPurify
