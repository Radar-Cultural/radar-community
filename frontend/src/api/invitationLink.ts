const valid = (token: string) => /^[A-Za-z0-9_-]{32,128}$/.test(token)

export function invitationLink(origin: string, token: string): string {
  if (!valid(token)) throw new Error('Código de invitación inválido.')
  const url = new URL('/cuenta/', origin)
  url.hash = `invite=${token}`
  return url.href
}

// No request, automatic acceptance, or persistent storage. Strip even malformed invite hashes.
export function takeInvitation(hash: string, strip: () => void): string {
  if (!hash.startsWith('#invite=')) return ''
  strip()
  const token = new URLSearchParams(hash.slice(1)).get('invite') || ''
  return valid(token) ? token : ''
}
