<script lang="ts">
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import * as THREE from 'three';
  import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
  import * as Astronomy from 'astronomy-engine';
  import type { HardwareProfile } from './hardwareProfile';

  export let qualityProfile: HardwareProfile | null = null;
  const dispatch = createEventDispatcher();

  type MappedId = 'earth' | 'moon' | 'mars' | 'mercury' | 'venus' | 'ceres' | 'vesta' | 'europa' | 'ganymede' | 'io' | 'titan';

  interface BodyConfig {
    id: string;
    name: string;
    astroBody?: Astronomy.Body;
    parentId?: string;
    orbitScale: number;
    radius: number;
    color: number;
    mappedId?: MappedId;
    kind: 'LIVE TELEMETRY' | 'MISSION MOSAIC' | 'GAS GIANT' | 'ICE GIANT' | 'STAR';
    missionNote: string;
    moons?: Array<{ id: MappedId; label: string }>;
  }

  const BODIES: BodyConfig[] = [
    { id: 'sun', name: 'Sun', orbitScale: 0, radius: 3.4, color: 0xfbbf24, kind: 'STAR', missionNote: 'G2V Main-Sequence Star • Solar Center' },
    { id: 'mercury', name: 'Mercury', astroBody: Astronomy.Body.Mercury, orbitScale: 7.5, radius: 0.55, color: 0x94a3b8, mappedId: 'mercury', kind: 'MISSION MOSAIC', missionNote: 'MESSENGER MDIS Global Mosaic' },
    { id: 'venus', name: 'Venus', astroBody: Astronomy.Body.Venus, orbitScale: 11.0, radius: 0.92, color: 0xf59e0b, mappedId: 'venus', kind: 'MISSION MOSAIC', missionNote: 'Magellan SAR Radar Surface' },
    { id: 'earth', name: 'Earth', astroBody: Astronomy.Body.Earth, orbitScale: 15.2, radius: 1.0, color: 0x38bdf8, mappedId: 'earth', kind: 'LIVE TELEMETRY', missionNote: 'Esri Imagery + Live STAC / ADS-B / Quakes / Aurora' },
    { id: 'moon', name: 'Moon', parentId: 'earth', orbitScale: 2.1, radius: 0.34, color: 0xe2e8f0, mappedId: 'moon', kind: 'MISSION MOSAIC', missionNote: 'NASA LRO/LOLA Global Mosaic' },
    { id: 'mars', name: 'Mars', astroBody: Astronomy.Body.Mars, orbitScale: 19.8, radius: 0.72, color: 0xf97316, mappedId: 'mars', kind: 'MISSION MOSAIC', missionNote: 'Viking / MOLA Global Mosaic' },
    { id: 'ceres', name: 'Ceres (Belt)', orbitScale: 24.5, radius: 0.36, color: 0xcbd5e1, mappedId: 'ceres', kind: 'MISSION MOSAIC', missionNote: 'Dawn Framing Camera Mosaic' },
    { id: 'vesta', name: 'Vesta (Belt)', orbitScale: 26.2, radius: 0.30, color: 0xa1a1aa, mappedId: 'vesta', kind: 'MISSION MOSAIC', missionNote: 'Dawn HAMO Global Mosaic' },
    { id: 'jupiter', name: 'Jupiter', astroBody: Astronomy.Body.Jupiter, orbitScale: 32.0, radius: 2.25, color: 0xfdba74, kind: 'GAS GIANT', missionNote: 'Gas Giant • Click moons below to inspect surfaces', moons: [{ id: 'io', label: 'Io' }, { id: 'europa', label: 'Europa' }, { id: 'ganymede', label: 'Ganymede' }] },
    { id: 'io', name: 'Io', parentId: 'jupiter', orbitScale: 3.1, radius: 0.28, color: 0xfacc15, mappedId: 'io', kind: 'MISSION MOSAIC', missionNote: 'Galileo/Voyager Volcanic Surface' },
    { id: 'europa', name: 'Europa', parentId: 'jupiter', orbitScale: 4.0, radius: 0.27, color: 0x7dd3fc, mappedId: 'europa', kind: 'MISSION MOSAIC', missionNote: 'Galileo/Voyager Icy Crust' },
    { id: 'ganymede', name: 'Ganymede', parentId: 'jupiter', orbitScale: 5.0, radius: 0.34, color: 0xcbd5e1, mappedId: 'ganymede', kind: 'MISSION MOSAIC', missionNote: 'Galileo/Voyager Largest Moon' },
    { id: 'saturn', name: 'Saturn', astroBody: Astronomy.Body.Saturn, orbitScale: 42.5, radius: 1.9, color: 0xfde68a, kind: 'GAS GIANT', missionNote: 'Ringed Gas Giant • Click Titan to explore surface', moons: [{ id: 'titan', label: 'Titan' }] },
    { id: 'titan', name: 'Titan', parentId: 'saturn', orbitScale: 4.1, radius: 0.36, color: 0xd97706, mappedId: 'titan', kind: 'MISSION MOSAIC', missionNote: 'Cassini Radar / ISS Surface' },
    { id: 'uranus', name: 'Uranus', astroBody: Astronomy.Body.Uranus, orbitScale: 51.5, radius: 1.35, color: 0x67e8f9, kind: 'ICE GIANT', missionNote: 'Ice Giant • No Solid Surface' },
    { id: 'neptune', name: 'Neptune', astroBody: Astronomy.Body.Neptune, orbitScale: 59.0, radius: 1.32, color: 0x3b82f6, kind: 'ICE GIANT', missionNote: 'Ice Giant • No Solid Surface' },
  ];

  let container: HTMLDivElement;
  let renderer: THREE.WebGLRenderer;
  let scene: THREE.Scene;
  let camera: THREE.PerspectiveCamera;
  let controls: OrbitControls;
  let animId = 0;

  let simSpeedDaysPerSec = 0; // 0 = Real-time live UTC
  let simTimeMs = Date.now();
  let lastFrameTs = performance.now();

  let hoveredInfo: {
    name: string;
    kind: string;
    helioAu: string;
    earthAu: string;
    lightTime: string;
    missionNote: string;
    mappedId?: MappedId;
  } | null = null;

  let selectedGiant: BodyConfig | null = null;

  const meshes = new Map<string, THREE.Mesh>();
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();

  function getHelioAngle(body: BodyConfig, date: Date): { angle: number; realAu: number } {
    if (body.astroBody) {
      const v = Astronomy.HelioVector(body.astroBody, date);
      return { angle: Math.atan2(v.y, v.x), realAu: Math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z) };
    }
    if (body.id === 'ceres') {
      const days = (date.getTime() / 86400000) - 20000;
      return { angle: (days / 1681.6) * Math.PI * 2 + 1.1, realAu: 2.77 };
    }
    if (body.id === 'vesta') {
      const days = (date.getTime() / 86400000) - 20000;
      return { angle: (days / 1325.7) * Math.PI * 2 + 3.4, realAu: 2.36 };
    }
    return { angle: 0, realAu: 0 };
  }

  function computeTelemetry(body: BodyConfig, date: Date) {
    if (body.id === 'sun') {
      const e = Astronomy.HelioVector(Astronomy.Body.Earth, date);
      const eAu = Math.sqrt(e.x * e.x + e.y * e.y + e.z * e.z);
      return { helioAu: '0.000 AU', earthAu: `${eAu.toFixed(4)} AU`, lightTime: `${((eAu * 499.0) / 60).toFixed(2)} min` };
    }
    if (body.id === 'moon') {
      const m = Astronomy.GeoVector(Astronomy.Body.Moon, date, false);
      const mKm = Math.sqrt(m.x * m.x + m.y * m.y + m.z * m.z) * 149597870.7;
      return { helioAu: '1.000 AU', earthAu: `${Math.round(mKm).toLocaleString()} km`, lightTime: '1.28 sec' };
    }
    const targetAstro = body.parentId
      ? BODIES.find((b) => b.id === body.parentId)?.astroBody
      : body.astroBody;
    if (targetAstro) {
      const h = Astronomy.HelioVector(targetAstro, date);
      const e = Astronomy.HelioVector(Astronomy.Body.Earth, date);
      const hAu = Math.sqrt(h.x * h.x + h.y * h.y + h.z * h.z);
      const dx = h.x - e.x, dy = h.y - e.y, dz = h.z - e.z;
      const eAu = targetAstro === Astronomy.Body.Earth ? 0 : Math.sqrt(dx * dx + dy * dy + dz * dz);
      const ltSec = eAu * 499.00478;
      return {
        helioAu: `${hAu.toFixed(3)} AU`,
        earthAu: targetAstro === Astronomy.Body.Earth ? '0.000 AU' : `${eAu.toFixed(3)} AU`,
        lightTime: ltSec < 120 ? `${ltSec.toFixed(1)} sec` : `${(ltSec / 60).toFixed(1)} min`,
      };
    }
    const beltAu = body.id === 'ceres' ? 2.77 : 2.36;
    return { helioAu: `${beltAu} AU`, earthAu: `~${(beltAu - 1).toFixed(2)} AU`, lightTime: '~14.7 min' };
  }

  function updatePositions(date: Date) {
    const parentPos = new Map<string, THREE.Vector3>();
    for (const b of BODIES) {
      if (b.parentId) continue;
      const mesh = meshes.get(b.id);
      if (!mesh) continue;
      if (b.orbitScale === 0) {
        mesh.position.set(0, 0, 0);
        parentPos.set(b.id, mesh.position.clone());
        continue;
      }
      const { angle } = getHelioAngle(b, date);
      const x = Math.cos(angle) * b.orbitScale;
      const z = -Math.sin(angle) * b.orbitScale;
      mesh.position.set(x, 0, z);
      parentPos.set(b.id, mesh.position.clone());
    }

    const days = date.getTime() / 86400000;
    for (const b of BODIES) {
      if (!b.parentId) continue;
      const mesh = meshes.get(b.id);
      const p = parentPos.get(b.parentId);
      if (!mesh || !p) continue;
      const period = b.id === 'moon' ? 27.3 : b.id === 'io' ? 1.77 : b.id === 'europa' ? 3.55 : b.id === 'ganymede' ? 7.15 : 15.95;
      const ang = (days / period) * Math.PI * 2;
      mesh.position.set(p.x + Math.cos(ang) * b.orbitScale, 0, p.z - Math.sin(ang) * b.orbitScale);
    }
  }

  onMount(() => {
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x020617);

    camera = new THREE.PerspectiveCamera(48, container.clientWidth / container.clientHeight, 0.1, 1000);
    camera.position.set(0, 34, 54);

    const dpr = qualityProfile ? qualityProfile.dpr : Math.min(window.devicePixelRatio, 2);
    const antialias = qualityProfile ? qualityProfile.antialias : true;
    renderer = new THREE.WebGLRenderer({ antialias, powerPreference: qualityProfile?.tier === 'eco' ? 'low-power' : 'high-performance' });
    renderer.setPixelRatio(dpr);
    renderer.setSize(container.clientWidth, container.clientHeight);
    container.appendChild(renderer.domElement);

    controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    controls.minDistance = 8;
    controls.maxDistance = 140;

    scene.add(new THREE.AmbientLight(0x475569, 1.3));
    const sunLight = new THREE.PointLight(0xfffbeb, 3.2, 250, 0.2);
    scene.add(sunLight);

    // Starfield
    const starCount = qualityProfile ? qualityProfile.starCount : 1800;
    const starGeo = new THREE.BufferGeometry();
    const starPts = new Float32Array(starCount * 3);
    for (let i = 0; i < starPts.length; i++) starPts[i] = (Math.random() - 0.5) * 420;
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPts, 3));
    scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0xe2e8f0, size: 0.45, transparent: true, opacity: 0.7 })));

    // Main Asteroid Belt (between Mars & Jupiter)
    const beltGeo = new THREE.BufferGeometry();
    const beltPts = new Float32Array(900 * 3);
    for (let i = 0; i < 900; i++) {
      const r = 23.0 + Math.random() * 4.5;
      const a = Math.random() * Math.PI * 2;
      beltPts[i * 3] = Math.cos(a) * r;
      beltPts[i * 3 + 1] = (Math.random() - 0.5) * 0.8;
      beltPts[i * 3 + 2] = Math.sin(a) * r;
    }
    beltGeo.setAttribute('position', new THREE.BufferAttribute(beltPts, 3));
    scene.add(new THREE.Points(beltGeo, new THREE.PointsMaterial({ color: 0x94a3b8, size: 0.16, transparent: true, opacity: 0.55 })));

    // Planets & Orbital Rings
    for (const b of BODIES) {
      const geo = new THREE.SphereGeometry(b.radius, 32, 24);
      const mat = b.id === 'sun'
        ? new THREE.MeshBasicMaterial({ color: b.color })
        : new THREE.MeshStandardMaterial({ color: b.color, roughness: 0.65, metalness: 0.1 });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.userData = { body: b };
      scene.add(mesh);
      meshes.set(b.id, mesh);

      if (b.id === 'saturn') {
        const ringGeo = new THREE.RingGeometry(b.radius * 1.35, b.radius * 2.25, 48);
        const ringMat = new THREE.MeshBasicMaterial({ color: 0xfcd34d, side: THREE.DoubleSide, transparent: true, opacity: 0.55 });
        const ring = new THREE.Mesh(ringGeo, ringMat);
        ring.rotation.x = Math.PI / 2.4;
        mesh.add(ring);
      }

      if (!b.parentId && b.orbitScale > 0) {
        const pts: THREE.Vector3[] = [];
        for (let i = 0; i <= 96; i++) {
          const t = (i / 96) * Math.PI * 2;
          pts.push(new THREE.Vector3(Math.cos(t) * b.orbitScale, 0, Math.sin(t) * b.orbitScale));
        }
        const orbitLine = new THREE.LineLoop(
          new THREE.BufferGeometry().setFromPoints(pts),
          new THREE.LineBasicMaterial({ color: b.id === 'earth' ? 0x0ea5e9 : 0x334155, transparent: true, opacity: b.id === 'earth' ? 0.55 : 0.4 })
        );
        scene.add(orbitLine);
      }
    }

    const onResize = () => {
      if (!container || !renderer) return;
      camera.aspect = container.clientWidth / container.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(container.clientWidth, container.clientHeight);
    };
    window.addEventListener('resize', onResize);

    const onMove = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(Array.from(meshes.values()), false);
      if (hits.length) {
        const b: BodyConfig = hits[0].object.userData.body;
        const tel = computeTelemetry(b, new Date(simTimeMs));
        hoveredInfo = { name: b.name, kind: b.kind, ...tel, missionNote: b.missionNote, mappedId: b.mappedId };
        renderer.domElement.style.cursor = 'pointer';
      } else {
        hoveredInfo = null;
        renderer.domElement.style.cursor = '';
      }
    };

    const onClick = () => {
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(Array.from(meshes.values()), false);
      if (!hits.length) return;
      const b: BodyConfig = hits[0].object.userData.body;
      if (b.mappedId) {
        dispatch('selectBody', { planet: b.mappedId });
      } else {
        selectedGiant = b;
      }
    };

    renderer.domElement.addEventListener('pointermove', onMove);
    renderer.domElement.addEventListener('click', onClick);

    let lastRenderTs = 0;
    const animate = (now: number) => {
      animId = requestAnimationFrame(animate);
      if (document.hidden) return;
      const targetFps = qualityProfile ? qualityProfile.targetFps : 60;
      const minInterval = 1000 / Math.max(15, targetFps);
      if (targetFps < 60 && now - lastRenderTs < minInterval) return;
      lastRenderTs = now;
      const dt = (now - lastFrameTs) / 1000;
      lastFrameTs = now;
      simTimeMs = simSpeedDaysPerSec === 0 ? Date.now() : simTimeMs + dt * simSpeedDaysPerSec * 86400000;
      updatePositions(new Date(simTimeMs));
      controls.update();
      renderer.render(scene, camera);
    };
    animId = requestAnimationFrame(animate);

    return () => {
      window.removeEventListener('resize', onResize);
      renderer.domElement.removeEventListener('pointermove', onMove);
      renderer.domElement.removeEventListener('click', onClick);
    };
  });

  onDestroy(() => {
    if (animId) cancelAnimationFrame(animId);
    controls?.dispose();
    renderer?.dispose();
  });
