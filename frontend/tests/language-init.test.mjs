import { test } from 'node:test'
import assert from 'node:assert/strict'
import { register } from 'node:module'

// Load Vue before exposing the small document double: runtime-dom initializes at import time.
await import('vue')
register('./language-json-loader.mjs', import.meta.url)

function browser({ cookie = '', lang = 'es', protocol = 'https:' } = {}) {
  const listeners = new Map()
  const events = []
  const cookieWrites = []
  const selects = []
  let currentCookie = cookie
  let reloads = 0
  class LanguageSelect {
    constructor(value) {
      this.name = 'language'
      this.value = value
    }
  }
  globalThis.HTMLSelectElement = LanguageSelect
  globalThis.document = {
    documentElement: { lang },
    get cookie() {
      return currentCookie
    },
    set cookie(value) {
      cookieWrites.push(value)
      currentCookie = value
    },
    addEventListener(type, listener) {
      listeners.set(type, [...(listeners.get(type) || []), listener])
    },
    querySelectorAll(selector) {
      assert.equal(selector, 'select[name=language]')
      return selects
    },
  }
  globalThis.location = {
    protocol,
    reload() {
      reloads++
    },
  }
  globalThis.window = {
    dispatchEvent(event) {
      events.push(event.type)
    },
  }
  globalThis.Event = class {
    constructor(type) {
      this.type = type
    }
  }
  return {
    listeners,
    events,
    cookieWrites,
    selects,
    LanguageSelect,
    get reloads() {
      return reloads
    },
    async change(select) {
      return Promise.all(
        (listeners.get('change') || []).map((listener) => listener({ target: select })),
      )
    },
  }
}

test('two EN-US entrypoints share one locale load and one set of listeners', async () => {
  const page = browser({ lang: 'en-US' })
  const i18n = await import('../src/i18n/index.ts?case=shared')
  const first = i18n.initLanguage('en-US')
  const second = i18n.initLanguage('fr-FR')
  assert.strictEqual(second, first)
  assert.equal(await first, true)
  assert.equal(i18n.language.value, 'en')
  assert.equal(i18n.t('Agenda'), 'Events')
  assert.equal(globalThis.document.documentElement.lang, 'en')
  assert.equal(page.listeners.get('change')?.length, 1)
  assert.equal(page.listeners.get('toggle')?.length, 1)
  assert.deepEqual(page.events, ['radar-language-change'])
  assert.equal(page.cookieWrites.length, 1)
  assert.match(page.cookieWrites[0], /^django_language=en;/)
})

test('SPA default initialization preserves an existing French cookie', async () => {
  const page = browser({ cookie: 'django_language=fr', lang: 'es' })
  const i18n = await import('../src/i18n/index.ts?case=cookie-fr')
  assert.equal(await i18n.initLanguage(), true)
  assert.equal(i18n.language.value, 'fr')
  assert.equal(i18n.t('Mapa'), 'Carte')
  assert.equal(globalThis.document.documentElement.lang, 'fr')
  assert.match(page.cookieWrites[0], /^django_language=fr;/)
  assert.equal(page.listeners.get('change')?.length, 1)
})

test('failed English chunk returns false and Spanish source text without rewriting SSR lang', async () => {
  const page = browser({ lang: 'en' })
  const i18n = await import('../src/i18n/index.ts?case=initial-fail&block=en')
  assert.equal(await i18n.initLanguage('en-US'), false)
  assert.equal(i18n.language.value, 'es')
  assert.equal(i18n.t('Mapa'), 'Mapa')
  assert.equal(globalThis.document.documentElement.lang, 'en')
  assert.equal(globalThis.document.cookie, '')
  assert.deepEqual(page.events, [])
  assert.equal(page.listeners.get('change')?.length, 1)
  assert.equal(page.listeners.get('toggle')?.length, 1)
})

test('failed language selection does not reload or leak rejection; later valid choice works', async () => {
  const page = browser({ lang: 'es' })
  const i18n = await import('../src/i18n/index.ts?case=change-fail&block=en')
  assert.equal(await i18n.initLanguage('es'), true)
  const select = new page.LanguageSelect('en')
  page.selects.push(select)
  await page.change(select)
  assert.equal(select.value, 'es')
  assert.equal(page.reloads, 0)
  assert.equal(i18n.language.value, 'es')
  assert.equal(globalThis.document.documentElement.lang, 'es')

  select.value = 'fr'
  await page.change(select)
  assert.equal(i18n.language.value, 'fr')
  assert.equal(i18n.t('Mapa'), 'Carte')
  assert.equal(globalThis.document.documentElement.lang, 'fr')
  assert.equal(page.reloads, 1)
  assert.match(page.cookieWrites.at(-1), /^django_language=fr;/)
})
