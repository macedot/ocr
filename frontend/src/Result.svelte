<script>
  import { renderMarkdown } from './lib/marked.js';

  let { markdown = '', images = [], streaming = false } = $props();

  let html = $derived(renderMarkdown(markdown));
  let charCount = $derived(markdown.length);
  let wordCount = $derived(markdown.trim() ? markdown.trim().split(/\s+/).length : 0);
  let copied = $state(false);
  let downloadHref = $derived(
    markdown ? URL.createObjectURL(new Blob([markdown], { type: 'text/markdown' })) : ''
  );
  $effect(() => {
    return () => { if (downloadHref) URL.revokeObjectURL(downloadHref); };
  });

  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
      copied = true;
      setTimeout(() => (copied = false), 1500);
    } catch (e) {
      console.error(e);
    }
  }
</script>

<section class="result" aria-label="OCR result">
  <header>
    <span>Result</span>
    <span class="spacer"></span>
    {#if streaming}<span class="placeholder">streaming…</span>{/if}
    <span class="placeholder">{wordCount} words · {charCount} chars</span>
    <button onclick={copy} disabled={!markdown}>{copied ? 'Copied' : 'Copy MD'}</button>
    <a class="linkbtn" href={downloadHref} download="result.md">
      <button disabled={!markdown}>Download .md</button>
    </a>
  </header>
  <div class="body markdown">
    {#if !markdown}
      <p class="placeholder">Extracted text and figures will appear here.</p>
    {:else}
      {@html html}
    {/if}
  </div>
  {#if images.length}
    <div class="body" style="border-top:1px solid var(--border)">
      <p class="placeholder" style="margin:0 0 .6rem">Extracted figures ({images.length})</p>
      <div class="gallery">
        {#each images as img (img.url)}
          <figure>
            <img src={img.url} alt={img.name} loading="lazy" />
            <figcaption>{img.name}</figcaption>
          </figure>
        {/each}
      </div>
    </div>
  {/if}
</section>

<style>
  .linkbtn { text-decoration: none; }
  .gallery {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 0.75rem;
  }
  figure { margin: 0; }
  figure img {
    width: 100%;
    height: auto;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--bg-soft);
  }
  figcaption {
    font-size: 0.78rem;
    color: var(--fg-muted);
    margin-top: 0.3rem;
    text-align: center;
    word-break: break-all;
  }
</style>
