import assert from 'node:assert/strict'
import test from 'node:test'
import { detectDelimiter, parseCsvText } from './csv.js'
import { validateCsvRows } from './validation.js'

test('parses a comma-separated CSV with a header', () => {
  const rows = parseCsvText('price,bedrooms,sqft_living\n500000,3,2000\n700000,4,3000')

  assert.equal(rows.length, 2)
  assert.deepEqual(rows[0], { price: '500000', bedrooms: '3', sqft_living: '2000' })
  assert.deepEqual(rows[1], { price: '700000', bedrooms: '4', sqft_living: '3000' })
})

test('accepts a semicolon-separated CSV', () => {
  assert.equal(detectDelimiter('price;bedrooms;sqft_living'), ';')

  const rows = parseCsvText('price;bedrooms;sqft_living\r\n500000;3;2000\r\n700000;4;3000')

  assert.equal(rows.length, 2)
  assert.deepEqual(rows[0], { price: '500000', bedrooms: '3', sqft_living: '2000' })
})

test('keeps quoted delimiters and escaped quotes inside a field', () => {
  const rows = parseCsvText('price;note\n500000;"3 beds; ""lake view"""')

  assert.equal(rows.length, 1)
  assert.equal(rows[0].note, '3 beds; "lake view"')
})

test('strips a UTF-8 BOM and ignores blank lines', () => {
  const rows = parseCsvText('\uFEFFprice,bedrooms\n\n500000,3\n')

  assert.equal(rows.length, 1)
  assert.deepEqual(rows[0], { price: '500000', bedrooms: '3' })
})

test('a missing price does not reject the whole file', () => {
  const rows = parseCsvText('price,bedrooms\n,3\n700000,4')

  assert.equal(rows.length, 2)
  assert.deepEqual(validateCsvRows(rows), { valid: true, errors: [] })
})

test('a header without data rows is rejected', () => {
  const result = validateCsvRows(parseCsvText('price,bedrooms\n'))

  assert.equal(result.valid, false)
  assert.equal(result.errors.length, 1)
})
