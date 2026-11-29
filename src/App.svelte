<script lang="ts">
  import './app.css';
  import { onMount, onDestroy } from 'svelte';
  import { invoke } from '@tauri-apps/api/core';
  import SatelliteGlobe from './lib/SatelliteGlobe.svelte';
  import SolarSystemOrrery from './lib/SolarSystemOrrery.svelte';
  import ChakraLogo from './lib/ChakraLogo.svelte';
  import { buildGeoJsonCollection } from './lib/geoExport';
  import {
    Mountain,
    Orbit,
    Download,
    CheckCircle2,
    HardDrive,
    X,
    Send,
    ZoomIn,
    Globe,
    Flame,
    MapPin,
    Ruler,
    FileDown,
    Ship,
    ShieldAlert,
    Droplets,
    Radar,
    Scan,
    MessageSquare,
    ChevronLeft,
    ChevronRight,
    Plane,
    Activity,
    Sparkle,
    Radio,
    Search,
    Bookmark,
    Sun,
    Trash2,
  } from 'lucide-svelte';

  type PlanetId = 'earth' | 'moon' | 'mars' | 'mercury' | 'venus' | 'ceres' | 'vesta' | 'europa' | 'ganymede' | 'io' | 'titan';
  let globeRef: SatelliteGlobe;
  let activePlanet: PlanetId = 'earth';
  let orreryMode = false;
  let planetMenuOpen = false;
  let feedsMenuOpen = false;
  let feedsLoading = false;

  const PLANET_LIST: Array<{ id: PlanetId; label: string; tag: string }> = [
    { id: 'earth', label: 'Earth', tag: 'Esri + 3D' },
    { id: 'moon', label: 'Moon', tag: 'LRO/LOLA' },
    { id: 'mars', label: 'Mars', tag: 'Viking' },
    { id: 'mercury', label: 'Mercury', tag: 'MESSENGER' },
    { id: 'venus', label: 'Venus', tag: 'Magellan SAR' },
    { id: 'ceres', label: 'Ceres', tag: 'Dawn FC' },
    { id: 'vesta', label: 'Vesta', tag: 'Dawn HAMO' },
    { id: 'europa', label: 'Europa', tag: 'Galileo' },
    { id: 'ganymede', label: 'Ganymede', tag: 'Galileo' },
    { id: 'io', label: 'Io', tag: 'Volcanic' },
    { id: 'titan', label: 'Titan', tag: 'Cassini' },
  ];

  // Live Earth & Space Feeds
  let planesActive = false;
  let livePlanes: any[] = [];
  let planesTimer: ReturnType<typeof setInterval> | null = null;
  let quakesActive = false;
  let liveQuakes: any[] = [];
  let auroraActive = false;
  let liveAurora: any[] = [];
  let showTerminator = false;
  let eonetEvents: any[] = [];
  let satCategory: 'default' | 'stations' | 'weather' | 'gps' | 'starlink' = 'default';
  let asteroidsList: any[] = [];
  let showAsteroidsPanel = false;

  // Layer toggles
  let enableTerrain = true;
  let enableOrbits = true;
  let tleList: any[] = [];

  // Live Telemetry
  let cursorLat = '18.9700';
  let cursorLon = '72.8200';
  let centerLat = 18.97;
  let centerLon = 72.82;
  let currentZoom = '2.85';
  let statusError = '';

  // Recon Pin, Environment Dossier & Bookmarks
  let reconPin: { lat: number; lon: number; label: string; elevation_m?: number | null } | null = null;
  let pinEnv: { temp_c?: number; cloud_pct?: number; wind_kt?: number; solar_elevation_deg?: number; daylight?: boolean } | null = null;
  let bookmarks: Array<{ id: string; planet: string; lat: number; lon: number; zoom: number; label: string }> = [];

  // Spectral Detection Targets
  let detectedTargets: Array<{ lat: number; lon: number; label: string }> = [];
  let activeLens: 'vessels' | 'flood' | 'fire' | 'ml' | null = null;
  let scanMenuOpen = false;
  let lensLoading = false;

  // Multi-Point Measure Distance mode
  let measureActive = false;
  let measurePoints: Array<[number, number]> = [];
  let measuredKm: number | null = null;

  // Ctrl+K Global Search & Command Palette
  let searchOpen = false;
  let searchQuery = '';
  let searchInputRef: HTMLInputElement;
  let searchResults: Array<{ label: string; short?: string; lat: number; lon: number; planet: PlanetId; zoom?: number }> = [];
  let searchLoading = false;

  // Left-Side Interactive AI Chat Sidebar
  let chatOpen = true;
  let chatInput = '';
  let inputRef: HTMLInputElement;
  let ragLoading = false;
  let llamaRunning = false;
  let llamaStarting = false;
  let llamaModelName = '';
  let chatMessages: Array<{
    role: 'user' | 'assistant';
    text: string;
    coords?: string;
    aiStatus?: string;
    imageB64?: string | null;
  }> = [
    {
      role: 'assistant',
      text: 'ChakraSat Map Agent ready. Click any spot on 11 planetary bodies to ingest live telemetry, or press Ctrl+K to search anywhere!',
    },
  ];

  // Modals & Enhancer state
  let showVaultModal = false;
  let enhanceLoading = false;
  let enhancedActive = false;
  let enhanceStats = '';
  let discoverySegments: Array<{ label: string; pct: number }> = [];
  let vaultModels: any[] = [];
  let downloadingId: string | null = null;
  let downloadMessage = '';

  const PRESETS: Record<PlanetId, Array<{ id: string; label: string; lat: number; lon: number; zoom: number; color: string }>> = {
    earth: [
      { id: 'mumbai', label: 'Mumbai Coast', lat: 18.97, lon: 72.82, zoom: 11.5, color: '#22d3ee' },
      { id: 'himalayas', label: 'Mt. Everest (3D)', lat: 27.9881, lon: 86.925, zoom: 11.2, color: '#38bdf8' },
      { id: 'malacca', label: 'Singapore Strait', lat: 1.26, lon: 103.82, zoom: 12.5, color: '#06b6d4' },
    ],
    moon: [
      { id: 'chandrayaan', label: 'Shiv Shakti Point', lat: -69.37, lon: 32.32, zoom: 4.5, color: '#e2e8f0' },
      { id: 'apollo11', label: 'Apollo 11', lat: 0.67, lon: 23.47, zoom: 4.5, color: '#94a3b8' },
      { id: 'shackleton', label: 'Shackleton Crater', lat: -89.9, lon: 0.0, zoom: 4.5, color: '#cbd5e1' },
    ],
    mars: [
      { id: 'jezero', label: 'Jezero Crater', lat: 18.38, lon: 77.58, zoom: 4.5, color: '#f97316' },
      { id: 'gale', label: 'Gale Crater', lat: -4.58, lon: 137.44, zoom: 4.5, color: '#fb923c' },
      { id: 'olympus', label: 'Olympus Mons', lat: 18.65, lon: -133.8, zoom: 4.0, color: '#ef4444' },
    ],
    mercury: [{ id: 'caloris', label: 'Caloris Basin', lat: 30.5, lon: -170.2, zoom: 3.5, color: '#94a3b8' }],
    venus: [{ id: 'maxwell', label: 'Maxwell Montes', lat: 65.2, lon: 3.3, zoom: 3.5, color: '#fbbf24' }],
    ceres: [{ id: 'occator', label: 'Occator Crater', lat: 19.8, lon: -120.7, zoom: 3.5, color: '#cbd5e1' }],
    vesta: [{ id: 'rheasilvia', label: 'Rheasilvia Basin', lat: -75.0, lon: -59.0, zoom: 3.2, color: '#a1a1aa' }],
    europa: [{ id: 'conamara', label: 'Conamara Chaos', lat: 9.7, lon: -87.3, zoom: 3.5, color: '#7dd3fc' }],
    ganymede: [{ id: 'galileo', label: 'Galileo Regio', lat: 47.0, lon: -129.0, zoom: 3.2, color: '#cbd5e1' }],
    io: [{ id: 'loki', label: 'Loki Patera', lat: 13.0, lon: -51.2, zoom: 3.5, color: '#facc15' }],
    titan: [{ id: 'kraken', label: 'Kraken Mare', lat: 68.0, lon: -50.0, zoom: 3.2, color: '#d97706' }],
  };

  $: globeMarkers = PRESETS[activePlanet] || [];

  function haversineKm(a: [number, number], b: [number, number]): number {
    const radii: Record<PlanetId, number> = {
      earth: 6371.0, moon: 1737.4, mars: 3389.5, mercury: 2439.7, venus: 6051.8,
      ceres: 469.7, vesta: 262.7, europa: 1560.8, ganymede: 2634.1, io: 1821.6, titan: 2574.7,
    };
    const R = radii[activePlanet] ?? 6371.0;
    const dLat = ((b[1] - a[1]) * Math.PI) / 180;
    const dLon = ((b[0] - a[0]) * Math.PI) / 180;
    const lat1 = (a[1] * Math.PI) / 180;
    const lat2 = (b[1] * Math.PI) / 180;
    const x = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
  }

  function clearOverlayAndScan() {
    detectedTargets = [];
    discoverySegments = [];
    activeLens = null;
    enhancedActive = false;
    enhanceStats = '';
    globeRef?.clearEnhancedOverlay();
  }

  function switchPlanet(p: PlanetId) {
    activePlanet = p;
    planetMenuOpen = false;
    measureActive = false;
    measurePoints = [];
    measuredKm = null;
    reconPin = null;
    pinEnv = null;
    clearOverlayAndScan();
    const first = PRESETS[p][0];
    setTimeout(() => {
      globeRef?.flyToTarget(first.lat, first.lon, p === 'earth' ? 2.85 : 2.3, 22);
    }, 150);
  }

  async function handleDropPin(e: CustomEvent<{ lat: number; lon: number; elevation_m?: number | null }>) {
    if (scanMenuOpen || feedsMenuOpen || planetMenuOpen) {
      scanMenuOpen = false; feedsMenuOpen = false; planetMenuOpen = false;
      return;
    }
    if (ragLoading) return;
    const pLat = Number(e.detail.lat.toFixed(5));
    const pLon = Number(e.detail.lon.toFixed(5));
    reconPin = { lat: pLat, lon: pLon, label: 'Ingesting...', elevation_m: e.detail.elevation_m ?? null };
    pinEnv = null;
    chatOpen = true;
    ragLoading = true;
    try {
      const raw: string = await invoke('run_map_rag', {
        lat: pLat, lon: pLon, planet: activePlanet, query: 'pin context', mode: 'gemma4-e2b', ingestOnly: true,
      });
      const res = JSON.parse(raw);
      reconPin = {
        lat: pLat,
        lon: pLon,
        label: res.place_name ? String(res.place_name).split(',')[0] : `${pLat.toFixed(2)}, ${pLon.toFixed(2)}`,
        elevation_m: e.detail.elevation_m ?? null,
      };
      if (res.pin_env && activePlanet === 'earth') pinEnv = res.pin_env;
      chatMessages = [
        ...chatMessages,
        { role: 'assistant', text: res.answer, coords: `${pLat.toFixed(4)}°, ${pLon.toFixed(4)}°`, aiStatus: res.ai_status, imageB64: res.sat_image_b64 || null },
      ];
    } catch (err) {
      reconPin = { lat: pLat, lon: pLon, label: 'Pinned Spot', elevation_m: e.detail.elevation_m ?? null };
      statusError = `Pin Ingestion Error: ${err}`;
    } finally {
      ragLoading = false;
    }
  }

  function handleMeasureClick(e: CustomEvent<{ lat: number; lon: number }>) {
    const pt: [number, number] = [e.detail.lon, e.detail.lat];
    measurePoints = [...measurePoints, pt];
    if (measurePoints.length >= 2) {
      let total = 0;
      for (let i = 1; i < measurePoints.length; i++) {
        total += haversineKm(measurePoints[i - 1], measurePoints[i]);
      }
      measuredKm = Number(total.toFixed(2));
    }
  }

  async function triggerEnhancer() {
    if (enhancedActive) {
      clearOverlayAndScan();
      return;
    }
    const cam = globeRef?.getCameraState() || { lat: centerLat, lon: centerLon, zoom: 12 };
    const tLat = reconPin ? reconPin.lat : cam.lat;
    const tLon = reconPin ? reconPin.lon : cam.lon;
    enhanceLoading = true;
    statusError = '';
    try {
      const raw: string = await invoke('enhance_tile', {
        lat: tLat, lon: tLon, zoom: Math.max(4, cam.zoom), planet: activePlanet, scale: 2,
      });
      const res = JSON.parse(raw);
      if (res.status === 'ok') {
        globeRef?.projectEnhancedOnGlobe(res.enhanced_b64, res.coordinates, '#22d3ee');
        enhancedActive = true;
        activeLens = null;
        enhanceStats = `Z${res.zoom} • ${res.enhanced_dims} • +${res.gain_pct}%`;
      } else {
        statusError = `Enhance failed: ${res.error}`;
      }
    } catch (err) {
      statusError = `Enhance failed: ${err}`;
    } finally {
      enhanceLoading = false;
    }
  }

  async function triggerMlDiscovery() {
    scanMenuOpen = false;
    if (activeLens === 'ml') { clearOverlayAndScan(); return; }
    const cam = globeRef?.getCameraState() || { lat: centerLat, lon: centerLon, zoom: 10 };
    const tLat = cam.lat;
    const tLon = cam.lon;
    lensLoading = true;
    statusError = '';
    try {
      const raw: string = await invoke('run_ml_discovery', {
        lat: tLat, lon: tLon, zoom: Math.max(4, cam.zoom), planet: activePlanet,
      });
      const res = JSON.parse(raw);
      if (res.status === 'ok') {
        globeRef?.projectEnhancedOnGlobe(res.overlay_b64, res.coordinates, '#a855f7');
        activeLens = 'ml';
        enhancedActive = false;
        discoverySegments = res.segments || [];
        detectedTargets = res.anomalies || [];
        enhanceStats = `ML K-MEANS Z${res.zoom} • ${res.anomaly_count} ANOMALIES`;
        chatMessages = [
          ...chatMessages,
          { role: 'assistant', text: `ML Discovery (Z${res.zoom}): ${res.anomaly_count} spatial anomalies found.`, coords: `${tLat.toFixed(3)}°, ${tLon.toFixed(3)}°` },
        ];
      } else {
        statusError = `ML Discovery failed: ${res.error}`;
      }
    } catch (err) {
      statusError = `ML Discovery failed: ${err}`;
    } finally {
      lensLoading = false;
    }
  }

  async function triggerSpectralLens(mode: 'vessels' | 'flood' | 'fire') {
    scanMenuOpen = false;
    if (activeLens === mode) { clearOverlayAndScan(); return; }
    const cam = globeRef?.getCameraState() || { lat: centerLat, lon: centerLon, zoom: 12 };
    const tLat = cam.lat;
    const tLon = cam.lon;
    const scanZoom = activePlanet === 'earth' ? Math.max(9, cam.zoom) : Math.max(4, cam.zoom);
    lensLoading = true;
    statusError = '';
    try {
      const raw: string = await invoke('run_spectral_scan', {
        lat: tLat, lon: tLon, zoom: scanZoom, planet: activePlanet, mode,
      });
      const res = JSON.parse(raw);
      if (res.status === 'ok') {
        const borderCol = mode === 'vessels' ? '#f43f5e' : mode === 'flood' ? '#06b6d4' : '#f97316';
        globeRef?.projectEnhancedOnGlobe(res.overlay_b64, res.coordinates, borderCol);
        activeLens = mode;
        enhancedActive = false;
        discoverySegments = [];
        detectedTargets = res.detections || [];
        enhanceStats = `${mode.toUpperCase()} Z${res.zoom} • ${res.detection_count} TARGETS`;
        chatMessages = [
          ...chatMessages,
          { role: 'assistant', text: `${res.summary} (${res.detection_count} targets marked).`, coords: `${tLat.toFixed(4)}°, ${tLon.toFixed(4)}°` },
        ];
      } else {
        statusError = `Scan failed: ${res.error}`;
      }
    } catch (err) {
      statusError = `Scan failed: ${err}`;
    } finally {
      lensLoading = false;
    }
  }

  async function executeAgentActions(actions: Array<any>) {
    if (!actions?.length) return;
    for (const act of actions) {
      if (act.type === 'switch_planet' && act.planet) {
        activePlanet = act.planet;
        clearOverlayAndScan();
        await new Promise((r) => setTimeout(r, 300));
      } else if (act.type === 'fly_to') {
        centerLat = act.lat; centerLon = act.lon;
        currentZoom = String(act.zoom || 8);
        globeRef?.flyToTarget(act.lat, act.lon, act.zoom || 8, 45);
        await new Promise((r) => setTimeout(r, 1750));
      } else if (act.type === 'drop_pin') {
        reconPin = { lat: act.lat, lon: act.lon, label: act.label || 'Agent Target' };
      } else if (act.type === 'enhance') {
        enhancedActive = false;
        await triggerEnhancer();
      } else if (act.type === 'spectral_scan' && act.mode) {
        activeLens = null;
        await triggerSpectralLens(act.mode);
      } else if (act.type === 'ml_discovery') {
        activeLens = null;
        await triggerMlDiscovery();
      }
    }
  }

  async function sendChat(customQuery?: string) {
    if (ragLoading) return;
    const q = (customQuery ?? chatInput).trim();
    if (!q) return;
    if (!customQuery) chatInput = '';

    const coordMatch = q.match(/^(-?\d+(\.\d+)?)\s*,\s*(-?\d+(\.\d+)?)$/);
    if (coordMatch) {
      const lat = parseFloat(coordMatch[1]);
      const lon = parseFloat(coordMatch[3]);
      reconPin = { lat, lon, label: 'Target' };
      globeRef?.flyToTarget(lat, lon, activePlanet === 'earth' ? 14.5 : 5.0, 45);
      chatMessages = [...chatMessages, { role: 'user', text: q }, { role: 'assistant', text: `Flew to ${lat}°, ${lon}° and dropped Recon Pin.` }];
      return;
    }

    const cam = globeRef?.getCameraState() || { lat: centerLat, lon: centerLon, zoom: 4 };
    const targetLat = reconPin ? reconPin.lat : cam.lat;
    const targetLon = reconPin ? reconPin.lon : cam.lon;

    chatMessages = [...chatMessages, { role: 'user', text: q, coords: `${targetLat.toFixed(3)}°, ${targetLon.toFixed(3)}°` }];
    ragLoading = true;
    statusError = '';

    try {
      const raw: string = await invoke('run_map_rag', {
        lat: targetLat, lon: targetLon, planet: activePlanet, query: q, mode: 'gemma4-e2b', ingestOnly: false,
      });
      const res = JSON.parse(raw);
      if (res.ai_status === 'live_llama_cpp') {
        llamaRunning = true;
        if (res.llama_model) llamaModelName = res.llama_model;
      }
      if (res.pin_env && activePlanet === 'earth') pinEnv = res.pin_env;
      chatMessages = [
        ...chatMessages,
        { role: 'assistant', text: res.answer, coords: `${targetLat.toFixed(3)}°, ${targetLon.toFixed(3)}°`, aiStatus: res.ai_status, imageB64: res.sat_image_b64 || null },
      ];
      if (res.actions?.length) await executeAgentActions(res.actions);
    } catch (err) {
      statusError = `Map Agent Error: ${err}`;
      chatMessages = [...chatMessages, { role: 'assistant', text: `Error: ${err}` }];
    } finally {
      ragLoading = false;
    }
  }

  async function refreshPlanes() {
    const cam = globeRef?.getCameraState() || { lat: centerLat, lon: centerLon, zoom: 6 };
    const raw: string = await invoke('fetch_live_feed', { feed: 'planes', lat: cam.lat, lon: cam.lon, extra: null });
    const res = JSON.parse(raw);
    if (res.status === 'ok') livePlanes = res.planes || [];
  }

  async function togglePlanes() {
    feedsMenuOpen = false;
    if (planesActive) {
      planesActive = false;
      livePlanes = [];
      if (planesTimer) { clearInterval(planesTimer); planesTimer = null; }
      return;
    }
    feedsLoading = true;
    try {
      await refreshPlanes();
      planesActive = true;
      planesTimer = setInterval(() => { if (planesActive) refreshPlanes().catch(() => {}); }, 25000);
    } catch (e) { statusError = `Planes Feed Error: ${e}`; } finally { feedsLoading = false; }
  }

  async function toggleQuakes() {
    feedsMenuOpen = false;
    if (quakesActive) { quakesActive = false; liveQuakes = []; return; }
    feedsLoading = true;
    try {
      const raw: string = await invoke('fetch_live_feed', { feed: 'earthquakes', lat: null, lon: null, extra: null });
      const res = JSON.parse(raw);
      if (res.status === 'ok') { liveQuakes = res.earthquakes || []; quakesActive = true; }
      else statusError = `Quakes Feed Error: ${res.error}`;
    } catch (e) { statusError = `Quakes Feed Error: ${e}`; } finally { feedsLoading = false; }
  }

  async function toggleAurora() {
    feedsMenuOpen = false;
    if (auroraActive) { auroraActive = false; liveAurora = []; return; }
    feedsLoading = true;
    try {
      const raw: string = await invoke('fetch_live_feed', { feed: 'aurora', lat: null, lon: null, extra: null });
      const res = JSON.parse(raw);
      if (res.status === 'ok') { liveAurora = res.aurora || []; auroraActive = true; }
      else statusError = `Aurora Feed Error: ${res.error}`;
    } catch (e) { statusError = `Aurora Feed Error: ${e}`; } finally { feedsLoading = false; }
  }

  async function toggleEonetDisasters() {
    feedsMenuOpen = false;
    if (eonetEvents.length) { eonetEvents = []; return; }
    feedsLoading = true;
    try {
      const raw: string = await invoke('fetch_live_feed', { feed: 'eonet', lat: null, lon: null, extra: 'wildfires,volcanoes,severeStorms,seaLakeIce' });
      const res = JSON.parse(raw);
      if (res.status === 'ok') eonetEvents = res.events || [];
      else statusError = `EONET Error: ${res.error}`;
    } catch (e) { statusError = `EONET Error: ${e}`; } finally { feedsLoading = false; }
  }

  async function loadAsteroids() {
    feedsMenuOpen = false;
    showAsteroidsPanel = !showAsteroidsPanel;
    if (!showAsteroidsPanel || asteroidsList.length) return;
    feedsLoading = true;
    try {
      const raw: string = await invoke('fetch_live_feed', { feed: 'asteroids', lat: null, lon: null, extra: null });
      const res = JSON.parse(raw);
      if (res.status === 'ok') asteroidsList = res.asteroids || [];
      else statusError = `Asteroids Feed Error: ${res.error}`;
    } catch (e) { statusError = `Asteroids Feed Error: ${e}`; } finally { feedsLoading = false; }
  }

  async function switchSatCategory(cat: 'default' | 'stations' | 'weather' | 'gps' | 'starlink') {
    satCategory = cat;
    feedsMenuOpen = false;
    enableOrbits = true;
    try {
      const rawTles: string = await invoke('fetch_live_tles', { category: cat });
      tleList = JSON.parse(rawTles).satellites || [];
    } catch (e) { statusError = `Satellites Error: ${e}`; }
  }

  async function refreshBookmarks() {
    try {
      const raw: string = await invoke('list_bookmarks');
      bookmarks = JSON.parse(raw).bookmarks || [];
    } catch {}
  }

  async function saveCurrentPin() {
    if (!reconPin) return;
    const cam = globeRef?.getCameraState() || { zoom: 12 };
    try {
      await invoke('save_bookmark', {
        planet: activePlanet, lat: reconPin.lat, lon: reconPin.lon, zoom: cam.zoom, label: reconPin.label, notes: '',
      });
      await refreshBookmarks();
    } catch (e) { statusError = `Bookmark Error: ${e}`; }
  }

  async function removeBookmark(id: string) {
    try {
      await invoke('delete_bookmark', { id });
      await refreshBookmarks();
    } catch {}
  }

  async function runGlobalSearch() {
    const q = searchQuery.trim();
    if (!q) { searchResults = []; return; }
    const coordMatch = q.match(/^(-?\d+(\.\d+)?)\s*,\s*(-?\d+(\.\d+)?)$/);
    if (coordMatch) {
      searchResults = [{ label: `Jump to ${q}`, lat: parseFloat(coordMatch[1]), lon: parseFloat(coordMatch[3]), planet: activePlanet, zoom: activePlanet === 'earth' ? 13 : 5 }];
      return;
    }
    const localHits: any[] = [];
    for (const [pid, items] of Object.entries(PRESETS)) {
      for (const it of items) {
        if (it.label.toLowerCase().includes(q.toLowerCase())) {
          localHits.push({ label: `${it.label} (${pid.toUpperCase()})`, lat: it.lat, lon: it.lon, planet: pid as PlanetId, zoom: it.zoom });
        }
      }
    }
    searchResults = localHits;
    if (q.length >= 3) {
      searchLoading = true;
      try {
        const raw: string = await invoke('fetch_live_feed', { feed: 'geocode', lat: null, lon: null, extra: q });
        const res = JSON.parse(raw);
        if (res.status === 'ok') {
          searchResults = [...localHits, ...(res.results || []).map((r: any) => ({ ...r, zoom: 12.5 }))];
        }
      } catch {} finally { searchLoading = false; }
    }
  }

  function jumpToSearchHit(hit: { label: string; short?: string; lat: number; lon: number; planet: PlanetId; zoom?: number }) {
    searchOpen = false;
    if (hit.planet !== activePlanet) activePlanet = hit.planet;
    const targetZoom = hit.zoom || (hit.planet === 'earth' ? 12.5 : 4.5);
    setTimeout(() => {
      globeRef?.flyToTarget(hit.lat, hit.lon, targetZoom, 35);
      reconPin = { lat: hit.lat, lon: hit.lon, label: hit.short || hit.label.split('(')[0].trim() };
    }, hit.planet !== activePlanet ? 200 : 10);
  }

  function exportGeoJson() {
    const fc = buildGeoJsonCollection({
      planet: activePlanet, reconPin, detectedTargets, eonetEvents, livePlanes, liveQuakes, measurePoints, bookmarks,
    });
    const blob = new Blob([JSON.stringify(fc, null, 2)], { type: 'application/geo+json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chakrasat-${activePlanet}.geojson`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function exportReport() {
    const body = chatMessages.map((m) => `### ${m.role.toUpperCase()}\n${m.text}`).join('\n\n');
    const targetsTxt = detectedTargets.map((t) => `- ${t.label}: ${t.lat}, ${t.lon}`).join('\n');
    const blob = new Blob([`# ChakraSat AI Mission Transcript\n\n${body}\n\n## Detected Targets\n${targetsTxt}`], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chakrasat-${activePlanet}-session.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function refreshVault() {
    try {
      const raw: string = await invoke('check_models_status');
      vaultModels = JSON.parse(raw).models || [];
    } catch (e) { downloadMessage = `Vault Error: ${e}`; }
  }

  async function triggerDownload(modelKey: string) {
    downloadingId = modelKey;
    downloadMessage = `Downloading ${modelKey} from Hugging Face...`;
    try {
      const raw: string = await invoke('download_hf_model', { modelKey });
      const res = JSON.parse(raw);
      downloadMessage = res.status === 'ok' ? res.message : `Error: ${res.error}`;
      await refreshVault();
    } catch (e) { downloadMessage = String(e); } finally { downloadingId = null; }
  }

  async function refreshLlamaStatus() {
    try {
      const raw: string = await invoke('check_llama_status');
      const res = JSON.parse(raw);
      llamaRunning = Boolean(res.running);
      llamaModelName = res.loaded_models?.[0] || res.available_ggufs?.[0]?.filename || '';
    } catch {}
  }

  async function bootLlamaServer() {
    llamaStarting = true;
    statusError = '';
    try {
      const raw: string = await invoke('start_llama_server', { modelPath: null });
      const res = JSON.parse(raw);
      if (res.status === 'ok') {
        llamaRunning = true;
        llamaModelName = res.started_model || res.loaded_models?.[0] || 'GGUF';
      } else {
        statusError = `llama.cpp Error: ${res.error}`;
      }
    } catch (e) { statusError = `llama.cpp Error: ${e}`; } finally { llamaStarting = false; }
  }

  async function stopLlama() {
    try {
      await invoke('stop_llama_server');
      llamaRunning = false;
    } catch (e) { statusError = `Stop llama.cpp Error: ${e}`; }
  }

  function handleKeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      searchOpen = !searchOpen;
      if (searchOpen) setTimeout(() => searchInputRef?.focus(), 40);
    } else if (e.key === 'Escape') {
      searchOpen = false;
      planetMenuOpen = false;
      feedsMenuOpen = false;
      scanMenuOpen = false;
    }
  }

  onMount(async () => {
    window.addEventListener('keydown', handleKeydown);
    refreshVault();
    refreshLlamaStatus();
    refreshBookmarks();
    try {
      const rawTles: string = await invoke('fetch_live_tles', { category: satCategory });
      tleList = JSON.parse(rawTles).satellites || [];
    } catch (e) { statusError = `TLE Error: ${e}`; }
  });

  onDestroy(() => {
    window.removeEventListener('keydown', handleKeydown);
    if (planesTimer) clearInterval(planesTimer);
  });
</script>

<div class="relative h-screen w-screen bg-[#020617] text-gray-100 overflow-hidden select-none">
  {#if orreryMode}
    <SolarSystemOrrery
      on:selectBody={(e) => {
        orreryMode = false;
        switchPlanet(e.detail.planet);
      }}
    />
  {:else}
    <SatelliteGlobe
      bind:this={globeRef}
      planet={activePlanet}
      markers={globeMarkers}
      {enableTerrain}
      {enableOrbits}
      {tleList}
      {livePlanes}
      {liveQuakes}
      {liveAurora}
      {eonetEvents}
      {bookmarks}
      {showTerminator}
      {reconPin}
      {measureActive}
      {measurePoints}
      {detectedTargets}
      on:dropPin={handleDropPin}
      on:measureClick={handleMeasureClick}
      on:telemetry={(e) => { cursorLat = e.detail.lat; cursorLon = e.detail.lon; currentZoom = e.detail.zoom; }}
      on:viewport={(e) => { centerLat = e.detail.lat; centerLon = e.detail.lon; }}
    />

    <!-- CENTER TARGET RETICLE -->
    <div class="absolute inset-0 pointer-events-none flex items-center justify-center z-10">
      <div class="w-10 h-10 border {enhancedActive ? 'border-cyan-400/80 shadow-[0_0_20px_rgba(34,211,238,0.5)]' : 'border-cyan-400/20'} rounded-full flex items-center justify-center transition">
        <div class="w-1.5 h-1.5 bg-cyan-400/60 rounded-full"></div>
      </div>
    </div>
  {/if}

  <!-- TOP TELEMETRY & CONTROLS BAR -->
  <header class="absolute top-3 left-3 right-3 h-11 rounded-full bg-gray-950/95 border border-white/10 px-4 flex items-center justify-between shadow-2xl z-20">
    <div class="flex items-center gap-2.5 shrink-0">
      <ChakraLogo size={24} className="drop-shadow-[0_0_8px_rgba(34,211,238,0.5)]" />
      <span class="text-xs font-bold tracking-[0.2em] uppercase text-white">ChakraSat</span>
      <span class="hidden lg:inline text-[10px] font-mono text-cyan-400/80 border-l border-white/15 pl-2.5">
        {cursorLat}°, {cursorLon}° • Z{currentZoom}
      </span>
      <button
        on:click={() => { searchOpen = true; setTimeout(() => searchInputRef?.focus(), 40); }}
        class="px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-[10px] font-mono text-gray-300 flex items-center gap-1.5 transition"
        title="Global Search & Bookmarks (Ctrl+K)"
      >
        <Search class="w-3 h-3 text-cyan-400" />
        <span class="hidden sm:inline">Search</span>
        <span class="text-[9px] text-gray-500">^K</span>
      </button>
    </div>

    <!-- UNIFIED SOLAR SYSTEM & PLANETARY SELECTOR -->
    <div class="flex items-center gap-1.5 shrink-0">
      <button
        on:click={() => { orreryMode = !orreryMode; planetMenuOpen = false; feedsMenuOpen = false; scanMenuOpen = false; }}
        class="px-3 py-1 rounded-full border text-[11px] font-mono flex items-center gap-1.5 transition whitespace-nowrap {orreryMode
          ? 'bg-amber-500/25 border-amber-400 text-amber-200'
          : 'bg-black/50 hover:bg-black/75 border-white/15 text-gray-300 hover:text-white'}"
        title="Unified 3D Solar System Orrery (Real-time Ephemerides)"
      >
        <Orbit class="w-3.5 h-3.5 text-amber-400" />
        <span>{orreryMode ? 'SURFACE GLOBE' : 'SOLAR SYSTEM'}</span>
      </button>

      {#if !orreryMode}
        <div class="relative">
          <button
            on:click={() => { planetMenuOpen = !planetMenuOpen; feedsMenuOpen = false; scanMenuOpen = false; }}
            class="px-3 py-1 rounded-full bg-black/60 hover:bg-black/80 border border-cyan-400/35 text-[11px] font-mono text-cyan-200 flex items-center gap-2 transition whitespace-nowrap"
          >
            <Globe class="w-3.5 h-3.5 text-cyan-400" />
            <span>{PLANET_LIST.find((p) => p.id === activePlanet)?.label || 'Earth'}</span>
            <span class="px-1.5 py-0.2 rounded text-[8px] {activePlanet === 'earth' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/10 text-gray-300'}">
              {activePlanet === 'earth' ? 'LIVE' : 'MOSAIC'}
            </span>
            <span class="text-[9px] text-gray-400">▾</span>
          </button>

          {#if planetMenuOpen}
            <div class="absolute left-1/2 -translate-x-1/2 mt-2 w-56 rounded-xl bg-gray-950/95 border border-white/15 p-1.5 shadow-2xl grid grid-cols-1 gap-0.5 text-[11px] font-mono z-40 max-h-80 overflow-y-auto">
              {#each PLANET_LIST as p}
                <button
                  on:click={() => switchPlanet(p.id)}
                  class="px-2.5 py-1.5 rounded-lg text-left flex items-center justify-between transition {activePlanet === p.id ? 'bg-cyan-500/25 text-cyan-200' : 'hover:bg-white/10 text-gray-300'}"
                >
                  <span>{p.label}</span>
                  <span class="text-[9px] text-gray-400">{p.tag}</span>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>

    <!-- TOP RIGHT ACTION PILLS -->
    <div class="flex items-center gap-1 text-[10px] font-mono shrink-0">
      {#if !orreryMode}
        <button
        on:click={triggerEnhancer}
        disabled={enhanceLoading}
        class="px-2.5 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {enhancedActive
          ? 'bg-indigo-500/35 border-indigo-400 text-indigo-100'
          : 'bg-indigo-500/15 hover:bg-indigo-500/30 border-indigo-400/40 text-indigo-200'}"
      >
        <ZoomIn class="w-3 h-3" /> {enhanceLoading ? '...' : enhancedActive ? 'ENHANCED ✕' : 'ENHANCE'}
      </button>

      <div class="relative">
        <button
          on:click={() => { scanMenuOpen = !scanMenuOpen; feedsMenuOpen = false; planetMenuOpen = false; }}
          disabled={lensLoading}
          class="px-2.5 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {activeLens
            ? 'bg-rose-500/30 border-rose-400 text-rose-100'
            : 'bg-black/40 border-white/15 text-gray-200 hover:text-white'}"
        >
          <Scan class="w-3 h-3 text-cyan-400" /> {lensLoading ? '...' : activeLens ? `SCAN:${activeLens.toUpperCase()}` : 'SCAN ▾'}
        </button>

        {#if scanMenuOpen}
          <div class="absolute right-0 mt-2 w-52 rounded-xl bg-gray-950/95 border border-white/15 p-1.5 shadow-2xl flex flex-col gap-1 text-[11px] font-mono z-40">
            <button on:click={triggerMlDiscovery} class="px-2.5 py-2 rounded-lg hover:bg-purple-500/20 text-left text-purple-200 flex items-center gap-2">
              <Radar class="w-3.5 h-3.5 text-purple-400" /> Auto ML Anomalies
            </button>
            <button on:click={() => triggerSpectralLens('fire')} class="px-2.5 py-2 rounded-lg hover:bg-orange-500/20 text-left text-orange-200 flex items-center gap-2">
              <Flame class="w-3.5 h-3.5 text-orange-400" /> {activePlanet === 'earth' ? 'Fire + NASA EONET' : 'Thermal / Albedo'}
            </button>
            {#if activePlanet === 'earth'}
              <button on:click={() => triggerSpectralLens('vessels')} class="px-2.5 py-2 rounded-lg hover:bg-rose-500/20 text-left text-rose-200 flex items-center gap-2">
                <Ship class="w-3.5 h-3.5 text-rose-400" /> Ocean Vessels
              </button>
              <button on:click={() => triggerSpectralLens('flood')} class="px-2.5 py-2 rounded-lg hover:bg-cyan-500/20 text-left text-cyan-200 flex items-center gap-2">
                <Droplets class="w-3.5 h-3.5 text-cyan-400" /> Water / Flood Extent
              </button>
            {/if}
            {#if activeLens || enhancedActive}
              <button on:click={() => { scanMenuOpen = false; clearOverlayAndScan(); }} class="px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-left text-gray-300 border-t border-white/10 mt-0.5">
                ✕ Clear Scan Overlay
              </button>
            {/if}
          </div>
        {/if}
      </div>

      {#if activePlanet === 'earth'}
        <button
          on:click={() => (enableTerrain = !enableTerrain)}
          class="px-2 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {enableTerrain
            ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-300'
            : 'bg-black/40 border-white/10 text-gray-400'}"
        >
          <Mountain class="w-3 h-3" /> 3D
        </button>
        <button
          on:click={() => (enableOrbits = !enableOrbits)}
          class="px-2 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {enableOrbits
            ? 'bg-cyan-500/20 border-cyan-400/40 text-cyan-300'
            : 'bg-black/40 border-white/10 text-gray-400'}"
        >
          <Orbit class="w-3 h-3" /> SAT
        </button>
      {/if}

      <button
        on:click={() => {
          measureActive = !measureActive;
          if (!measureActive) { measurePoints = []; measuredKm = null; }
        }}
        class="px-2 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {measureActive
          ? 'bg-sky-500/25 border-sky-400 text-sky-200'
          : 'bg-black/40 border-white/10 text-gray-400 hover:text-white'}"
      >
        <Ruler class="w-3 h-3" /> {measuredKm !== null ? `${measuredKm}km` : 'DIST'}
      </button>

      <div class="relative">
        <button
          on:click={() => { feedsMenuOpen = !feedsMenuOpen; scanMenuOpen = false; planetMenuOpen = false; }}
          disabled={feedsLoading}
          class="px-2 py-1 rounded-full border transition flex items-center gap-1 whitespace-nowrap {planesActive || quakesActive || auroraActive || showTerminator || eonetEvents.length || showAsteroidsPanel
            ? 'bg-emerald-500/25 border-emerald-400 text-emerald-100'
            : 'bg-black/40 border-white/15 text-gray-200 hover:text-white'}"
        >
          <Radio class="w-3 h-3 text-emerald-400" /> {feedsLoading ? '...' : 'LIVE ▾'}
        </button>

        {#if feedsMenuOpen}
          <div class="absolute right-0 mt-2 w-56 rounded-xl bg-gray-950/95 border border-white/15 p-1.5 shadow-2xl flex flex-col gap-1 text-[11px] font-mono z-40">
            {#if activePlanet === 'earth'}
              <button on:click={togglePlanes} class="px-2.5 py-1.5 rounded-lg hover:bg-yellow-500/20 text-left text-yellow-200 flex items-center justify-between">
                <span class="flex items-center gap-2"><Plane class="w-3.5 h-3.5 text-yellow-400" /> Live Planes (ADS-B)</span>
                {#if planesActive}<span class="text-[9px] text-emerald-400">ON</span>{/if}
              </button>
              <button on:click={toggleQuakes} class="px-2.5 py-1.5 rounded-lg hover:bg-rose-500/20 text-left text-rose-200 flex items-center justify-between">
                <span class="flex items-center gap-2"><Activity class="w-3.5 h-3.5 text-rose-400" /> USGS Earthquakes</span>
                {#if quakesActive}<span class="text-[9px] text-emerald-400">ON</span>{/if}
              </button>
              <button on:click={toggleAurora} class="px-2.5 py-1.5 rounded-lg hover:bg-emerald-500/20 text-left text-emerald-200 flex items-center justify-between">
                <span class="flex items-center gap-2"><Sparkle class="w-3.5 h-3.5 text-emerald-400" /> NOAA Aurora Oval</span>
                {#if auroraActive}<span class="text-[9px] text-emerald-400">ON</span>{/if}
              </button>
              <button on:click={() => { showTerminator = !showTerminator; feedsMenuOpen = false; }} class="px-2.5 py-1.5 rounded-lg hover:bg-indigo-500/20 text-left text-indigo-200 flex items-center justify-between">
                <span class="flex items-center gap-2"><Sun class="w-3.5 h-3.5 text-indigo-400" /> Solar Terminator</span>
                {#if showTerminator}<span class="text-[9px] text-emerald-400">ON</span>{/if}
              </button>
              <button on:click={toggleEonetDisasters} class="px-2.5 py-1.5 rounded-lg hover:bg-orange-500/20 text-left text-orange-200 flex items-center justify-between">
                <span class="flex items-center gap-2"><Flame class="w-3.5 h-3.5 text-orange-400" /> Volcanoes / Storms / Ice</span>
                {#if eonetEvents.length}<span class="text-[9px] text-emerald-400">ON</span>{/if}
              </button>
              <div class="border-t border-white/10 my-0.5 pt-1 px-2 text-[9px] text-gray-400">SATELLITE CONSTELLATION</div>
              <div class="grid grid-cols-2 gap-1 px-1">
                {#each [['default', 'Core'], ['stations', 'Stations'], ['weather', 'Weather'], ['gps', 'GPS'], ['starlink', 'Starlink']] as [cid, clabel]}
                  <button
                    on:click={() => switchSatCategory(cid as any)}
                    class="px-2 py-1 rounded text-[10px] {satCategory === cid ? 'bg-cyan-500/30 text-cyan-200' : 'bg-white/5 text-gray-300 hover:bg-white/10'}"
                  >
                    {clabel}
                  </button>
                {/each}
              </div>
            {/if}
            <button on:click={loadAsteroids} class="px-2.5 py-1.5 rounded-lg hover:bg-purple-500/20 text-left text-purple-200 flex items-center justify-between border-t border-white/10 mt-0.5 pt-1.5">
              <span class="flex items-center gap-2"><Orbit class="w-3.5 h-3.5 text-purple-400" /> JPL Near-Earth Asteroids</span>
              {#if showAsteroidsPanel}<span class="text-[9px] text-emerald-400">ON</span>{/if}
            </button>
          </div>
        {/if}
      </div>

      {/if}

      <button
        on:click={() => { showVaultModal = !showVaultModal; if (showVaultModal) refreshVault(); }}
        class="px-2 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/15 text-gray-200 flex items-center gap-1 transition whitespace-nowrap"
      >
        <HardDrive class="w-3 h-3 text-emerald-400" /> VAULT
      </button>
    </div>
  </header>

  <!-- LEFT-SIDE INTERACTIVE AI CHAT SIDEBAR -->
  <div class="absolute top-16 bottom-3 left-3 z-20 flex items-start gap-2 pointer-events-none">
    {#if chatOpen}
      <aside class="w-[375px] h-full rounded-2xl bg-gray-950/95 border border-white/15 shadow-2xl flex flex-col overflow-hidden pointer-events-auto">
        <div class="px-4 py-3 border-b border-white/10 flex items-center justify-between gap-2">
          <div class="flex items-center gap-2 text-xs font-mono text-cyan-300">
            <MessageSquare class="w-4 h-4 shrink-0" />
            <span>CHAKRASAT AI</span>
          </div>
          <div class="flex items-center gap-1.5">
            {#if llamaRunning}
              <span class="px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-400/40 text-emerald-300 text-[9px] font-mono" title={llamaModelName}>
                llama.cpp ON
              </span>
              <button on:click={stopLlama} class="px-1.5 py-0.5 rounded-full bg-rose-500/20 hover:bg-rose-500/35 border border-rose-400/40 text-rose-200 text-[9px] font-mono transition" title="Free ~3 GB RAM">
                Stop
              </button>
            {:else}
              <button on:click={bootLlamaServer} disabled={llamaStarting} class="px-2 py-0.5 rounded-full bg-amber-500/20 hover:bg-amber-500/35 border border-amber-400/40 text-amber-200 text-[9px] font-mono transition">
                {llamaStarting ? 'Starting...' : 'Start llama.cpp'}
              </button>
            {/if}
            <button on:click={exportGeoJson} class="text-gray-400 hover:text-emerald-300" title="Export GeoJSON">
              <MapPin class="w-3.5 h-3.5" />
            </button>
            <button on:click={exportReport} class="text-gray-400 hover:text-cyan-300" title="Export Markdown">
              <FileDown class="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <!-- Active Pin & Live Environment Dossier Strip -->
        {#if reconPin}
          <div class="px-3.5 py-2 bg-cyan-950/60 border-b border-cyan-500/30 space-y-1 text-[11px] font-mono">
            <div class="flex items-center justify-between gap-2">
              <span class="text-cyan-200 flex items-center gap-1.5 truncate">
                <MapPin class="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                {reconPin.label} ({reconPin.lat.toFixed(3)}°, {reconPin.lon.toFixed(3)}°)
              </span>
              <div class="flex items-center gap-1.5 shrink-0">
                <button on:click={saveCurrentPin} class="text-emerald-300 hover:text-emerald-200" title="Bookmark AOI">
                  <Bookmark class="w-3.5 h-3.5" />
                </button>
                <button on:click={() => sendChat(`Analyze this pinned place (${reconPin?.lat}, ${reconPin?.lon})`)} disabled={ragLoading} class="px-2 py-0.5 rounded bg-cyan-500 text-gray-950 font-bold text-[10px] hover:bg-cyan-400 disabled:opacity-50">
                  Inspect
                </button>
                <button on:click={() => { reconPin = null; pinEnv = null; }} class="text-gray-400 hover:text-white">
                  <X class="w-3 h-3" />
                </button>
              </div>
            </div>
            {#if reconPin.elevation_m !== null && reconPin.elevation_m !== undefined || pinEnv}
              <div class="text-[9px] text-cyan-300/80 flex flex-wrap gap-2">
                {#if reconPin.elevation_m !== null && reconPin.elevation_m !== undefined}<span>{reconPin.elevation_m}m ASL</span>{/if}
                {#if pinEnv?.temp_c !== undefined}<span>• {pinEnv.temp_c}°C</span>{/if}
                {#if pinEnv?.cloud_pct !== undefined}<span>• Cloud {pinEnv.cloud_pct}%</span>{/if}
                {#if pinEnv?.wind_kt !== undefined}<span>• {pinEnv.wind_kt}kt</span>{/if}
                {#if pinEnv?.solar_elevation_deg !== undefined}<span>• Sun {pinEnv.solar_elevation_deg}°</span>{/if}
              </div>
            {/if}
          </div>
        {/if}

        <!-- Chat Thread -->
        <div class="flex-1 min-w-0 overflow-y-auto overflow-x-hidden p-3.5 space-y-3">
          {#each chatMessages as msg}
            <div class="flex flex-col gap-1.5 min-w-0 w-full {msg.role === 'user' ? 'items-end' : 'items-start'}">
              <div
                class="max-w-[92%] min-w-0 rounded-xl px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap break-words [overflow-wrap:anywhere] {msg.role === 'user'
                  ? 'bg-cyan-500/20 border border-cyan-400/40 text-cyan-50'
                  : 'bg-white/5 border border-white/10 text-gray-200 font-mono text-[11px]'}"
              >
                {#if msg.imageB64}
                  <img src={msg.imageB64} alt="High-Res Satellite View" class="w-full h-36 object-cover rounded-lg mb-2 border border-white/15" />
                {/if}
                {msg.text}
              </div>
              {#if msg.coords || msg.aiStatus}
                <div class="flex items-center gap-2 text-[9px] font-mono text-gray-500">
                  {#if msg.coords}<span>@ {msg.coords}</span>{/if}
                  {#if msg.aiStatus === 'live_llama_cpp'}
                    <span class="text-emerald-400">• LIVE llama.cpp</span>
                  {/if}
                </div>
              {/if}
            </div>
          {/each}

          {#if ragLoading}
            <div class="text-[11px] font-mono text-cyan-400 animate-pulse">Analyzing satellite telemetry & imagery...</div>
          {/if}
        </div>

        <!-- Chat Input Bar -->
        <form on:submit|preventDefault={() => sendChat()} class="p-3 border-t border-white/10 bg-black/40 flex items-center gap-2">
          <input
            bind:this={inputRef}
            bind:value={chatInput}
            type="text"
            placeholder="Ask about pinned spot or 'Fly to Tokyo & scan'..."
            class="flex-1 bg-gray-900/90 border border-white/15 rounded-xl px-3 py-2 text-xs text-white placeholder-gray-400 focus:outline-none focus:border-cyan-400"
          />
          <button type="submit" disabled={ragLoading} class="p-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-gray-950 transition disabled:opacity-50">
            <Send class="w-4 h-4" />
          </button>
        </form>
      </aside>
    {/if}

    <button
      on:click={() => (chatOpen = !chatOpen)}
      class="pointer-events-auto mt-2 p-2 rounded-xl bg-gray-950/95 border border-white/15 text-gray-300 hover:text-white shadow-xl"
      title={chatOpen ? 'Collapse AI Chat' : 'Open AI Chat'}
    >
      {#if chatOpen}<ChevronLeft class="w-4 h-4" />{:else}<ChevronRight class="w-4 h-4" />{/if}
    </button>
  </div>

  <!-- ENHANCE / SCAN TELEMETRY BADGE -->
  {#if enhanceStats}
    <div class="absolute bottom-3 left-1/2 -translate-x-1/2 z-20 rounded-full bg-gray-950/95 border border-cyan-400/40 px-4 py-1 text-[10px] font-mono text-cyan-200 flex items-center gap-2 shadow-xl">
      <span>{enhanceStats}</span>
      <button on:click={clearOverlayAndScan} class="text-gray-400 hover:text-white"><X class="w-3 h-3" /></button>
    </div>
  {/if}

  <!-- STATUS ERROR BANNER -->
  {#if statusError}
    <div class="absolute top-16 left-1/2 -translate-x-1/2 z-30 rounded-full bg-rose-950/95 border border-rose-500/50 px-4 py-1.5 text-xs font-mono text-rose-200 flex items-center gap-2 shadow-xl">
      <ShieldAlert class="w-3.5 h-3.5 text-rose-400" />
      <span>{statusError}</span>
      <button on:click={() => (statusError = '')}><X class="w-3.5 h-3.5" /></button>
    </div>
  {/if}

  <!-- FLOATING JPL NEAR-EARTH ASTEROIDS PANEL -->
  {#if showAsteroidsPanel}
    <div class="absolute top-16 right-3 z-20 w-[340px] rounded-2xl bg-gray-950/95 border border-purple-400/40 p-3 shadow-2xl space-y-2">
      <div class="flex items-center justify-between text-[10px] font-mono text-purple-300">
        <span>JPL NEAR-EARTH ASTEROIDS ({asteroidsList.length})</span>
        <button on:click={() => (showAsteroidsPanel = false)} class="text-gray-400 hover:text-white"><X class="w-3.5 h-3.5" /></button>
      </div>
      <div class="max-h-56 overflow-y-auto space-y-1.5 text-[10px] font-mono">
        {#if asteroidsList.length === 0}
          <div class="text-gray-400">Loading JPL Close-Approach data...</div>
        {:else}
          {#each asteroidsList as ast}
            <div class="p-2 rounded-lg bg-white/5 border border-white/10 flex flex-col gap-0.5">
              <div class="text-white font-bold truncate">{ast.name}</div>
              <div class="text-purple-300">{ast.date} • {ast.dist_ld} LD • {ast.v_km_s} km/s</div>
            </div>
          {/each}
        {/if}
      </div>
    </div>
  {/if}

  <!-- FLOATING TARGETS / K-MEANS PANEL -->
  {#if discoverySegments.length > 0 || detectedTargets.length > 0}
    <div class="absolute bottom-4 right-3 z-20 w-[300px] rounded-2xl bg-gray-950/95 border border-white/15 p-3 shadow-2xl space-y-2.5">
      <div class="flex items-center justify-between text-[10px] font-mono text-rose-300">
        <span>DETECTED TARGETS ({detectedTargets.length})</span>
        <div class="flex items-center gap-2">
          <button on:click={exportGeoJson} class="text-emerald-400 hover:text-emerald-300" title="Export GeoJSON">
            <FileDown class="w-3.5 h-3.5" />
          </button>
          <button on:click={clearOverlayAndScan} class="text-gray-400 hover:text-white">
            <X class="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
      {#if discoverySegments.length}
        <div class="space-y-1 border-b border-white/10 pb-2">
          {#each discoverySegments as seg}
            <div class="flex justify-between text-[10px] font-mono text-gray-300">
              <span>{seg.label}</span>
              <span class="text-purple-300 font-bold">{seg.pct}%</span>
            </div>
          {/each}
        </div>
      {/if}
      <div class="max-h-36 overflow-y-auto space-y-1">
        {#each detectedTargets as t}
          <button
            on:click={() => globeRef?.flyToTarget(t.lat, t.lon, activePlanet === 'earth' ? 14.5 : 5.5, 45)}
            class="w-full text-left px-2 py-1 rounded bg-white/5 hover:bg-white/10 text-[10px] font-mono text-gray-200 flex justify-between"
          >
            <span class="truncate mr-2">{t.label}</span>
            <span class="text-cyan-400 shrink-0">{t.lat.toFixed(3)}°, {t.lon.toFixed(3)}°</span>
          </button>
        {/each}
      </div>
    </div>
  {/if}

  <!-- CTRL+K GLOBAL SEARCH & BOOKMARKS PALETTE -->
  {#if searchOpen}
    <div class="absolute inset-0 bg-black/70 z-40 flex items-start justify-center pt-20 p-4">
      <div class="w-full max-w-lg rounded-2xl bg-gray-950 border border-cyan-400/35 p-4 space-y-3 shadow-2xl">
        <form on:submit|preventDefault={runGlobalSearch} class="flex items-center gap-2 border-b border-white/10 pb-3">
          <Search class="w-4 h-4 text-cyan-400 shrink-0" />
          <input
            bind:this={searchInputRef}
            bind:value={searchQuery}
            on:input={runGlobalSearch}
            type="text"
            placeholder="Search any Earth city, crater (Jezero, Caloris), or lat,lon..."
            class="flex-1 bg-transparent text-xs font-mono text-white placeholder-gray-400 focus:outline-none"
          />
          <button type="button" on:click={() => (searchOpen = false)} class="text-gray-400 hover:text-white"><X class="w-4 h-4" /></button>
        </form>

        {#if searchLoading}
          <div class="text-[10px] font-mono text-cyan-400">Searching Nominatim...</div>
        {/if}

        {#if searchResults.length}
          <div class="max-h-48 overflow-y-auto space-y-1">
            {#each searchResults as hit}
              <button on:click={() => jumpToSearchHit(hit)} class="w-full text-left px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-cyan-500/20 text-xs font-mono text-gray-200 flex items-center justify-between gap-2">
                <span class="truncate">{hit.label}</span>
                <span class="text-[10px] text-cyan-400 shrink-0">{hit.lat.toFixed(2)}°, {hit.lon.toFixed(2)}°</span>
              </button>
            {/each}
          </div>
        {/if}

        {#if bookmarks.length}
          <div class="border-t border-white/10 pt-2 space-y-1">
            <div class="text-[10px] font-mono text-emerald-300">SAVED BOOKMARKS ({bookmarks.length})</div>
            <div class="max-h-36 overflow-y-auto space-y-1">
              {#each bookmarks as bm}
                <div class="flex items-center justify-between gap-2 px-2 py-1 rounded-lg bg-white/5 text-[11px] font-mono">
                  <button on:click={() => jumpToSearchHit({ label: bm.label, lat: bm.lat, lon: bm.lon, planet: bm.planet as PlanetId, zoom: bm.zoom })} class="flex-1 text-left text-gray-200 hover:text-emerald-300 truncate">
                    📌 {bm.label} ({bm.planet.toUpperCase()})
                  </button>
                  <button on:click={() => removeBookmark(bm.id)} class="text-gray-500 hover:text-rose-400"><Trash2 class="w-3 h-3" /></button>
                </div>
              {/each}
            </div>
          </div>
        {/if}
      </div>
    </div>
  {/if}

  <!-- HUGGING FACE MODEL VAULT MODAL -->
  {#if showVaultModal}
    <div class="absolute inset-0 bg-black/75 z-30 flex items-center justify-center p-4">
      <div class="w-full max-w-md rounded-2xl bg-gray-950 border border-white/15 p-5 space-y-4 shadow-2xl">
        <div class="flex items-center justify-between border-b border-white/10 pb-3">
          <div class="flex items-center gap-2 text-sm font-bold text-white">
            <ChakraLogo size={20} />
            <span>Hugging Face Model Vault</span>
          </div>
          <button on:click={() => (showVaultModal = false)} class="text-gray-400 hover:text-white"><X class="w-4 h-4" /></button>
        </div>

        <div class="space-y-3">
          {#if vaultModels.length === 0}
            <div class="text-xs font-mono text-gray-400 p-3 border border-white/10 rounded-xl bg-white/5">Checking local GGUF models...</div>
          {/if}
          {#each vaultModels as m}
            <div class="border border-white/10 rounded-xl p-3 bg-white/5 space-y-2">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <div class="text-xs font-bold text-white">{m.name}</div>
                  <div class="text-[10px] text-cyan-400 font-mono">{m.role}</div>
                  <div class="text-[10px] text-gray-400 font-mono mt-0.5">{m.repo_id} • {m.size_est}</div>
                </div>
                {#if m.downloaded}
                  <span class="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 text-[10px] font-mono flex items-center gap-1">
                    <CheckCircle2 class="w-3 h-3" /> READY
                  </span>
                {/if}
              </div>
              {#if !m.downloaded}
                <button
                  on:click={() => triggerDownload(m.id)}
                  disabled={downloadingId !== null}
                  class="w-full py-2 px-3 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-gray-950 font-bold text-xs flex items-center justify-center gap-1.5 transition disabled:opacity-50"
                >
                  <Download class="w-3.5 h-3.5" />
                  {downloadingId === m.id ? 'Downloading...' : '1-Click Download GGUF'}
                </button>
              {/if}
            </div>
          {/each}
        </div>

        {#if downloadMessage}
          <div class="text-[10px] font-mono text-emerald-300 bg-black/60 p-2 rounded-lg border border-white/10 break-words">{downloadMessage}</div>
        {/if}
      </div>
    </div>
  {/if}
</div>
