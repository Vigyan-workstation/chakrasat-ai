<script lang="ts">
  export let size = 24;
  export let className = '';
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 64 64"
  fill="none"
  class={className}
  xmlns="http://www.w3.org/2000/svg"
>
  <circle cx="32" cy="32" r="26" stroke="#22d3ee" stroke-opacity="0.3" stroke-width="1.5" stroke-dasharray="4 3" />
  <circle cx="32" cy="32" r="17" stroke="#22d3ee" stroke-width="2.5" />
  <!-- Chakra Spokes -->
  <path d="M32 6L35 13L32 15L29 13Z" fill="#67e8f9" />
  <path d="M32 58L35 51L32 49L29 51Z" fill="#67e8f9" />
  <path d="M6 32L13 29L15 32L13 35Z" fill="#67e8f9" />
  <path d="M58 32L51 29L49 32L51 35Z" fill="#67e8f9" />
  <!-- Tilted Orbit -->
  <ellipse cx="32" cy="32" rx="28" ry="9" transform="rotate(-26 32 32)" stroke="#fbbf24" stroke-width="2" />
  <circle cx="53" cy="22" r="3" fill="#fbbf24" />
  <!-- Core -->
  <circle cx="32" cy="32" r="8.5" fill="#082f49" stroke="#67e8f9" stroke-width="1.8" />
  <circle cx="32" cy="32" r="2.2" fill="#67e8f9" />
</svg>
