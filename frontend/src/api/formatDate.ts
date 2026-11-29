import { language, t } from '../i18n'
export function formatEventDate(value: string, timeZone: string | null, style: 'long' | 'full') {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  const locale = language.value
  const options: Intl.DateTimeFormatOptions = {
    dateStyle: style,
    timeStyle: 'short',
    timeZone: zone,
  }
  try {
    const label = zone === timeZone || !timeZone ? zone : `${zone} (${t('hora local')})`
    return `${new Intl.DateTimeFormat(locale, options).format(new Date(value))} · ${label}`
  } catch (error) {
    if (!(error instanceof RangeError)) throw error
    return `${new Intl.DateTimeFormat(locale, { ...options, timeZone: 'UTC' }).format(new Date(value))} · UTC`
  }
}

export function formatEventTeaserDate(value: string, timeZone: string | null) {
  const options: Intl.DateTimeFormatOptions = {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone || timeZone || 'UTC',
  }
  try {
    return new Intl.DateTimeFormat(language.value, options).format(new Date(value))
  } catch (error) {
    if (!(error instanceof RangeError)) throw error
    return new Intl.DateTimeFormat(language.value, { ...options, timeZone: 'UTC' }).format(
      new Date(value),
    )
  }
}
