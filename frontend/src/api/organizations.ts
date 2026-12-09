import { requestJson, type CulturalOrganization, type PaginatedResponse } from './radar'

export function searchOrganizations(q: string, page: number, signal?: AbortSignal) {
  const query = new URLSearchParams({ q, page: String(page), page_size: '12' })
  return requestJson<PaginatedResponse<CulturalOrganization>>(
    `/organizations/?${query}`,
    signal,
    'omit',
  )
}
