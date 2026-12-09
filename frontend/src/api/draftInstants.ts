import { DateTime } from 'luxon'

const WALL_FORMAT = "yyyy-MM-dd'T'HH:mm"

type EventInstants = {
  id: string
  starts_at: string
  ends_at?: string | null
  time_zone: string
}

export type DraftInstantSnapshot = {
  eventId: string
  timeZone: string
  localStart: string
  localEnd: string
  originalStart: string
  originalEnd: string | null
}

export type DraftTimeInput = {
  eventId: string | null
  timeZone: string
  localStart: string
  localEnd: string
}

export function captureDraftInstants(event: EventInstants): DraftInstantSnapshot {
  return {
    eventId: event.id,
    timeZone: event.time_zone,
    localStart: DateTime.fromISO(event.starts_at).setZone(event.time_zone).toFormat(WALL_FORMAT),
    localEnd: event.ends_at
      ? DateTime.fromISO(event.ends_at).setZone(event.time_zone).toFormat(WALL_FORMAT)
      : '',
    originalStart: event.starts_at,
    originalEnd: event.ends_at ?? null,
  }
}

function instant(local: string, zone: string): string {
  const value = DateTime.fromISO(local, { zone })
  if (!value.isValid || value.toFormat(WALL_FORMAT) !== local) {
    throw new Error('Revisa la fecha, la hora y la zona horaria del evento.')
  }
  const iso = value.toUTC().toISO()
  if (!iso) throw new Error('No se pudo convertir el horario.')
  return iso
}

function sameDraft(input: DraftTimeInput, snapshot: DraftInstantSnapshot | null): boolean {
  return Boolean(
    snapshot && input.eventId === snapshot.eventId && input.timeZone === snapshot.timeZone,
  )
}

export function resolveDraftStart(
  input: DraftTimeInput,
  snapshot: DraftInstantSnapshot | null,
): string {
  if (snapshot && sameDraft(input, snapshot) && input.localStart === snapshot.localStart) {
    return snapshot.originalStart
  }
  return instant(input.localStart, input.timeZone)
}

export function resolveDraftInstants(
  input: DraftTimeInput,
  snapshot: DraftInstantSnapshot | null,
): { starts_at: string; ends_at: string | null } {
  const starts_at = resolveDraftStart(input, snapshot)
  const ends_at = !input.localEnd
    ? null
    : snapshot &&
        sameDraft(input, snapshot) &&
        input.localEnd === snapshot.localEnd &&
        snapshot.originalEnd
      ? snapshot.originalEnd
      : instant(input.localEnd, input.timeZone)
  return { starts_at, ends_at }
}
