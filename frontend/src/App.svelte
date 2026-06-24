<script>
  import { onMount, onDestroy } from 'svelte';
  import Dropzone from './Dropzone.svelte';
  import Result from './Result.svelte';
  import { streamOcr } from './lib/stream.js';

  let file = $state(null);
  let markdown = $state('');
  let images = $state([]);
  let streaming = $state(false);
  let error = $state('');
  let jobId = $state('');
  let health = $state({ status: 'unknown', sglang_reachable: false, active_jobs: 0, max_concurrent_jobs: 0 });
  let controller = null;

  async function pollHealth() {
    try {
      const r = await fetch('/api/health');
      if (r.ok) health = await r.json();
    } catch (e) { /* ignore */ }
  }

  onMount(() => {
    pollHealth();
    const t = setInterval(pollHealth, 5000);
    return () => clearInterval(t);
  });

  onDestroy(() => controller?.abort());

  function reset() {
    markdown = '';
    images = [];
    error = '';
  }

  async function run() {
    if (!file || streaming) return;
    reset();
    streaming = true;
    controller = streamOcr(file, {
      onOpen: (jid) => { jobId = jid || ''; },
      onChunk: (t) => { markdown += t; },
      onImage: (e) => { images = [...images, e]; },
      onDone: () => { streaming = false; controller = null; },
      onError: (m) => { error = m; streaming = false; controller = null; },
      onClose: () => { streaming = false; controller = null; },
    });
  }

  function cancel() {
    controller?.abort();
    controller = null;
    streaming = false;
  }

  function clearFile() {
    file = null;
    reset();
  }
</script>

<main class="shell">
  <header class="bar">
    <h1>Unlimited-OCR</h1>
    <span class="status {health.status}" title="SGLang reachability">
      <span class="dot"></span>
      {health.sglang_reachable ? 'Model ready' : 'Model unreachable'}
      {#if health.max_concurrent_jobs}
        · {health.active_jobs}/{health.max_concurrent_jobs} jobs
      {/if}
    </span>
  </header>

  <Dropzone bind:file onfile={() => reset()} disabled={streaming} />

  <div class="row">
    <button class="primary" disabled={!file || streaming} onclick={run}>
      {streaming ? 'Processing…' : 'Run OCR'}
    </button>
    {#if streaming}
      <button onclick={cancel}>Cancel</button>
    {/if}
    {#if file && !streaming}
      <button onclick={clearFile}>Clear</button>
    {/if}
    <span class="spacer"></span>
    {#if jobId}<span class="placeholder">job {jobId}</span>{/if}
  </div>

  {#if error}
    <div class="error">{error}</div>
  {/if}

  <Result {markdown} {images} {streaming} />
</main>
