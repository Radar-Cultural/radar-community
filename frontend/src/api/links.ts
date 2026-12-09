/** Same-origin production portal; local development can point at its own Django server. */
export const backendPortal = ['radarcultural.mx', 'test.radarcultural.mx'].includes(
  window.location.hostname,
)
  ? '/backend/'
  : import.meta.env.VITE_BACKEND_PORTAL_URL || 'http://127.0.0.1:8000/'

/** Navigation only: the optional Django service checks identity and organization access. */
export const institutionalPortal = `${backendPortal.replace(/\/+$/, '')}/institutional/`
