export interface Coordinate {
  lat: number
  lon: number
}
export const earthRadiusKm = 6371.0088
export function wrapLongitude(lon: number) {
  return ((((lon + 180) % 360) + 360) % 360) - 180
}
export function nearLongitude(lon: number, reference: number) {
  return reference + wrapLongitude(lon - reference)
}
export function radiusRing(center: Coordinate, km: number, segments = 128): Coordinate[] {
  const rad = Math.PI / 180,
    lat = center.lat * rad,
    lon = center.lon * rad,
    angle = km / earthRadiusKm
  return Array.from({ length: segments + 1 }, (_, i) => {
    const bearing = (i * 2 * Math.PI) / segments
    const nextLat = Math.asin(
      Math.sin(lat) * Math.cos(angle) + Math.cos(lat) * Math.sin(angle) * Math.cos(bearing),
    )
    const nextLon =
      lon +
      Math.atan2(
        Math.sin(bearing) * Math.sin(angle) * Math.cos(lat),
        Math.cos(angle) - Math.sin(lat) * Math.sin(nextLat),
      )
    return { lat: nextLat / rad, lon: nearLongitude(nextLon / rad, center.lon) }
  })
}
export function coordinateBounds(
  points: Coordinate[],
  reference?: number,
): [[number, number], [number, number]] {
  if (!points.length)
    return [
      [0, 0],
      [0, 0],
    ]
  // Cut the world at its largest empty longitude gap. Referencing the first event
  // can otherwise split a compact catalogue across two copies of the world.
  const sorted = points.map((p) => ((p.lon % 360) + 360) % 360).sort((a, b) => a - b)
  let start = sorted[0]!,
    gap = -1
  for (let i = 0; i < sorted.length; i++) {
    const next = sorted[(i + 1) % sorted.length]! + (i === sorted.length - 1 ? 360 : 0)
    if (next - sorted[i]! > gap) {
      gap = next - sorted[i]!
      start = next % 360
    }
  }
  const lons =
    reference === undefined
      ? [wrapLongitude(start), wrapLongitude(start) + 360 - gap]
      : points.map((p) => nearLongitude(p.lon, reference))
  const lats = points.map((p) => p.lat)
  return [
    [Math.min(...lons), Math.min(...lats)],
    [Math.max(...lons), Math.max(...lats)],
  ]
}
export function project(point: Coordinate, zoom: number) {
  const size = 256 * 2 ** zoom,
    lat = (Math.max(-85.05112878, Math.min(85.05112878, point.lat)) * Math.PI) / 180
  return {
    x: ((point.lon + 180) / 360) * size,
    y: ((1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2) * size,
  }
}
export function unproject(x: number, y: number, zoom: number): Coordinate {
  const size = 256 * 2 ** zoom
  return {
    lon: wrapLongitude((x / size) * 360 - 180),
    lat: (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / size))) * 180) / Math.PI,
  }
}
export function fittedView(points: Coordinate[], width: number, height: number) {
  const bounds = coordinateBounds(points),
    a = project({ lon: bounds[0][0], lat: bounds[0][1] }, 0),
    b = project({ lon: bounds[1][0], lat: bounds[1][1] }, 0)
  const zoom = Math.max(
    0,
    Math.min(
      17,
      Math.floor(
        Math.log2(
          Math.min(
            Math.max(64, width - 128) / Math.max(0.00001, Math.abs(b.x - a.x)),
            Math.max(64, height - 128) / Math.max(0.00001, Math.abs(b.y - a.y)),
          ),
        ),
      ),
    ),
  )
  return { zoom, center: unproject((a.x + b.x) / 2, (a.y + b.y) / 2, 0) }
}
export function screenGroups<T extends { x: number; y: number }>(items: T[], distance = 50): T[][] {
  const groups: T[][] = []
  for (const item of items) {
    const touching = groups.filter((g) =>
      g.some((p) => Math.hypot(p.x - item.x, p.y - item.y) < distance),
    )
    const merged = [item, ...touching.flat()]
    for (const g of touching) groups.splice(groups.indexOf(g), 1)
    groups.push(merged)
  }
  return groups
}
