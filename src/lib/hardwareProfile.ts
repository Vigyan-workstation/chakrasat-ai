import { invoke } from '@tauri-apps/api/core';

export type QualityMode = 'auto' | 'eco' | 'balanced' | 'ultra';
export type QualityTier = 'eco' | 'balanced' | 'ultra';

export interface HardwareProfile {
  mode: QualityMode;
  tier: QualityTier;
  dpr: number;
  antialias: boolean;
  targetFps: number;
  starCount: number;
  enableTerrain: boolean;
  maxSatellites: number;
  llamaCtx: number;
  llamaThreads: number;
  llamaGpuLayers: number | null;
  summary: string;
}

const STORAGE_KEY = 'chakrasat.qualityMode';

export function getSavedQualityMode(): QualityMode {
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    if (v === 'auto' || v === 'eco' || v === 'balanced' || v === 'ultra') return v;
  } catch {}
  return 'auto';
}

export function saveQualityMode(mode: QualityMode): void {
  try {
    localStorage.setItem(STORAGE_KEY, mode);
  } catch {}
}

function detectWebGLSoftwareRenderer(): { isSoftware: boolean; renderer: string } {
  try {
    const canvas = document.createElement('canvas');
    const gl = (canvas.getContext('webgl2') || canvas.getContext('webgl')) as WebGLRenderingContext | null;
    if (!gl) return { isSoftware: true, renderer: 'none' };
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const renderer = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '') : '';
    const lower = renderer.toLowerCase();
    const isSoftware =
      lower.includes('llvmpipe') ||
      lower.includes('swiftshader') ||
      lower.includes('software') ||
      lower.includes('microsoft basic render');
    return { isSoftware, renderer: renderer || 'WebGL' };
  } catch {
    return { isSoftware: false, renderer: 'WebGL' };
  }
}

export async function detectHardwareProfile(mode: QualityMode = getSavedQualityMode()): Promise<HardwareProfile> {
  let cpuCores = navigator.hardwareConcurrency || 4;
  try {
    const raw: string = await invoke('get_system_profile');
    const sys = JSON.parse(raw);
    if (typeof sys.cpu_cores === 'number' && sys.cpu_cores > 0) {
      cpuCores = sys.cpu_cores;
    }
  } catch {}

  const memGb = Number((navigator as any).deviceMemory || 8);
  const { isSoftware, renderer } = detectWebGLSoftwareRenderer();

  let tier: QualityTier;
  if (mode === 'auto') {
    if (isSoftware || cpuCores <= 2 || memGb <= 4) {
      tier = 'eco';
    } else if (cpuCores >= 8 && memGb >= 8 && !isSoftware) {
      tier = 'ultra';
    } else {
      tier = 'balanced';
    }
  } else {
    tier = mode;
  }

  const nativeDpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;

  if (tier === 'eco') {
    return {
      mode,
      tier,
      dpr: 1,
      antialias: false,
      targetFps: 30,
      starCount: 700,
      enableTerrain: false,
      maxSatellites: 150,
      llamaCtx: 1024,
      llamaThreads: Math.max(2, Math.min(4, cpuCores)),
      llamaGpuLayers: isSoftware ? 0 : null,
      summary: `${cpuCores}c · ${renderer.slice(0, 28)} · Eco 30fps`,
    };
  }

  if (tier === 'ultra') {
    return {
      mode,
      tier,
      dpr: Math.min(nativeDpr, 2),
      antialias: true,
      targetFps: 60,
      starCount: 1800,
      enableTerrain: true,
      maxSatellites: 2000,
      llamaCtx: 4096,
      llamaThreads: Math.max(4, Math.min(8, cpuCores - 1)),
      llamaGpuLayers: -1,
      summary: `${cpuCores}c · ${renderer.slice(0, 28)} · Ultra 60fps`,
    };
  }

  return {
    mode,
    tier,
    dpr: Math.min(nativeDpr, 1.5),
    antialias: true,
    targetFps: 60,
    starCount: 1200,
    enableTerrain: true,
    maxSatellites: 600,
    llamaCtx: 2048,
    llamaThreads: Math.max(2, Math.min(6, cpuCores - 1)),
    llamaGpuLayers: -1,
    summary: `${cpuCores}c · ${renderer.slice(0, 28)} · Balanced`,
  };
}
