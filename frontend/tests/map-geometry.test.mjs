import { test } from 'node:test'
import assert from 'node:assert/strict'
import { coordinateBounds, fittedView, nearLongitude, project } from '../src/map/geometry.ts'

test('continents use the shortest longitude interval, independent of list order', () => {
  const locations = [
    { lat: 60.26, lon: 25.09 },
    { lat: 19.04, lon: -98.2 },
    { lat: 25.03, lon: 121.57 },
  ]
  const bounds = coordinateBounds(locations)
  assert.ok(Math.abs(bounds[0][0] + 98.2) < 1e-8)
  assert.ok(Math.abs(bounds[1][0] - 121.57) < 1e-8)
  for (const order of [locations.toReversed(), [locations[1], locations[2], locations[0]]])
    assert.deepEqual(coordinateBounds(order), bounds)
})

test('the antimeridian stays compact instead of spanning almost a whole world', () => {
  const bounds = coordinateBounds([
    { lat: -10, lon: 178 },
    { lat: 15, lon: -179 },
  ])
  assert.equal(bounds[1][0] - bounds[0][0], 3)
})

test('an explicit reference preserves the chosen world copy, including zero', () => {
  const points = [
    { lat: 0, lon: 178 },
    { lat: 1, lon: -179 },
  ]
  assert.deepEqual(coordinateBounds(points, 179), [
    [178, 0],
    [181, 1],
  ])
  assert.deepEqual(coordinateBounds(points, 0), [
    [-179, 0],
    [178, 1],
  ])
})

test('single and empty bounds remain finite', () => {
  assert.deepEqual(coordinateBounds([]), [
    [0, 0],
    [0, 0],
  ])
  assert.deepEqual(coordinateBounds([{ lat: 20, lon: 30 }]), [
    [30, 20],
    [30, 20],
  ])
})

test('the compatible portrait fit contains every location across continents', () => {
  const points = [
    { lat: 60.26, lon: 25.09 },
    { lat: 19.04, lon: -98.2 },
    { lat: 25.03, lon: 121.57 },
  ]
  const width = 351,
    height = 478,
    view = fittedView(points, width, height)
  const center = project(view.center, view.zoom)
  for (const p of points) {
    const screen = project({ ...p, lon: nearLongitude(p.lon, view.center.lon) }, view.zoom)
    assert.ok(Math.abs(screen.x - center.x) < width / 2 - 32)
    assert.ok(Math.abs(screen.y - center.y) < height / 2 - 32)
  }
})
