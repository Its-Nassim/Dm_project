export function validateHousingInput(input) {
  const errors = []

  if (!input.price || Number(input.price) <= 0) {
    errors.push('Price is required and must be greater than zero.')
  }

  return { valid: errors.length === 0, errors }
}

// Row-level problems (a missing price, an unknown zip code, a value out of range) are reported
// per row by the server, which still classifies every valid row of the file. The client only
// rejects a file that has a header but no data rows.
export function validateCsvRows(rows) {
  if (!Array.isArray(rows) || rows.length === 0) {
    return { valid: false, errors: ['The CSV file has a header but no data rows.'] }
  }

  return { valid: true, errors: [] }
}
