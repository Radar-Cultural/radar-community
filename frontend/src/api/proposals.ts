import { requestJson, mutateJson, type PaginatedResponse } from './radar'
export type ProposalKind = 'suggestion' | 'proposal'
export interface PublicProposal {
  id: string
  kind: ProposalKind
  title: string
  body: string
  links: string[]
  state: 'draft' | 'submitted' | 'public' | 'withdrawn'
  github_issue_url: string | null
  published_at: string | null
  updated_at: string
}
export interface OwnProposal extends PublicProposal {
  created_at: string
  submitted_at: string | null
  withdrawn_at: string | null
}
export interface ProposalInput {
  kind: ProposalKind
  title: string
  body: string
  links: string[]
}
export const publicProposals = (kind: ProposalKind, page = 1) =>
  requestJson<PaginatedResponse<PublicProposal>>(
    `/proposals/?kind=${kind}&page=${page}&page_size=10`,
    undefined,
    'omit',
  )
export const ownProposals = (kind: ProposalKind, page = 1) =>
  requestJson<PaginatedResponse<OwnProposal>>(
    `/me/proposals/?kind=${kind}&page=${page}&page_size=10`,
  )
export const createProposal = (input: ProposalInput) =>
  mutateJson<OwnProposal>('/me/proposals/', 'POST', input)
export const editProposal = (id: string, input: Partial<ProposalInput>) =>
  mutateJson<OwnProposal>(`/me/proposals/${encodeURIComponent(id)}/`, 'PATCH', input)
export const discardProposal = (id: string) =>
  mutateJson<void>(`/me/proposals/${encodeURIComponent(id)}/`, 'DELETE')
export const submitProposal = (id: string) =>
  mutateJson<OwnProposal>(`/me/proposals/${encodeURIComponent(id)}/submit/`, 'POST', {
    confirms_publication: true,
    confirms_conduct: true,
  })
export const withdrawProposal = (id: string) =>
  mutateJson<OwnProposal>(`/me/proposals/${encodeURIComponent(id)}/withdraw/`, 'POST')
