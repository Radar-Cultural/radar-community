import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DateTime } from 'luxon'
import {
  captureDraftInstants,
  resolveDraftInstants,
  resolveDraftStart,
} from '../src/api/draftInstants.ts'

const original = {
  id: 'fictitious-event-a',
  starts_at: '2027-03-10T19:00:33.123456+00:00',
  ends_at: '2027-03-10T20:30:33.654321+00:00',
  time_zone: 'Europe/Paris',
}

function input(snapshot, overrides = {}) {
  return {
    eventId: snapshot.eventId,
    timeZone: snapshot.timeZone,
    localStart: snapshot.localStart,
    localEnd: snapshot.localEnd,
    ...overrides,
  }
}

test('a title-only edit retains both exact API instants, including microseconds', () => {
  const snapshot = captureDraftInstants(original)
  assert.equal(snapshot.localStart, '2027-03-10T20:00')
  assert.equal(snapshot.localEnd, '2027-03-10T21:30')
  assert.deepEqual(resolveDraftInstants(input(snapshot), snapshot), {
    starts_at: original.starts_at,
    ends_at: original.ends_at,
  })
  assert.equal(resolveDraftStart(input(snapshot), snapshot), original.starts_at)
})

test('changing only one wall time does not rewrite the other instant', () => {
  const snapshot = captureDraftInstants(original)
  const movedStart = resolveDraftInstants(
    input(snapshot, { localStart: '2027-03-10T20:45' }),
    snapshot,
  )
  assert.equal(movedStart.starts_at, '2027-03-10T19:45:00.000Z')
  assert.equal(movedStart.ends_at, original.ends_at)

  const movedEnd = resolveDraftInstants(input(snapshot, { localEnd: '2027-03-10T22:15' }), snapshot)
  assert.equal(movedEnd.starts_at, original.starts_at)
  assert.equal(movedEnd.ends_at, '2027-03-10T21:15:00.000Z')
})

test('an explicit zone change converts both wall times; another event cannot reuse the snapshot', () => {
  const snapshot = captureDraftInstants(original)
  const changedZone = resolveDraftInstants(
    input(snapshot, { timeZone: 'America/New_York' }),
    snapshot,
  )
  assert.notEqual(changedZone.starts_at, original.starts_at)
  assert.notEqual(changedZone.ends_at, original.ends_at)
  assert.equal(
    DateTime.fromISO(changedZone.starts_at).setZone('America/New_York').toFormat('HH:mm'),
    '20:00',
  )
  assert.equal(
    DateTime.fromISO(changedZone.ends_at).setZone('America/New_York').toFormat('HH:mm'),
    '21:30',
  )

  const anotherEvent = resolveDraftInstants(
    input(snapshot, { eventId: 'fictitious-event-b' }),
    snapshot,
  )
  assert.notEqual(anotherEvent.starts_at, original.starts_at)
  assert.notEqual(anotherEvent.ends_at, original.ends_at)
  assert.equal(DateTime.fromISO(anotherEvent.starts_at).toUTC().toFormat('HH:mm'), '19:00')
})

test('blank end remains null, clearing an end is explicit, and a new draft has no original', () => {
  const snapshot = captureDraftInstants(original)
  assert.deepEqual(resolveDraftInstants(input(snapshot, { localEnd: '' }), snapshot), {
    starts_at: original.starts_at,
    ends_at: null,
  })
  const withoutEnd = captureDraftInstants({ ...original, ends_at: null })
  assert.equal(resolveDraftInstants(input(withoutEnd), withoutEnd).ends_at, null)

  const newDraft = resolveDraftInstants(input(snapshot, { eventId: null, localEnd: '' }), null)
  assert.equal(newDraft.ends_at, null)
  assert.notEqual(newDraft.starts_at, original.starts_at)
  assert.equal(DateTime.fromISO(newDraft.starts_at).toUTC().toFormat('HH:mm'), '19:00')
})

test('both sides of a DST fold preserve their original offset and precision', () => {
  for (const originalStart of [
    '2026-11-01T05:30:33.123456+00:00',
    '2026-11-01T06:30:33.123456+00:00',
  ]) {
    const snapshot = captureDraftInstants({
      id: 'fictitious-fold',
      starts_at: originalStart,
      ends_at: null,
      time_zone: 'America/New_York',
    })
    assert.equal(snapshot.localStart, '2026-11-01T01:30')
    assert.equal(resolveDraftStart(input(snapshot), snapshot), originalStart)
  }
})

test('edited or new wall times still reject nonexistent local time and invalid zone', () => {
  const snapshot = captureDraftInstants(original)
  assert.throws(
    () =>
      resolveDraftInstants(
        input(snapshot, { timeZone: 'America/New_York', localStart: '2026-03-08T02:30' }),
        snapshot,
      ),
    /Revisa la fecha/,
  )
  assert.throws(
    () => resolveDraftInstants(input(snapshot, { timeZone: 'Mars/Phobos' }), snapshot),
    /Revisa la fecha/,
  )
})
