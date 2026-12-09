import { test } from 'node:test'
import assert from 'node:assert/strict'
import { takeSecurityProof } from '../src/api/securityLink.ts'

test('account proofs are removed from location before exposing them to the form', () => {
  const token = '_Ab'.repeat(14) + 'z'
  for (const kind of ['reset', 'verify']) {
    let stripped = false
    const proof = takeSecurityProof(`#${kind}=${token}`, (value) => {
      assert.equal(value, kind)
      stripped = true
    })
    assert.ok(stripped)
    assert.deepEqual(proof, { kind, token })
  }
})

test('invalid proofs are stripped and no query or redirect is interpreted as a proof', () => {
  let strips = 0
  assert.equal(
    takeSecurityProof('#reset=short', () => strips++),
    null,
  )
  assert.equal(
    takeSecurityProof('#verify=%3Cscript%3E', () => strips++),
    null,
  )
  assert.equal(
    takeSecurityProof('?reset=' + 'a'.repeat(43), () => strips++),
    null,
  )
  assert.equal(
    takeSecurityProof('#invite=' + 'a'.repeat(43), () => strips++),
    null,
  )
  assert.equal(
    takeSecurityProof('#perfil', () => strips++),
    null,
  )
  assert.equal(strips, 2)
})
