<script lang="ts">
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import * as maplibregl from 'maplibre-gl';
  import * as satellite from 'satellite.js';
  import 'maplibre-gl/dist/maplibre-gl.css';

  type PlanetId = 'earth' | 'moon' | 'mars' | 'mercury' | 'venus' | 'ceres' | 'vesta' | 'europa' | 'ganymede' | 'io' | 'titan';
  export let planet: PlanetId = 'earth';
  export let markers: Array<{ lat: number; lon: number; label: string; color?: string }> = [];
  export let enableTerrain = true;
  export let enableOrbits = true;
  export let tleList: Array<{ name: string; line1: string; line2: string }> = [];
  export let livePlanes: Array<{ callsign: string; lat: number; lon: number; alt_ft: number; speed_kt: number; track: number; type: string }> = [];
  export let liveQuakes: Array<{ lat: number; lon: number; mag: number; depth_km: number; place: string }> = [];
  export let liveAurora: Array<{ lat: number; lon: number; prob: number }> = [];

  // On-Globe MagNav state
  export let magnavActive = false;
  export let magnavPoints: Array<[number, number]> = []; // [lon, lat] A and B
  export let magnavParticleStep: {
    true_pos?: [number, number];
    est_pos?: [number, number];
    particle_cloud?: Array<[number, number]>;
  } | null = null;

  // User-dropped Recon Pin
  export let reconPin: { lat: number; lon: number; label: string } | null = null;
  let reconMarker: maplibregl.Marker | null = null;

  // Measure Distance mode
  export let measureActive = false;
  export let measurePoints: Array<[number, number]> = [];

  // Spectral Detection Targets (Maritime Vessels / Disasters) & Magnetic Heatmap
  export let detectedTargets: Array<{ lat: number; lon: number; label: string }> = [];
  export let enableMagHeatmap = false;
  let detectionMarkers: maplibregl.Marker[] = [];

  const dispatch = createEventDispatcher();

  let container: HTMLDivElement;
  let map: maplibregl.Map;
  let activeMarkers: maplibregl.Marker[] = [];
  let satInterval: ReturnType<typeof setInterval>;
  let lastPlanet: PlanetId = planet;
  let lastTerrainKey = '';
  let parsedSats: Array<{ name: string; satrec: satellite.SatRec }> = [];
  let satCleared = false;
  let telemetryRaf = 0;

  function registerUsgsProtocol() {
    try {
      maplibregl.addProtocol('usgs', async (params) => {
        // Format: usgs://<map_path_without_leading_slash>/<layer>/<z>/<x>/<y>
        const raw = params.url.replace('usgs://', '');
        const parts = raw.split('/');
        const y = Number(parts.pop());
        const x = Number(parts.pop());
        const z = Number(parts.pop());
        const layer = parts.pop() || '';
        const mapPath = '/' + parts.join('/');
        const n = Math.pow(2, z);
        const lonW = (x / n) * 360 - 180;
        const lonE = ((x + 1) / n) * 360 - 180;
        const latN = (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) * 180) / Math.PI;
        const latS = (Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + 1)) / n))) * 180) / Math.PI;
        const wmsUrl = `https://planetarymaps.usgs.gov/cgi-bin/mapserv?map=${encodeURIComponent(mapPath)}&SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=${encodeURIComponent(layer)}&STYLES=&SRS=EPSG:4326&BBOX=${lonW},${latS},${lonE},${latN}&WIDTH=256&HEIGHT=256&FORMAT=image/png`;
        const resp = await fetch(wmsUrl);
        if (!resp.ok) throw new Error(`USGS HTTP ${resp.status}`);
        return { data: await resp.arrayBuffer() };
      });
    } catch {
      // Protocol already registered during HMR
    }
  }
  registerUsgsProtocol();

  const PLANET_SOURCES: Record<PlanetId, { tiles: string[]; maxzoom: number; skyColor: string; horizonColor: string; fogColor: string; attribution: string }> = {
    earth: {
      tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
      maxzoom: 16,
      skyColor: '#020617',
      horizonColor: '#0ea5e9',
      fogColor: '#030712',
      attribution: 'Esri World Imagery / AWS Terrain',
    },
    moon: {
      tiles: ['https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-moon-basemap-v0-1/all/{z}/{x}/{y}.png'],
      maxzoom: 9,
      skyColor: '#000000',
      horizonColor: '#9ca3af',
      fogColor: '#111827',
      attribution: 'OpenPlanetaryMap Moon LRO/LOLA',
    },
    mars: {
      tiles: ['https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-mars-basemap-v0-2/all/{z}/{x}/{y}.png'],
      maxzoom: 9,
      skyColor: '#090302',
      horizonColor: '#f97316',
      fogColor: '#1f0c05',
      attribution: 'OpenPlanetaryMap Mars Viking/MOLA',
    },
    mercury: {
      tiles: ['https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-mercury-basemap-v0-1/all/{z}/{x}/{y}.png'],
      maxzoom: 7,
      skyColor: '#040406',
      horizonColor: '#94a3b8',
      fogColor: '#0f172a',
      attribution: 'OpenPlanetaryMap Mercury MESSENGER',
    },
    venus: {
      tiles: ['usgs://maps/venus/venus_simp_cyl.map/MAGELLAN_color/{z}/{x}/{y}'],
      maxzoom: 7,
      skyColor: '#120802',
      horizonColor: '#fbbf24',
      fogColor: '#451a03',
      attribution: 'USGS Magellan SAR Color',
    },
    ceres: {
      tiles: ['usgs://maps/asteroid_belt/ceres_simp_cyl.map/Ceres_FC_global/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#020204',
      horizonColor: '#64748b',
      fogColor: '#0f172a',
      attribution: 'USGS Dawn Ceres FC',
    },
    vesta: {
      tiles: ['usgs://maps/asteroid_belt/vesta_simp_cyl.map/Dawn_HAMO_global/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#030305',
      horizonColor: '#a1a1aa',
      fogColor: '#18181b',
      attribution: 'USGS Dawn Vesta HAMO',
    },
    europa: {
      tiles: ['usgs://maps/jupiter/europa_simp_cyl.map/GALILEO_VOYAGER/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#020617',
      horizonColor: '#7dd3fc',
      fogColor: '#082f49',
      attribution: 'USGS Galileo/Voyager Europa',
    },
    ganymede: {
      tiles: ['usgs://maps/jupiter/ganymede_simp_cyl.map/GALILEO_VOYAGER/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#030712',
      horizonColor: '#cbd5e1',
      fogColor: '#1e293b',
      attribution: 'USGS Galileo/Voyager Ganymede',
    },
    io: {
      tiles: ['usgs://maps/jupiter/io_simp_cyl.map/SSI_VGR_color/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#0c0402',
      horizonColor: '#facc15',
      fogColor: '#422006',
      attribution: 'USGS Galileo/Voyager Io',
    },
    titan: {
      tiles: ['usgs://maps/saturn/titan_simp_cyl.map/CASSINI/{z}/{x}/{y}'],
      maxzoom: 6,
      skyColor: '#0d0602',
      horizonColor: '#d97706',
      fogColor: '#451a03',
      attribution: 'USGS Cassini Titan',
    },
  };

  function buildStyle(p: PlanetId): maplibregl.StyleSpecification {
    const cfg = PLANET_SOURCES[p];
    const sources: Record<string, any> = {
      'planetary-sat': {
        type: 'raster',
        tiles: cfg.tiles,
        tileSize: 256,
        maxzoom: cfg.maxzoom,
        attribution: cfg.attribution,
      },
    };

    if (p === 'earth') {
      sources['terrain-dem'] = {
        type: 'raster-dem',
        tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],
        encoding: 'terrarium',
        tileSize: 256,
        maxzoom: 14,
      };
    }

    return {
      version: 8,
      projection: { type: 'globe' },
      sky: {
        'sky-color': cfg.skyColor,
        'horizon-color': cfg.horizonColor,
        'fog-color': cfg.fogColor,
        'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 0.85, 8, 0],
      },
      sources,
      layers: [
        {
          id: 'planetary-sat-layer',
          type: 'raster',
          source: 'planetary-sat',
          paint: { 'raster-fade-duration': 150, 'raster-resampling': 'linear' },
        },
      ],
    };
  }

  function ensureDynamicLayers() {
    if (!map || !map.isStyleLoaded()) return;

    // 3D Terrain DEM on Earth (only update when planet or enableTerrain actually changes)
    const terrainKey = `${planet}:${enableTerrain}`;
    if (terrainKey !== lastTerrainKey) {
      lastTerrainKey = terrainKey;
      if (planet === 'earth' && enableTerrain && map.getSource('terrain-dem')) {
        map.setTerrain({ source: 'terrain-dem', exaggeration: 1.6 });
      } else {
        map.setTerrain(null);
      }
    }

    // Live SGP4 Satellites GeoJSON Source
    if (!map.getSource('live-satellites')) {
      map.addSource('live-satellites', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      });
      map.addLayer({
        id: 'live-satellites-glow',
        type: 'circle',
        source: 'live-satellites',
        paint: {
          'circle-radius': 10,
          'circle-color': '#22d3ee',
          'circle-opacity': 0.25,
        },
      });
      map.addLayer({
        id: 'live-satellites-dot',
        type: 'circle',
        source: 'live-satellites',
        paint: {
          'circle-radius': 4.5,
          'circle-color': '#67e8f9',
          'circle-stroke-width': 1.5,
          'circle-stroke-color': '#ffffff',
        },
      });
      map.addLayer({
        id: 'live-satellites-label',
        type: 'symbol',
        source: 'live-satellites',
        layout: {
          'text-field': ['get', 'name'],
          'text-size': 10,
          'text-offset': [0, 1.3],
          'text-anchor': 'top',
        },
        paint: {
          'text-color': '#67e8f9',
          'text-halo-color': '#020617',
          'text-halo-width': 1.5,
        },
      });
    }

    // Crustal Magnetic Anomaly Heatmap Layer (EMAG2 Global Grid approximation)
    if (!map.getSource('mag-heatmap')) {
      const magFeatures: any[] = [];
      for (let la = -60; la <= 70; la += 10) {
        for (let lo = -180; lo < 180; lo += 15) {
          const anom = Math.abs(Math.sin((la * 6 * Math.PI) / 180) * Math.cos((lo * 5 * Math.PI) / 180));
          magFeatures.push({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [lo, la] },
            properties: { intensity: anom },
          });
        }
      }
      map.addSource('mag-heatmap', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: magFeatures },
      });
      map.addLayer({
        id: 'mag-heatmap-layer',
        type: 'heatmap',
        source: 'mag-heatmap',
        layout: { visibility: enableMagHeatmap && planet === 'earth' ? 'visible' : 'none' },
        paint: {
          'heatmap-weight': ['get', 'intensity'],
          'heatmap-intensity': 1.2,
          'heatmap-radius': 45,
          'heatmap-opacity': 0.55,
          'heatmap-color': [
            'interpolate',
            ['linear'],
            ['heatmap-density'],
            0, 'rgba(0,0,0,0)',
            0.3, 'rgba(59,130,246,0.4)',
            0.6, 'rgba(245,158,11,0.65)',
            1, 'rgba(239,68,68,0.85)',
          ],
        },
      });
    }

    // On-Globe Measure Distance Layer
    if (!map.getSource('measure-layer')) {
      map.addSource('measure-layer', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      });
      map.addLayer({
        id: 'measure-line',
        type: 'line',
        source: 'measure-layer',
        filter: ['==', '$type', 'LineString'],
        paint: { 'line-color': '#38bdf8', 'line-width': 2.5 },
      });
      map.addLayer({
        id: 'measure-pts',
        type: 'circle',
        source: 'measure-layer',
        filter: ['==', '$type', 'Point'],
        paint: { 'circle-radius': 5, 'circle-color': '#38bdf8', 'circle-stroke-width': 1.5, 'circle-stroke-color': '#fff' },
      });
    }

    // Live Planes Layer (ADS-B)
    if (!map.getSource('live-planes')) {
      map.addSource('live-planes', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      map.addLayer({
        id: 'live-planes-dot',
        type: 'circle',
        source: 'live-planes',
        paint: { 'circle-radius': 4.5, 'circle-color': '#facc15', 'circle-stroke-width': 1.2, 'circle-stroke-color': '#020617' },
      });
      map.addLayer({
        id: 'live-planes-label',
        type: 'symbol',
        source: 'live-planes',
        layout: { 'text-field': ['get', 'label'], 'text-size': 9.5, 'text-offset': [0, 1.1], 'text-anchor': 'top' },
        paint: { 'text-color': '#fde047', 'text-halo-color': '#020617', 'text-halo-width': 1.2 },
      });
    }

    // Live USGS Earthquakes Layer
    if (!map.getSource('live-quakes')) {
      map.addSource('live-quakes', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      map.addLayer({
        id: 'live-quakes-circle',
        type: 'circle',
        source: 'live-quakes',
        paint: {
          'circle-radius': ['*', ['get', 'mag'], 2.4],
          'circle-color': '#ef4444',
          'circle-opacity': 0.6,
          'circle-stroke-width': 1.5,
          'circle-stroke-color': '#fca5a5',
        },
      });
      map.addLayer({
        id: 'live-quakes-label',
        type: 'symbol',
        source: 'live-quakes',
        layout: { 'text-field': ['get', 'label'], 'text-size': 9.5, 'text-offset': [0, 1.2], 'text-anchor': 'top' },
        paint: { 'text-color': '#fca5a5', 'text-halo-color': '#020617', 'text-halo-width': 1.2 },
      });
    }

    // NOAA SWPC Aurora Oval Layer
    if (!map.getSource('live-aurora')) {
      map.addSource('live-aurora', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      map.addLayer({
        id: 'live-aurora-heat',
        type: 'heatmap',
        source: 'live-aurora',
        paint: {
          'heatmap-weight': ['/', ['get', 'prob'], 100],
          'heatmap-intensity': 1.4,
          'heatmap-radius': 24,
          'heatmap-opacity': 0.75,
          'heatmap-color': [
            'interpolate', ['linear'], ['heatmap-density'],
            0, 'rgba(0,0,0,0)',
            0.3, 'rgba(16,185,129,0.55)',
            0.7, 'rgba(52,211,153,0.8)',
            1, 'rgba(167,139,250,0.9)',
          ],
        },
      });
    }

    // On-Globe MagNav Layer
    if (!map.getSource('magnav-layer')) {
      map.addSource('magnav-layer', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      });
      map.addLayer({
        id: 'magnav-line',
        type: 'line',
        source: 'magnav-layer',
        filter: ['==', '$type', 'LineString'],
        paint: {
          'line-color': '#f59e0b',
          'line-width': 2.5,
          'line-dasharray': [2, 2],
        },
      });
      map.addLayer({
        id: 'magnav-points',
        type: 'circle',
        source: 'magnav-layer',
        filter: ['==', '$type', 'Point'],
        paint: {
          'circle-radius': ['get', 'radius'],
          'circle-color': ['get', 'color'],
          'circle-opacity': ['get', 'opacity'],
        },
      });
    }
  }

  $: parsedSats = (tleList || []).flatMap((sat) => {
    try {
      return [{ name: sat.name, satrec: satellite.twoline2satrec(sat.line1, sat.line2) }];
    } catch {
      return [];
    }
  });

  function updateSatellites() {
    if (!map || !map.getSource('live-satellites')) return;
    if (planet !== 'earth' || !enableOrbits || !parsedSats.length) {
      if (!satCleared) {
        satCleared = true;
        (map.getSource('live-satellites') as maplibregl.GeoJSONSource).setData({
          type: 'FeatureCollection',
          features: [],
        });
      }
      return;
    }

    satCleared = false;
    const now = new Date();
    const gmst = satellite.gstime(now);
    const features: any[] = [];

    for (const sat of parsedSats) {
      try {
        const posVel = satellite.propagate(sat.satrec, now);
        if (posVel && posVel.position && typeof posVel.position !== 'boolean') {
          const gd = satellite.eciToGeodetic(posVel.position, gmst);
          const lon = satellite.degreesLong(gd.longitude);
          const lat = satellite.degreesLat(gd.latitude);
          features.push({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [lon, lat] },
            properties: { name: sat.name, alt: Math.round(gd.height) },
          });
        }
      } catch {
        // Ignore propagation edge cases
      }
    }

    (map.getSource('live-satellites') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features,
    });
  }

  function updateMagNavGeoJSON() {
    if (!map || !map.getSource('magnav-layer')) return;
    const features: any[] = [];

    if (magnavPoints.length === 2) {
      features.push({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: magnavPoints },
        properties: {},
      });
    }
    for (const pt of magnavPoints) {
      features.push({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: pt },
        properties: { radius: 6, color: '#22d3ee', opacity: 0.95 },
      });
    }

    if (magnavPoints.length === 2 && magnavParticleStep) {
      const [lonA, latA] = magnavPoints[0];
      const [lonB, latB] = magnavPoints[1];
      const mapCoord = (x: number, y: number): [number, number] => [
        lonA + (lonB - lonA) * (x / 100.0),
        latA + (latB - latA) * (y / 100.0),
      ];

      if (magnavParticleStep.particle_cloud) {
        for (const p of magnavParticleStep.particle_cloud) {
          features.push({
            type: 'Feature',
            geometry: { type: 'Point', coordinates: mapCoord(p[0], p[1]) },
            properties: { radius: 2.5, color: '#fbbf24', opacity: 0.55 },
          });
        }
      }
      if (magnavParticleStep.true_pos) {
        features.push({
          type: 'Feature',
          geometry: {
            type: 'Point',
            coordinates: mapCoord(magnavParticleStep.true_pos[0], magnavParticleStep.true_pos[1]),
          },
          properties: { radius: 5.5, color: '#38bdf8', opacity: 1.0 },
        });
      }
      if (magnavParticleStep.est_pos) {
        features.push({
          type: 'Feature',
          geometry: {
            type: 'Point',
            coordinates: mapCoord(magnavParticleStep.est_pos[0], magnavParticleStep.est_pos[1]),
          },
          properties: { radius: 7.0, color: '#10b981', opacity: 0.9 },
        });
      }
    }

    (map.getSource('magnav-layer') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features,
    });
  }

  export function getCameraState(): { lat: number; lon: number; zoom: number } {
    if (!map) return { lat: 18.97, lon: 72.82, zoom: 2.85 };
    const c = map.getCenter();
    return {
      lat: Number(c.lat.toFixed(5)),
      lon: Number(c.lng.toFixed(5)),
      zoom: Number(map.getZoom().toFixed(2)),
    };
  }

  export function flyToTarget(lat: number, lon: number, zoom = 6.5, pitch = 45) {
    if (!map) return;
    map.flyTo({
      center: [lon, lat],
      zoom,
      pitch,
      duration: 1500,
      essential: true,
    });
  }

  export function projectEnhancedOnGlobe(
    dataUrl: string,
    coordinates: [[number, number], [number, number], [number, number], [number, number]],
    borderColor = '#22d3ee'
  ) {
    if (!map) return;
    const apply = () => {
      // Always switch to mercator projection when projecting high-res image overlays so WebGL renders pixel-perfectly
      try { map.setProjection({ type: 'mercator' }); } catch {}
      if (map.getLayer('enhanced-border-layer')) map.removeLayer('enhanced-border-layer');
      if (map.getSource('enhanced-border')) map.removeSource('enhanced-border');
      if (map.getLayer('enhanced-overlay-layer')) map.removeLayer('enhanced-overlay-layer');
      if (map.getSource('enhanced-overlay')) map.removeSource('enhanced-overlay');

      map.addSource('enhanced-overlay', {
        type: 'image',
        url: dataUrl,
        coordinates,
      });
      map.addLayer({
        id: 'enhanced-overlay-layer',
        type: 'raster',
        source: 'enhanced-overlay',
        paint: {
          'raster-opacity': 1.0,
          'raster-fade-duration': 150,
          'raster-resampling': 'linear',
        },
      });

      const ring = [...coordinates, coordinates[0]];
      map.addSource('enhanced-border', {
        type: 'geojson',
        data: {
          type: 'Feature',
          geometry: { type: 'LineString', coordinates: ring },
          properties: {},
        },
      });
      map.addLayer({
        id: 'enhanced-border-layer',
        type: 'line',
        source: 'enhanced-border',
        paint: {
          'line-color': borderColor,
          'line-width': 2.5,
          'line-opacity': 0.95,
        },
      });
    };

    if (map.isStyleLoaded()) {
      apply();
    } else {
      map.once('styledata', apply);
    }
  }

  export function clearEnhancedOverlay() {
    if (!map) return;
    try { map.setProjection({ type: 'globe' }); } catch {}
    if (map.getLayer('enhanced-border-layer')) map.removeLayer('enhanced-border-layer');
    if (map.getSource('enhanced-border')) map.removeSource('enhanced-border');
    if (map.getLayer('enhanced-overlay-layer')) map.removeLayer('enhanced-overlay-layer');
    if (map.getSource('enhanced-overlay')) map.removeSource('enhanced-overlay');
  }

  function renderMarkers() {
    if (!map) return;
    activeMarkers.forEach((m) => m.remove());
    activeMarkers = [];

    for (const item of markers) {
      const el = document.createElement('div');
      el.className = 'relative flex items-center justify-center cursor-pointer group';
      el.innerHTML = `
        <span class="w-3 h-3 rounded-full border-2 border-white shadow-lg" style="background-color: ${item.color || '#22d3ee'}"></span>
        <span class="absolute left-4 px-1.5 py-0.5 rounded bg-gray-950/90 border border-white/15 text-[9px] font-mono text-white whitespace-nowrap opacity-85 group-hover:opacity-100 pointer-events-none">
          ${item.label}
        </span>
      `;
      el.addEventListener('click', (ev) => {
        ev.stopPropagation();
        flyToTarget(item.lat, item.lon, planet === 'earth' ? 10.5 : 4.5);
        dispatch('selectMarker', item);
      });

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([item.lon, item.lat])
        .addTo(map);
      activeMarkers.push(marker);
    }
  }

  $: if (map && planet !== lastPlanet) {
    lastPlanet = planet;
    lastTerrainKey = '';
    satCleared = false;
    map.setStyle(buildStyle(planet));
    map.once('styledata', () => {
      ensureDynamicLayers();
      renderMarkers();
      updateSatellites();
      updateMagNavGeoJSON();
    });
  }

  $: if (map && (enableTerrain !== undefined || enableOrbits !== undefined || enableMagHeatmap !== undefined || parsedSats)) {
    ensureDynamicLayers();
    if (map.getLayer('mag-heatmap-layer')) {
      map.setLayoutProperty(
        'mag-heatmap-layer',
        'visibility',
        enableMagHeatmap && planet === 'earth' ? 'visible' : 'none'
      );
    }
    updateSatellites();
  }

  function syncDetections(targets: Array<{ lat: number; lon: number; label: string }>) {
    detectionMarkers.forEach((m) => m.remove());
    detectionMarkers = [];
    for (const d of targets) {
      const el = document.createElement('div');
      el.className = 'relative flex items-center justify-center pointer-events-none';
      el.innerHTML = `
        <span class="w-3.5 h-3.5 rounded-full bg-rose-500 border-2 border-white shadow-[0_0_8px_#f43f5e]"></span>
        <span class="absolute left-4 px-1.5 py-0.5 rounded bg-rose-950/95 border border-rose-400/50 text-[9px] font-mono text-rose-200 whitespace-nowrap">${d.label}</span>
      `;
      const m = new maplibregl.Marker({ element: el }).setLngLat([d.lon, d.lat]).addTo(map);
      detectionMarkers.push(m);
    }
  }

  $: if (map && map.getSource('live-planes')) {
    (map.getSource('live-planes') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features: planet === 'earth' ? (livePlanes || []).map((p) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
        properties: { label: `${p.callsign} (${Math.round(p.alt_ft / 100)}FL)` },
      })) : [],
    });
  }

  $: if (map && map.getSource('live-quakes')) {
    (map.getSource('live-quakes') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features: planet === 'earth' ? (liveQuakes || []).map((q) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [q.lon, q.lat] },
        properties: { mag: q.mag, label: `M${q.mag} ${q.place.slice(0, 20)}` },
      })) : [],
    });
  }

  $: if (map && map.getSource('live-aurora')) {
    (map.getSource('live-aurora') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features: planet === 'earth' ? (liveAurora || []).map((a) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [a.lon, a.lat] },
        properties: { prob: a.prob },
      })) : [],
    });
  }

  $: if (map && detectedTargets) {
    syncDetections(detectedTargets);
  }

  function updateMeasureGeoJSON() {
    if (!map || !map.getSource('measure-layer')) return;
    const features: any[] = [];
    if (measurePoints.length === 2) {
      features.push({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: measurePoints },
        properties: {},
      });
    }
    for (const pt of measurePoints) {
      features.push({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: pt },
        properties: {},
      });
    }
    (map.getSource('measure-layer') as maplibregl.GeoJSONSource).setData({
      type: 'FeatureCollection',
      features,
    });
  }

  $: if (map && measurePoints) {
    updateMeasureGeoJSON();
  }

  $: if (map && (magnavPoints || magnavParticleStep)) {
    updateMagNavGeoJSON();
  }

  $: if (map && markers) {
    renderMarkers();
  }

  function syncReconPin(pin: { lat: number; lon: number; label: string } | null) {
    if (reconMarker) {
      reconMarker.remove();
      reconMarker = null;
    }
    if (pin) {
      const el = document.createElement('div');
      el.className = 'relative flex items-center justify-center pointer-events-none';
      el.innerHTML = `
        <span class="w-4 h-4 rounded-full bg-cyan-400 border-2 border-white shadow-[0_0_10px_#22d3ee]"></span>
        <span class="absolute left-5 px-2 py-0.5 rounded bg-cyan-950/95 border border-cyan-400/50 text-[10px] font-mono text-cyan-200 whitespace-nowrap">
          📌 ${pin.label} (${pin.lat.toFixed(2)}°, ${pin.lon.toFixed(2)}°)
        </span>
      `;
      reconMarker = new maplibregl.Marker({ element: el })
        .setLngLat([pin.lon, pin.lat])
        .addTo(map);
    }
  }

  $: if (map) {
    syncReconPin(reconPin);
  }

  onMount(() => {
    map = new maplibregl.Map({
      container,
      style: buildStyle(planet),
      center: [72.82, 18.97],
      zoom: 2.85,
      maxZoom: 21,
      pitch: 22,
      maxPitch: 80,
    });

    map.on('load', () => {
      ensureDynamicLayers();
      renderMarkers();
      updateSatellites();
    });

    map.on('click', (e) => {
      if (measureActive) {
        dispatch('measureClick', { lat: e.lngLat.lat, lon: e.lngLat.lng });
      } else if (magnavActive && planet === 'earth') {
        dispatch('mapClick', { lat: e.lngLat.lat, lon: e.lngLat.lng });
      } else {
        dispatch('dropPin', { lat: e.lngLat.lat, lon: e.lngLat.lng });
      }
    });

    map.on('mousemove', (e) => {
      if (telemetryRaf) return;
      const latStr = e.lngLat.lat.toFixed(4);
      const lonStr = e.lngLat.lng.toFixed(4);
      telemetryRaf = requestAnimationFrame(() => {
        telemetryRaf = 0;
        dispatch('telemetry', {
          lat: latStr,
          lon: lonStr,
          zoom: map.getZoom().toFixed(2),
        });
      });
    });

    map.on('moveend', () => {
      const center = map.getCenter();
      const bounds = map.getBounds();
      dispatch('viewport', {
        lat: Number(center.lat.toFixed(4)),
        lon: Number(center.lng.toFixed(4)),
        zoom: Number(map.getZoom().toFixed(2)),
        bbox: [
          Number(bounds.getWest().toFixed(4)),
          Number(bounds.getSouth().toFixed(4)),
          Number(bounds.getEast().toFixed(4)),
          Number(bounds.getNorth().toFixed(4)),
        ],
      });
    });

    satInterval = setInterval(updateSatellites, 5000);
  });

  onDestroy(() => {
    if (satInterval) clearInterval(satInterval);
    if (telemetryRaf) cancelAnimationFrame(telemetryRaf);
    activeMarkers.forEach((m) => m.remove());
    if (map) map.remove();
  });
</script>

<div class="relative w-full h-full bg-[#020617] overflow-hidden">
  <!-- Subtle Deep-Space Starfield Backdrop -->
  <div class="absolute inset-0 pointer-events-none opacity-45" style="background-image: radial-gradient(1px 1px at 15% 25%, #fff 100%, transparent), radial-gradient(1.5px 1.5px at 72% 18%, #67e8f9 100%, transparent), radial-gradient(1px 1px at 85% 65%, #fff 100%, transparent), radial-gradient(1px 1px at 32% 78%, #93c5fd 100%, transparent), radial-gradient(1.5px 1.5px at 48% 12%, #fff 100%, transparent), radial-gradient(1px 1px at 90% 30%, #fbbf24 100%, transparent); background-size: 320px 320px;"></div>
  <div
    bind:this={container}
    class="relative w-full h-full {magnavActive || measureActive ? 'cursor-crosshair' : ''}"
  ></div>
</div>

<style>
  :global(.maplibregl-ctrl-bottom-right),
  :global(.maplibregl-ctrl-bottom-left) {
    opacity: 0.4;
    font-size: 9px;
  }
</style>
