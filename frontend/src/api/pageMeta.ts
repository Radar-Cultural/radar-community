import { t } from '../i18n'
export function setPageMeta(
  title: string,
  description: string,
  robots = document.querySelector('meta[name="robots"]')?.getAttribute('content') ||
    'index, follow',
) {
  title = t(title)
  description = t(description)
  document.title = `${title} | Radar Cultural`
  const canonical = new URL(
    window.location.pathname,
    document.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href ||
      window.location.origin,
  ).href
  const values: Record<string, string> = {
    'meta[name="description"]': description,
    'meta[name="robots"]': robots,
    'meta[property="og:title"]': document.title,
    'meta[property="og:description"]': description,
    'meta[property="og:url"]': canonical,
    'meta[name="twitter:title"]': document.title,
    'meta[name="twitter:description"]': description,
    'meta[property="og:image:alt"]': document.title,
    'meta[name="twitter:image:alt"]': document.title,
  }
  for (const [selector, value] of Object.entries(values)) {
    document.querySelector(selector)?.setAttribute('content', value)
  }
  document.querySelector('link[rel="canonical"]')?.setAttribute('href', canonical)
}
