export interface SecurityProof {
  kind: 'verify' | 'reset'
  token: string
}

// Only memory: no automatic submission, query parameter, redirect or persistent storage.
export function takeSecurityProof(
  hash: string,
  strip: (kind: SecurityProof['kind']) => void,
): SecurityProof | null {
  const kind = hash.startsWith('#verify=') ? 'verify' : hash.startsWith('#reset=') ? 'reset' : null
  if (!kind) return null
  strip(kind)
  const token = new URLSearchParams(hash.slice(1)).get(kind) || ''
  return /^[A-Za-z0-9_-]{43}$/.test(token) ? { kind, token } : null
}
