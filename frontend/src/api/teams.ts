import { requestJson, mutateJson, type PaginatedResponse } from './radar'
export interface Membership {
  id: string
  user_id: string
  public_name: string
  role: 'admin' | 'editor'
  active: boolean
  organization: { id: string; slug: string; name: string; verified: boolean }
}
export interface Invitation {
  id: string
  token: string
  expires_at: string
  delivery_status: 'manual' | 'queued'
}
export interface TeamInvitation {
  id: string
  email: string
  role: 'admin' | 'editor'
  expires_at: string
  state: 'pending' | 'expired' | 'accepted' | 'revoked'
  delivery_status: 'manual' | 'queued' | 'processing' | 'accepted' | 'failed' | 'cancelled'
}
const group = (slug: string) => `/organizations/${encodeURIComponent(slug)}`
export const ownOrganizations = (page = 1) =>
  requestJson<PaginatedResponse<Membership>>(`/me/organizations/?page=${page}&page_size=20`)
export const organizationMembers = (slug: string, page = 1) =>
  requestJson<PaginatedResponse<Membership>>(`${group(slug)}/members/?page=${page}&page_size=20`)
export const organizationInvitations = (slug: string, page = 1) =>
  requestJson<PaginatedResponse<TeamInvitation>>(
    `${group(slug)}/invitations/?page=${page}&page_size=20`,
  )
export const inviteMember = (
  slug: string,
  email: string,
  role: 'admin' | 'editor',
  delivery: 'manual' | 'email' = 'manual',
) => mutateJson<Invitation>(`${group(slug)}/invitations/`, 'POST', { email, role, delivery })
export const acceptInvitation = (token: string) =>
  mutateJson<Membership>('/organization-invitations/accept/', 'POST', { token })
export const revokeInvitation = (slug: string, id: string) =>
  mutateJson<void>(`${group(slug)}/invitations/${encodeURIComponent(id)}/`, 'DELETE')
export const changeMember = (slug: string, id: string, action: 'promote' | 'demote' | 'revoke') =>
  mutateJson<Membership>(`${group(slug)}/members/${encodeURIComponent(id)}/`, 'PATCH', { action })
export const leaveOrganization = (slug: string) => mutateJson<void>(`${group(slug)}/leave/`, 'POST')
