import { test } from 'node:test'
import assert from 'node:assert/strict'
import { URL } from 'node:url'
import { invitationLink, takeInvitation } from '../src/api/invitationLink.ts'

test('private invitation uses only a fragment at the instance origin', () => {
  const token = 'a'.repeat(43)
  const url = new URL(invitationLink('https://test.radarcultural.mx', token))
  assert.equal(url.origin, 'https://test.radarcultural.mx')
  assert.equal(url.pathname, '/cuenta/')
  assert.equal(url.search, '')
  assert.equal(url.hash, `#invite=${token}`)
})

test('invite fragments are stripped before returning even on invalid input', () => {
  const token = '_a-'.repeat(15)
  let stripped = 0
  assert.equal(
    takeInvitation(`#invite=${token}`, () => stripped++),
    token,
  )
  assert.equal(
    takeInvitation('#invite=short', () => stripped++),
    '',
  )
  assert.equal(
    takeInvitation('#invite=%3Cscript%3E', () => stripped++),
    '',
  )
  assert.equal(
    takeInvitation('#equipos', () => stripped++),
    '',
  )
  assert.equal(stripped, 3)
  assert.throws(() => invitationLink('https://radarcultural.mx', '<invalid>'))
})
