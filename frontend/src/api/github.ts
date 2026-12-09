export const repository = 'Radar-Cultural/radar-community'
export const repositoryUrl = `https://github.com/${repository}`
const api = `https://api.github.com/repos/${repository}`
export interface GithubLabel {
  name: string
  color: string
}
export interface GithubIssue {
  id: number
  number: number
  title: string
  state: 'open' | 'closed'
  html_url: string
  updated_at: string
  labels: GithubLabel[]
  pull_request?: unknown
}
export interface GithubRepo {
  full_name: string
  description: string | null
  private: boolean
  archived: boolean
  default_branch: string
  stargazers_count: number
  forks_count: number
  open_issues_count: number
  pushed_at: string | null
  html_url: string
  license: { name: string; spdx_id: string } | null
}
export interface GithubRelease {
  id: number
  name: string | null
  tag_name: string
  html_url: string
  published_at: string | null
  prerelease: boolean
  draft: boolean
}
export interface GithubRun {
  id: number
  name: string
  status: string
  conclusion: string | null
  html_url: string
  updated_at: string
}
export class GithubReadError extends Error {
  constructor(
    public readonly status: number,
    public readonly resetAt: number | null,
    limited = false,
  ) {
    super(
      limited
        ? 'GitHub ha limitado las consultas. Espera antes de actualizar.'
        : 'No se pudo consultar GitHub. Revisa la conexión e inténtalo de nuevo.',
    )
  }
}
async function read<T>(path: string, signal: AbortSignal): Promise<{ data: T; hasNext: boolean }> {
  const response = await fetch(`${api}${path}`, {
    signal,
    credentials: 'omit',
    headers: { Accept: 'application/vnd.github+json' },
  })
  if (!response.ok) {
    const limited = response.status === 429 || response.headers.get('x-ratelimit-remaining') === '0'
    const reset = limited ? Number(response.headers.get('x-ratelimit-reset')) * 1000 || null : null
    throw new GithubReadError(response.status, reset, limited)
  }
  return {
    data: (await response.json()) as T,
    hasNext: Boolean(
      response.headers
        .get('link')
        ?.split(',')
        .some((link) => link.includes('rel="next"')),
    ),
  }
}
export async function githubIssues(
  state: 'open' | 'closed' | 'all',
  page: number,
  signal: AbortSignal,
) {
  const query = new URLSearchParams({
    state,
    sort: 'updated',
    direction: 'desc',
    per_page: '30',
    page: String(page),
  })
  const result = await read<GithubIssue[]>(`/issues?${query}`, signal)
  if (!Array.isArray(result.data)) throw new Error('Respuesta de GitHub no disponible')
  return { ...result, data: result.data.filter((item) => !item.pull_request) }
}
export async function githubRepo(signal: AbortSignal) {
  const result = await read<GithubRepo>('', signal)
  if (typeof result.data.full_name !== 'string')
    throw new Error('Respuesta de GitHub no disponible')
  return result.data
}
export async function githubReleases(signal: AbortSignal) {
  const result = await read<GithubRelease[]>('/releases?per_page=5', signal)
  if (!Array.isArray(result.data)) throw new Error('Respuesta de GitHub no disponible')
  return result.data.filter((item) => !item.draft)
}
export async function githubChecks(signal: AbortSignal) {
  const result = await read<{ workflow_runs: GithubRun[] }>('/actions/runs?per_page=1', signal)
  return result.data.workflow_runs?.[0] || null
}
export function publicGithubLink(url: string, fallback = repositoryUrl) {
  try {
    const parsed = new URL(url)
    return parsed.origin === 'https://github.com' && parsed.pathname.startsWith(`/${repository}/`)
      ? parsed.href
      : fallback
  } catch {
    return fallback
  }
}
export function githubDate(
  value: string | null,
  locale = 'es-MX',
  unavailable = 'Fecha no disponible',
) {
  if (!value || !Number.isFinite(new Date(value).valueOf())) return unavailable
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}
