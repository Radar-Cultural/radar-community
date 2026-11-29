import { requestJson, mutateJson, type PaginatedResponse } from './radar'
export type SiteScope = 'events:sync' | 'events:propose'
export interface SiteCredential {
  id: string
  prefix: string
  scopes: SiteScope[]
  created_at: string
  expires_at: string
  revoked_at: string | null
}
export interface SiteIntegration {
  id: string
  name: string
  domain: string
  status: 'domain_pending' | 'active' | 'revoked' | 'organization_unverified' | 'disabled'
  enabled: boolean
  verified_at: string | null
  revoked_at: string | null
  last_exchange_at: string | null
  last_result: string | null
  dns_record: { type: 'TXT'; name: string; value: string }
  credentials: SiteCredential[]
}
export interface SiteExchange {
  id: string
  created_at: string
  operation: string
  origin_id: string
  result: string
}
export interface CredentialSecret {
  credential: SiteCredential
  token: string
}
export interface CredentialInput {
  scopes: SiteScope[]
  expires_in_days: number
}
const group = (slug: string) => `/me/organizations/${encodeURIComponent(slug)}/integrations/`
const site = (slug: string, id: string) => `${group(slug)}${encodeURIComponent(id)}/`
export const siteIntegrations = (slug: string, page = 1) =>
  requestJson<PaginatedResponse<SiteIntegration>>(`${group(slug)}?page=${page}&page_size=10`)
export const createSite = (slug: string, name: string, domain: string) =>
  mutateJson<SiteIntegration>(group(slug), 'POST', { name, domain })
export const getSite = (slug: string, id: string) => requestJson<SiteIntegration>(site(slug, id))
export const verifySite = (slug: string, id: string) =>
  mutateJson<SiteIntegration>(`${site(slug, id)}verify/`, 'POST')
export const revokeSite = (slug: string, id: string) => mutateJson<void>(site(slug, id), 'DELETE')
export const issueCredential = (slug: string, id: string, input: CredentialInput) =>
  mutateJson<CredentialSecret>(`${site(slug, id)}credentials/`, 'POST', input)
export const revokeCredential = (slug: string, id: string, credential: string) =>
  mutateJson<void>(`${site(slug, id)}credentials/${encodeURIComponent(credential)}/`, 'DELETE')
export const rotateCredential = (
  slug: string,
  id: string,
  credential: string,
  input: CredentialInput,
) =>
  mutateJson<CredentialSecret>(
    `${site(slug, id)}credentials/${encodeURIComponent(credential)}/rotate/`,
    'POST',
    input,
  )
export const siteActivity = (slug: string, id: string, page = 1) =>
  requestJson<PaginatedResponse<SiteExchange>>(
    `${site(slug, id)}activity/?page=${page}&page_size=10`,
  )
