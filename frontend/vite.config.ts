import { defineConfig, loadEnv } from 'vite'
import { resolve } from 'node:path'
import vue from '@vitejs/plugin-vue'
import { pageMetadata } from './scripts/metadata.ts'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    plugins: [
      vue(),
      pageMetadata(env.VITE_SITE_ORIGIN || 'https://radarcultural.mx', mode === 'development'),
    ],
    server: {
      proxy: {
        '/og/': { target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000', changeOrigin: false },
        '/api': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
        '^/organizaciones/[^/]+/': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
        '/eventos/': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
        '/backend-static/': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
        '/sitemap-': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
        '/sitemap.xml': {
          target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: false,
        },
      },
    },
    build: {
      target: 'es2022',
      manifest: true,
      rollupOptions: {
        input: {
          'account-tools': resolve(process.cwd(), 'src/detailTools.ts'),
          'event-map': resolve(process.cwd(), 'src/detailMap.ts'),
          home: resolve(process.cwd(), 'index.html'),
          colaborar: resolve(process.cwd(), 'colaborar/index.html'),
          agenda: resolve(process.cwd(), 'agenda/index.html'),
          organizaciones: resolve(process.cwd(), 'organizaciones/index.html'),
          mapa: resolve(process.cwd(), 'mapa/index.html'),
          cuenta: resolve(process.cwd(), 'cuenta/index.html'),
          publicar: resolve(process.cwd(), 'publicar/index.html'),
          widgets: resolve(process.cwd(), 'widgets/index.html'),
          embed: resolve(process.cwd(), 'embed/index.html'),
          privacidad: resolve(process.cwd(), 'privacidad/index.html'),
          terminos: resolve(process.cwd(), 'terminos/index.html'),
          conducta: resolve(process.cwd(), 'codigo-de-conducta/index.html'),
        },
      },
    },
  }
})
