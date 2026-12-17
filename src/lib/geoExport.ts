export function buildGeoJsonCollection(params: {
  planet: string;
  reconPin: { lat: number; lon: number; label: string } | null;
  measurePoints: Array<[number, number]>;
  bookmarks: Array<{ id: string; planet: string; lat: number; lon: number; label: string }>;
}) {
  const features: any[] = [];

  if (params.reconPin) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [params.reconPin.lon, params.reconPin.lat] },
      properties: { kind: 'recon_pin', label: params.reconPin.label, planet: params.planet },
    });
  }

  for (const b of params.bookmarks || []) {
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [b.lon, b.lat] },
      properties: { kind: 'bookmark', label: b.label, planet: b.planet },
    });
  }

  if (params.measurePoints?.length >= 2) {
    features.push({
      type: 'Feature',
      geometry: { type: 'LineString', coordinates: params.measurePoints },
      properties: { kind: 'measurement', points: params.measurePoints.length, planet: params.planet },
    });
  }

  return { type: 'FeatureCollection', features };
}
