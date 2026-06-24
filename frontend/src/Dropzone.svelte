<script>
  let { onfile, file = $bindable(null), disabled = false } = $props();

  let over = $state(false);
  let inputEl;
  let previewUrl = $derived(file ? URL.createObjectURL(file) : null);

  $effect(() => {
    return () => { if (previewUrl) URL.revokeObjectURL(previewUrl); };
  });

  function pick(files) {
    const f = files?.[0];
    if (!f) return;
    onfile?.(f);
  }

  function onDrop(e) {
    e.preventDefault();
    over = false;
    if (disabled) return;
    pick(e.dataTransfer?.files);
  }
  function onDragOver(e) {
    e.preventDefault();
    if (!disabled) over = true;
  }
  function onDragLeave() { over = false; }
  function onChange(e) { pick(e.target.files); e.target.value = ''; }
  function onPaste(e) {
    if (disabled) return;
    const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith('image/'));
    if (item) {
      const f = item.getAsFile();
      if (f) { e.preventDefault(); onfile?.(f); }
    }
  }
</script>

<svelte:window onpaste={onPaste} />

<div
  class="dropzone"
  class:over
  role="button"
  tabindex="0"
  aria-label="Drop or paste an image"
  ondragover={onDragOver}
  ondragleave={onDragLeave}
  ondrop={onDrop}
  onclick={() => inputEl?.click()}
  onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') inputEl?.click(); }}
>
  {#if file}
    <div class="preview">
      <img src={previewUrl} alt="" />
    </div>
    <p class="meta">{file.name} · {(file.size / 1024).toFixed(1)} KB</p>
  {:else}
    <p><strong>Drop an image</strong> · paste · or click to choose</p>
    <p class="hint">PNG, JPEG, or WebP</p>
  {/if}
  <input
    bind:this={inputEl}
    type="file"
    accept="image/png,image/jpeg,image/webp"
    onchange={onChange}
    hidden
  />
</div>
