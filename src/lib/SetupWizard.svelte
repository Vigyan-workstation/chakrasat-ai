<script lang="ts">
  import { createEventDispatcher } from 'svelte';
  import { invoke } from '@tauri-apps/api/core';
  import { CheckCircle2, Cpu, Download, Loader2, Sparkle, X } from 'lucide-svelte';

  export let open = false;
  export let envStatus: {
    venv_ready?: boolean;
    uv_available?: boolean;
    llama_server_available?: boolean;
    missing_modules?: string[];
    python_version?: string;
    data_dir?: string;
  } | null = null;

  const dispatch = createEventDispatcher();
  let bootstrapping = false;
  let setupMsg = '';
  let setupError = '';

  async function runBootstrap() {
    bootstrapping = true;
    setupError = '';
    setupMsg = 'Initializing isolated Python spatial environment...';
    try {
      const raw: string = await invoke('bootstrap_python_env');
      const res = JSON.parse(raw);
      if (res.status === 'ok') {
        setupMsg = res.message || 'Spatial core ready.';
        dispatch('ready');
      } else {
        setupError = res.error || 'Setup failed.';
      }
    } catch (e) {
      setupError = String(e);
    } finally {
      bootstrapping = false;
    }
  }
</script>

{#if open}
  <div class="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="w-full max-w-lg rounded-xl bg-zinc-950 border border-zinc-800 shadow-2xl overflow-hidden">
      <div class="px-5 py-4 border-b border-zinc-800/80 flex items-center justify-between">
        <div class="flex items-center gap-2.5">
          <Cpu class="w-4 h-4 text-zinc-300" />
          <div>
            <h2 class="text-sm font-semibold tracking-tight text-white">Workstation Setup</h2>
            <p class="text-[11px] text-zinc-400 font-mono">First-run spatial core & local AI check</p>
          </div>
        </div>
        <button
          on:click={() => dispatch('close')}
          class="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-900 transition"
          title="Skip for now"
        >
          <X class="w-4 h-4" />
        </button>
      </div>

      <div class="p-5 space-y-3 text-xs">
        <div class="p-3 rounded-lg bg-zinc-900/70 border border-zinc-800/80 flex items-center justify-between">
          <div>
            <div class="font-medium text-zinc-100">3D Solar System & Live Feeds</div>
            <div class="text-[11px] text-zinc-400">Orrery, MapLibre GL, and orbital telemetry</div>
          </div>
          <span class="px-2 py-0.5 rounded font-mono text-[10px] bg-white text-zinc-950 font-semibold">READY</span>
        </div>

        <div class="p-3 rounded-lg bg-zinc-900/70 border border-zinc-800/80 flex items-center justify-between gap-3">
          <div>
            <div class="font-medium text-zinc-100">Python Spatial Core</div>
            <div class="text-[11px] text-zinc-400 font-mono">
              {#if envStatus?.venv_ready}
                Python {envStatus.python_version} · All modules active
              {:else}
                Missing: {(envStatus?.missing_modules || []).slice(0, 4).join(', ') || 'venv'}
              {/if}
            </div>
          </div>
          {#if envStatus?.venv_ready}
            <CheckCircle2 class="w-4 h-4 text-white shrink-0" />
          {:else}
            <button
              on:click={runBootstrap}
              disabled={bootstrapping}
              class="px-3 py-1.5 rounded-lg bg-white text-zinc-950 font-semibold text-[11px] hover:bg-zinc-200 disabled:opacity-50 flex items-center gap-1.5 shrink-0 transition"
            >
              {#if bootstrapping}
                <Loader2 class="w-3.5 h-3.5 animate-spin" /> Installing...
              {:else}
                <Download class="w-3.5 h-3.5" /> Initialize
              {/if}
            </button>
          {/if}
        </div>

        <div class="p-3 rounded-lg bg-zinc-900/70 border border-zinc-800/80 flex items-center justify-between">
          <div>
            <div class="font-medium text-zinc-100 flex items-center gap-1.5">
              <Sparkle class="w-3.5 h-3.5 text-zinc-300" /> Local AI (`llama.cpp` + Gemma 4)
            </div>
            <div class="text-[11px] text-zinc-400 font-mono">
              {envStatus?.llama_server_available ? 'Bundled zero-install llama-server ready · Manage models in Vault' : 'Optional · Manage models in Vault'}
            </div>
          </div>
          <span class="px-2 py-0.5 rounded font-mono text-[10px] border border-zinc-700 text-zinc-300">
            {envStatus?.llama_server_available ? 'BUNDLED' : 'OPTIONAL'}
          </span>
        </div>

        {#if setupMsg}
          <div class="p-2.5 rounded-lg bg-zinc-900 border border-zinc-700 text-[11px] font-mono text-zinc-200">
            {setupMsg}
          </div>
        {/if}
        {#if setupError}
          <div class="p-2.5 rounded-lg bg-red-950/50 border border-red-900/80 text-[11px] font-mono text-red-200">
            {setupError}
          </div>
        {/if}
      </div>

      <div class="px-5 py-3 border-t border-zinc-800/80 flex items-center justify-between bg-zinc-950">
        <span class="text-[10px] font-mono text-zinc-500 truncate max-w-[260px]">
          {envStatus?.data_dir || ''}
        </span>
        <button
          on:click={() => dispatch('close')}
          class="px-3.5 py-1.5 rounded-lg border border-zinc-700 hover:bg-zinc-900 text-xs font-medium text-zinc-200 transition"
        >
          {envStatus?.venv_ready ? 'Continue' : 'Skip for now'}
        </button>
      </div>
    </div>
  </div>
{/if}