</script>

<div class="relative w-full h-full bg-[#020617] overflow-hidden">
  <div bind:this={container} class="w-full h-full"></div>

  <!-- HOVER EPHEMERIS HUD -->
  {#if hoveredInfo}
    <div class="absolute top-16 right-4 z-20 w-72 rounded-xl bg-zinc-950/95 border border-white/15 p-3.5 shadow-2xl pointer-events-none space-y-1.5 font-mono">
      <div class="flex items-center justify-between">
        <span class="text-sm font-semibold text-white">{hoveredInfo.name}</span>
        <span class="px-2 py-0.5 rounded text-[9px] bg-white/10 text-zinc-200">
          {hoveredInfo.kind}
        </span>
      </div>
      <div class="text-[10px] text-zinc-400">{hoveredInfo.missionNote}</div>
      <div class="grid grid-cols-3 gap-1 pt-1.5 border-t border-white/10 text-[10px]">
        <div><span class="text-zinc-500 block">HELIO</span><span class="text-zinc-200">{hoveredInfo.helioAu}</span></div>
        <div><span class="text-zinc-500 block">EARTH</span><span class="text-white">{hoveredInfo.earthAu}</span></div>
        <div><span class="text-zinc-500 block">LIGHT</span><span class="text-zinc-300">{hoveredInfo.lightTime}</span></div>
      </div>
      {#if hoveredInfo.mappedId}
        <div class="text-[9px] text-white pt-1">Click to enter surface globe →</div>
      {/if}
    </div>
  {/if}

  <!-- GAS / ICE GIANT DOSSIER CARD -->
  {#if selectedGiant}
    <div class="absolute bottom-14 right-4 z-20 w-72 rounded-xl bg-zinc-950/95 border border-white/15 p-3.5 shadow-2xl space-y-2 font-mono">
      <div class="flex items-center justify-between">
        <span class="text-xs font-semibold text-white">{selectedGiant.name} ({selectedGiant.kind})</span>
        <button on:click={() => (selectedGiant = null)} class="text-zinc-400 hover:text-white text-xs">✕</button>
      </div>
      <div class="text-[10px] text-zinc-400">{selectedGiant.missionNote}</div>
      <button
        on:click={() => dispatch('enhanceBody', { planet: selectedGiant!.id })}
        class="w-full px-2.5 py-1.5 rounded-lg bg-white hover:bg-zinc-200 text-zinc-950 font-semibold text-[10px] transition"
      >
        Enhance {selectedGiant.name} Imagery (2x)
      </button>
      {#if selectedGiant.moons?.length}
        <div class="flex flex-wrap gap-1.5 pt-1">
          {#each selectedGiant.moons as m}
            <button
              on:click={() => dispatch('selectBody', { planet: m.id })}
              class="px-2.5 py-1 rounded-full bg-white hover:bg-zinc-200 text-zinc-950 font-semibold text-[10px] transition"
            >
              Explore {m.label} →
            </button>
          {/each}
        </div>
      {/if}
    </div>
  {/if}

  <!-- REAL-TIME / TIME-WARP CONTROLS -->
  <div class="absolute bottom-3 left-1/2 -translate-x-1/2 z-20 rounded-full bg-zinc-950/95 border border-white/15 px-3 py-1 flex items-center gap-1.5 text-[10px] font-mono shadow-xl">
    <span class="text-zinc-400">EPHEMERIS</span>
    <button on:click={() => { simSpeedDaysPerSec = 0; simTimeMs = Date.now(); }} class="px-2.5 py-0.5 rounded-full transition {simSpeedDaysPerSec === 0 ? 'bg-white text-zinc-950 font-semibold' : 'text-zinc-400 hover:text-white'}">LIVE UTC</button>
    <button on:click={() => (simSpeedDaysPerSec = 2)} class="px-2 py-0.5 rounded-full transition {simSpeedDaysPerSec === 2 ? 'bg-white text-zinc-950 font-semibold' : 'text-zinc-400 hover:text-white'}">2d/s</button>
    <button on:click={() => (simSpeedDaysPerSec = 15)} class="px-2 py-0.5 rounded-full transition {simSpeedDaysPerSec === 15 ? 'bg-white text-zinc-950 font-semibold' : 'text-zinc-400 hover:text-white'}">15d/s</button>
  </div>
</div>
