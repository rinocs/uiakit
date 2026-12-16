<script lang="ts">
  import { onMount, type Snippet } from 'svelte';

  let { label, code = false, children }: { label: string; code?: boolean; children: Snippet } = $props();
  let region: HTMLDivElement;
  let scrollable = $state(false);

  onMount(() => {
    const measure = () => {
      scrollable = region.scrollWidth > region.clientWidth || region.scrollHeight > region.clientHeight;
    };
    const observer = new ResizeObserver(measure);
    observer.observe(region);
    if (region.firstElementChild) observer.observe(region.firstElementChild);
    measure();
    return () => observer.disconnect();
  });
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex (An overflowing region needs a keyboard scroll target.) -->
<div class="overflow-region" class:code role="region" aria-label={label} tabindex={scrollable ? 0 : undefined} bind:this={region}>
  {@render children()}
</div>
