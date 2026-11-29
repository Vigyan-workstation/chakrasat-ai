export function buildGeoJsonCollection(params: {
  planet: string;
  reconPin: { lat: number; lon: number; label: string } | null;
  detectedTargets: Array<{ lat: number; lon: number; label: string }>;
  eonetEvents: Array<{ lat: number; lon: number; label: string; category?: string }>;
  livePlanes: Array<{ callsign: string; lat: number; lon: number; alt_ft: number; speed_kt: number; track: number; type: string }>;
  liveQuakes: Array<{ lat: number; lon: number; mag: number; depth_km: number; place: string }>;
  measurePoints: Array<[number, number]>;
  bookmarks: Array<{ id: string; planet: string; lat: number; lon: number; label: string }>;
}) {
  const features: any[] = [];
  const ts = new Date().toISOString();

  if (params.reconPin) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [params.reconPin.lon, params.reconPin.lat] },
      properties: { kind: 'recon_pin', label: params.reconPin.label, planet: params.planet, timestamp: ts },
    });
  }

  for (const t of params.detectedTargets || []) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [t.lon, t.lat] },
      properties: { kind: 'scan_target', label: t.label, planet: params.planet, timestamp: ts },
    });
  }

  for (const e of params.eonetEvents || []) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [e.lon, e.lat] },
      properties: { kind: 'eonet_event', category: e.category || 'event', label: e.label, planet: params.planet },
    });
  }

  for (const p of params.livePlanes || []) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
      properties: { kind: 'aircraft', callsign: p.callsign, alt_ft: p.alt_ft, speed_kt: p.speed_kt, track: p.track, type: p.type },
    });
  }

  for (const q of params.liveQuakes || []) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [q.lon, q.lat] },
      properties: { kind: 'earthquake', mag: q.mag, depth_km: q.depth_km, place: q.place },
    });
  }

  if (params.measurePoints.length >= 2) {
    features.push({
      type: 'Feature',
      geometry: { type: 'LineString', coordinates: params.measurePoints },
      properties: { kind: 'measurement_path', planet: params.planet, points: params.measurePoints.length },
    });
  }

  for (const b of params.bookmarks || []) {
    if (b.planet === params.planet) {
      features.push({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [b.lon, b.lat] },
        properties: { kind: 'bookmark', id: b.id, label: b.label, planet: b.planet },
      });
    }
  }

  return { type: 'FeatureCollection', features };
}
