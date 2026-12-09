import type { AdmissionOption } from '../api/radar'

/** The key identifies an editor row only; it never enters the API payload. */
export interface AdmissionEntry {
  key: string
  option: AdmissionOption
}

let nextKey = 0
function entryKey(): string {
  nextKey += 1
  return `admission-${nextKey}`
}

export function emptyAdmissionEntry(): AdmissionEntry {
  return {
    key: entryKey(),
    option: { name: '', price: '', price_currency: '' },
  }
}

export function admissionEntries(options: AdmissionOption[]): AdmissionEntry[] {
  return options.map((option) => ({
    key: entryKey(),
    option: {
      name: option.name,
      price: String(option.price),
      price_currency: option.price_currency,
      ...(option.url ? { url: option.url } : {}),
      ...(option.availability ? { availability: option.availability } : {}),
    },
  }))
}

export function serializeAdmissions(entries: AdmissionEntry[]): AdmissionOption[] {
  return entries.map(({ option }) => {
    const url = option.url?.trim()
    return {
      name: option.name.trim(),
      price: String(option.price).trim(),
      price_currency: option.price_currency.trim().toUpperCase(),
      ...(url ? { url } : {}),
      ...(option.availability ? { availability: option.availability } : {}),
    }
  })
}
