// Streams an image to /api/ocr and dispatches typed events to callbacks.
// Returns an AbortController so the caller can cancel.
export function streamOcr(file, { onChunk, onImage, onDone, onError, onOpen, onClose }) {
  const controller = new AbortController();
  const fd = new FormData();
  fd.append('file', file);

  (async () => {
    let resp;
    try {
      resp = await fetch('/api/ocr', { method: 'POST', body: fd, signal: controller.signal });
    } catch (err) {
      onError?.(err?.message || String(err));
      onClose?.();
      return;
    }
    if (!resp.ok || !resp.body) {
      const text = await resp.text().catch(() => '');
      onError?.(`HTTP ${resp.status}: ${text.slice(0, 300)}`);
      onClose?.();
      return;
    }
    onOpen?.(resp.headers.get('X-Job-Id'));

    const reader = resp.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n\n')) !== -1) {
          const frame = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          const line = frame.split('\n').find((l) => l.startsWith('data: '));
          if (!line) continue;
          const payload = line.slice(6).trim();
          if (!payload) continue;
          let evt;
          try { evt = JSON.parse(payload); } catch { continue; }
          switch (evt.type) {
            case 'chunk': onChunk?.(evt.text); break;
            case 'image': onImage?.(evt); break;
            case 'done':  onDone?.(evt); break;
            case 'error': onError?.(evt.message); break;
          }
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') onError?.(err?.message || String(err));
    } finally {
      onClose?.();
    }
  })();

  return controller;
}
