import { requestJson, mutateJson, type CulturalOrganization, type PaginatedResponse } from './radar'
export type OrganizationRequestKind = 'create' | 'claim'
export interface OrganizationRequestContent {
  name?: string
  description?: string
  website?: string
  affiliation?: string
  evidence_urls?: string[]
}
export interface OwnOrganizationRequest {
  id: string
  kind: OrganizationRequestKind
  state: 'draft' | 'submitted' | 'approved' | 'rejected' | 'withdrawn' | 'expired'
  organization_id: string | null
  name: string
  description: string
  website: string
  affiliation: string
  evidence_urls: string[]
  organization: CulturalOrganization | null
  feedback: string
  created_at: string
  updated_at: string
  submitted_at: string | null
  expires_at: string | null
  closed_at: string | null
}
const base = '/me/organization-requests/'
export const ownOrganizationRequests = (page = 1) =>
  requestJson<PaginatedResponse<OwnOrganizationRequest>>(`${base}?page=${page}&page_size=5`)
export const createOrganizationRequest = (
  input: OrganizationRequestContent & { kind: OrganizationRequestKind; organization_id?: string },
) => mutateJson<OwnOrganizationRequest>(base, 'POST', input)
export const editOrganizationRequest = (id: string, input: OrganizationRequestContent) =>
  mutateJson<OwnOrganizationRequest>(`${base}${encodeURIComponent(id)}/`, 'PATCH', input)
export const submitOrganizationRequest = (id: string) =>
  mutateJson<OwnOrganizationRequest>(`${base}${encodeURIComponent(id)}/submit/`, 'POST', {
    confirms_accuracy: true,
    confirms_authority: true,
  })
export const withdrawOrganizationRequest = (id: string) =>
  mutateJson<void>(`${base}${encodeURIComponent(id)}/`, 'DELETE')
