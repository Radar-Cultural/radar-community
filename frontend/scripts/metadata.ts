import type { Plugin } from 'vite'
const labels: Record<string, string> = {
  '/': 'La cultura está en todas partes',
  '/agenda/': 'Agenda cultural',
  '/mapa/': 'Mapa cultural',
  '/organizaciones/': 'Organizaciones culturales',
  '/cuenta/': 'Tu cuenta',
  '/publicar/': 'Comparte un evento',
  '/widgets/': 'Widgets culturales',
  '/colaborar/': 'Colaborar',
  '/embed/': 'Widget cultural',
  '/privacidad/': 'Aviso de privacidad',
  '/terminos/': 'Términos y condiciones',
  '/codigo-de-conducta/': 'Código de conducta',
}
export function pageMetadata(origin: string, development: boolean): Plugin {
  return {
    name: 'radar-page-metadata',
    transformIndexHtml: {
      order: 'post',
      handler(html, context) {
        const path = context.path.replace(/index\.html$/, '')
        const title = `${labels[path] || 'Radar Cultural'} | Radar Cultural`
        const description =
          html.match(/<meta\s+name="description"\s+content="([^"]*)"\s*\/>/s)?.[1] ||
          'Descubre eventos, experiencias y espacios culturales'
        const canonical = `${origin}${path}`
        const key = path === '/' ? 'inicio' : path.split('/')[1]
        const image = `${origin}${development ? '' : '/backend'}/og/${key}.png?v=20261129-2`
        html = html
          .replace(/<title>.*?<\/title>/s, `<title>${title}</title>`)
          .replace(/<meta\s+(?:property="og:[^"]+"|name="twitter:[^"]+")[^>]*>/gs, '')
          .replace(/<link\s+rel="canonical"[^>]*>/gs, '')
          .replace(/<link\s+rel="preload"\s+as="image"[^>]*>/gs, '')
          .replace(/initial-scale=1.0/g, 'initial-scale=1.0, viewport-fit=cover')
          .replace(/#f5f4ef/g, '#faf8f5')
          .replace(/#171c1b/g, '#0b0a0f')
        if (['/cuenta/', '/embed/'].includes(path))
          html = html.replace(
            /name="robots" content="[^"]*"/,
            'name="robots" content="noindex, nofollow"',
          )
        const tags = [
          ...(path === '/'
            ? [
                {
                  tag: 'script',
                  attrs: { type: 'application/ld+json' },
                  children: JSON.stringify({
                    '@context': 'https://schema.org',
                    '@type': 'WebSite',
                    '@id': `${origin}/#website`,
                    name: 'Radar Cultural',
                    url: `${origin}/`,
                    inLanguage: 'es-MX',
                    description:
                      'Descubre y difunde eventos culturales con datos abiertos y fuentes revisadas.',
                  }).replace(/</g, '\\u003c'),
                },
              ]
            : []),
          {
            tag: 'link',
            attrs: {
              rel: 'service-desc',
              type: 'application/yaml',
              href: `${origin}/backend/openapi.yaml`,
            },
          },
          {
            tag: 'link',
            attrs: {
              rel: 'alternate',
              type: 'application/ld+json',
              href: `${origin}/backend/platform.jsonld`,
            },
          },
          { tag: 'link', attrs: { rel: 'canonical', href: canonical } },
          { tag: 'link', attrs: { rel: 'manifest', href: '/manifest.webmanifest' } },
          {
            tag: 'link',
            attrs: {
              rel: 'apple-touch-icon',
              sizes: '180x180',
              href: '/icons/apple-touch-icon.png',
            },
          },
          {
            tag: 'link',
            attrs: {
              rel: 'icon',
              type: 'image/png',
              sizes: '32x32',
              href: '/icons/favicon-32.png',
            },
          },
          { tag: 'meta', attrs: { name: 'apple-mobile-web-app-title', content: 'Radar Cultural' } },
          ...Object.entries({
            'og:type': 'website',
            'og:locale': 'es_MX',
            'og:site_name': 'Radar Cultural',
            'og:title': title,
            'og:description': description,
            'og:url': canonical,
            'og:image': image,
            'og:image:secure_url': image,
            'og:image:type': 'image/png',
            'og:image:width': '1200',
            'og:image:height': '630',
            'og:image:alt': title,
          }).map(([property, content]) => ({ tag: 'meta', attrs: { property, content } })),
          ...Object.entries({
            'twitter:card': 'summary_large_image',
            'twitter:title': title,
            'twitter:description': description,
            'twitter:image': image,
            'twitter:image:alt': title,
          }).map(([name, content]) => ({ tag: 'meta', attrs: { name, content } })),
        ]
        return { html, tags }
      },
    },
  }
}
