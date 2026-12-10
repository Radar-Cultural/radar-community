/* global document, localStorage, getComputedStyle, innerWidth, innerHeight, devicePixelRatio, visualViewport */
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import process from 'node:process'
import { createRequire } from 'node:module'
import { URL } from 'node:url'
import console from 'node:console'
import { Buffer } from 'node:buffer'

// Optional browser harness; deliberately separate from the dependency-free Node suite.
const require = createRequire(import.meta.url)
const { chromium } = require(process.env.RADAR_PLAYWRIGHT_MODULE || 'playwright')
const origin = new URL(process.env.RADAR_BASE_URL || 'http://127.0.0.1:5198')
assert(['127.0.0.1', 'localhost'].includes(origin.hostname), 'Use only a local review server')
const evidence = process.env.RADAR_EVIDENCE_DIR
if (evidence) fs.mkdirSync(evidence, { recursive: true })
const executablePath = process.env.RADAR_BROWSER_EXECUTABLE || undefined
const labels = {
  es: ['Abrir menú', 'Cerrar menú'],
  en: ['Open menu', 'Close menu'],
  fr: ['Ouvrir le menu', 'Fermer le menu'],
  pt: ['Abrir menu', 'Fechar menu'],
}
const rows = []
async function captureViewport(page, filename) {
  // Playwright's CSS clip truncates native browser zoom with viewport:null.
  const session = await page.context().newCDPSession(page)
  try {
    const { data } = await session.send('Page.captureScreenshot', {
      format: 'png',
      captureBeyondViewport: false,
      fromSurface: true,
    })
    fs.writeFileSync(filename, Buffer.from(data, 'base64'))
  } finally {
    await session.detach()
  }
}
async function assertFocusVisible(page) {
  const visible = await page.evaluate(() => {
    const node = document.activeElement
    const rect = node.getBoundingClientRect()
    let left = Math.max(0, rect.left),
      right = Math.min(innerWidth, rect.right)
    let top = Math.max(0, rect.top),
      bottom = Math.min(innerHeight, rect.bottom)
    for (let parent = node.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent),
        bounds = parent.getBoundingClientRect()
      if (/auto|scroll|hidden|clip/.test(style.overflowX)) {
        left = Math.max(left, bounds.left + parent.clientLeft)
        right = Math.min(right, bounds.left + parent.clientLeft + parent.clientWidth)
      }
      if (/auto|scroll|hidden|clip/.test(style.overflowY)) {
        top = Math.max(top, bounds.top + parent.clientTop)
        bottom = Math.min(bottom, bounds.top + parent.clientTop + parent.clientHeight)
      }
    }
    const hit = document.elementFromPoint((left + right) / 2, (top + bottom) / 2)
    return right > left && bottom > top && (hit === node || node.contains(hit))
  })
  assert(visible, 'Focused control is fully clipped or covered')
}
async function prepare(context, locale, theme) {
  await context.addCookies([{ name: 'django_language', value: locale, url: origin.origin }])
  await context.addInitScript((value) => localStorage.setItem('radar-theme', value), theme)
  await context.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== origin.origin) return route.abort()
    if (url.pathname.startsWith('/api/')) {
      assert.equal(route.request().method(), 'GET', 'Navigation must not write to an API')
      return route.fulfill({
        json: url.pathname.includes('capabilities')
          ? { registration_enabled: false, contributions_enabled: false, legal: null }
          : { count: 0, results: [], next: null, previous: null },
      })
    }
    return route.continue()
  })
}
async function flow(page, locale, screenshot) {
  const errors = []
  const onError = (error) => errors.push(error.message)
  page.on('pageerror', onError)
  try {
    await page.goto(new URL('/codigo-de-conducta/', origin).href, { waitUntil: 'networkidle' })
    await page.locator('h1').waitFor()
    await page.evaluate(() => document.fonts.ready)
    await page.keyboard.press('Tab')
    assert(await page.locator('.skip-link').evaluate((node) => node === document.activeElement))
    const button = page.locator('.menu-toggle')
    const mobile = await button.isVisible()
    if (mobile) {
      assert.equal(await button.getAttribute('aria-label'), labels[locale][0])
      for (let i = 0; i < 12; i++) {
        if (await button.evaluate((node) => node === document.activeElement)) break
        await page.keyboard.press('Tab')
      }
      assert(await button.evaluate((node) => node === document.activeElement))
      await page.keyboard.press('Enter')
      await page.waitForFunction(
        () => document.activeElement === document.querySelector('.site-nav a[href]'),
        null,
        { timeout: 2000 },
      )
      assert.equal(await button.getAttribute('aria-expanded'), 'true')
      assert.equal(await button.getAttribute('aria-label'), labels[locale][1])
      assert(await page.getByRole('button', { name: labels[locale][1], exact: true }).isVisible())
      const first = page.locator('.site-nav a').first()
      assert.equal(await first.getAttribute('href'), '/agenda/')
      const outline = await first.evaluate((node) => ({
        style: getComputedStyle(node).outlineStyle,
        width: getComputedStyle(node).outlineWidth,
      }))
      assert.notEqual(outline.style, 'none')
      assert(parseFloat(outline.width) > 0)
      await assertFocusVisible(page)
      if (screenshot) await captureViewport(page, screenshot)
      await page.keyboard.press('Tab')
      assert(
        await page
          .locator('.site-nav a')
          .nth(1)
          .evaluate((node) => node === document.activeElement),
      )
      await assertFocusVisible(page)
      await page.keyboard.press('Escape')
      assert.equal(await button.getAttribute('aria-expanded'), 'false')
      assert(await button.evaluate((node) => node === document.activeElement))
      await page.keyboard.press('Enter')
      await page.waitForFunction(
        () => document.activeElement === document.querySelector('.site-nav a'),
      )
      const links = await page.locator('.site-nav a').count()
      for (let i = 0; i < links; i++) await page.keyboard.press('Tab')
      assert(
        await page
          .locator('.mobile-preferences')
          .evaluate((node) => node === document.activeElement),
      )
      await page.keyboard.press('Enter')
      await page.locator('.display-dialog').waitFor({ state: 'visible' })
      assert(
        await page
          .locator('.display-dialog select[name=language]')
          .evaluate((node) => node === document.activeElement),
      )
      await assertFocusVisible(page)
      await page.keyboard.press('Escape')
      assert(
        await page.locator('.display-trigger').evaluate((node) => node === document.activeElement),
      )
      assert.equal(await button.getAttribute('aria-expanded'), 'false')
      await button.click()
      await page.locator('.site-nav--open').waitFor()
      // The dropdown intentionally covers the heading. Click the page margin instead.
      await page.mouse.click(1, 1)
      assert.equal(await button.getAttribute('aria-expanded'), 'false')
      await button.focus()
      await page.keyboard.press('Enter')
      await page.waitForFunction(
        () => document.activeElement === document.querySelector('.site-nav a'),
      )
      for (let i = 0; i < 14; i++) {
        await page.keyboard.press('Tab')
        if ((await button.getAttribute('aria-expanded')) === 'false') break
      }
      assert.equal(await button.getAttribute('aria-expanded'), 'false')
      assert(
        await page.evaluate(
          () => !document.querySelector('.site-header').contains(document.activeElement),
        ),
      )
    } else {
      await page.keyboard.press('Tab')
      await page.keyboard.press('Tab')
      assert(
        await page
          .locator('.site-nav a')
          .first()
          .evaluate((node) => node === document.activeElement),
      )
      assert.equal(await page.locator('.site-nav a[href="/agenda/"]').count(), 1)
      await assertFocusVisible(page)
      if (screenshot) await captureViewport(page, screenshot)
    }
    const metrics = await page.evaluate(() => ({
      width: innerWidth,
      height: innerHeight,
      dpr: devicePixelRatio,
      scrollWidth: document.documentElement.scrollWidth,
      scale: visualViewport.scale,
      cssZoom: getComputedStyle(document.documentElement).zoom,
    }))
    assert(metrics.scrollWidth <= metrics.width + 1, 'Horizontal page overflow')
    assert.deepEqual(errors, [])
    return { locale, mobile, metrics }
  } finally {
    page.off('pageerror', onError)
  }
}
const browser = await chromium.launch({ executablePath, args: ['--no-sandbox'] })
try {
  for (const locale of Object.keys(labels))
    for (const width of [1440, 768, 390, 320])
      for (const theme of ['light', 'dark']) {
        const context = await browser.newContext({
          viewport: { width, height: width === 768 ? 1024 : 900 },
          reducedMotion: 'reduce',
        })
        try {
          await prepare(context, locale, theme)
          const page = await context.newPage()
          const screenshot =
            evidence && locale === 'en'
              ? path.join(evidence, `navigation-${width}-${theme}.png`)
              : undefined
          rows.push({ kind: 'viewport', width, theme, ...(await flow(page, locale, screenshot)) })
        } finally {
          await context.close()
        }
      }
} finally {
  await browser.close()
}
for (const factor of [1, 2, 4])
  for (const theme of ['light', 'dark']) {
    const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-navigation-zoom-'))
    fs.mkdirSync(path.join(profile, 'Default'))
    fs.writeFileSync(
      path.join(profile, 'Default', 'Preferences'),
      JSON.stringify({
        partition: { default_zoom_level: { x: Math.log(factor) / Math.log(1.2) } },
      }),
    )
    let context
    try {
      console.log(JSON.stringify({ starting: 'native_zoom', factor, theme }))
      context = await chromium.launchPersistentContext(profile, {
        executablePath,
        viewport: null,
        reducedMotion: 'reduce',
        args: ['--no-sandbox', '--window-size=1280,900', '--force-device-scale-factor=1'],
      })
      await prepare(context, 'en', theme)
      const page = context.pages()[0] || (await context.newPage())
      const screenshot = evidence
        ? path.join(evidence, `navigation-zoom-${factor}-${theme}.png`)
        : undefined
      const result = await flow(page, 'en', screenshot)
      assert.equal(
        result.metrics.width,
        1280 / factor,
        'Native zoom did not change layout viewport',
      )
      assert.equal(result.metrics.dpr, factor, 'Native zoom was not applied')
      assert.equal(result.metrics.scale, 1, 'Pinch zoom is not a substitute for browser zoom')
      assert.equal(result.metrics.cssZoom, '1', 'CSS zoom is not a substitute for browser zoom')
      rows.push({ kind: 'native_zoom', factor, theme, ...result })
    } finally {
      await context?.close()
      fs.rmSync(profile, { recursive: true, force: true })
    }
  }
const result = {
  provider: 'LOCAL compiled Vue; empty read-only API fixture; no screen reader',
  cases: rows.length,
  rows,
}
if (evidence) fs.writeFileSync(path.join(evidence, 'results.json'), JSON.stringify(result, null, 2))
console.log(JSON.stringify({ cases: rows.length, success: true }))
