function validateLine(l) {
  if (typeof l !== 'object' || l === null) throw new RangeError('line must be an object');
  if (typeof l.quantity !== 'number' || !Number.isInteger(l.quantity) || l.quantity <= 0) throw new RangeError('quantity must be a positive integer');
  if (typeof l.unitCents !== 'number' || !Number.isInteger(l.unitCents) || l.unitCents < 0) throw new RangeError('unitCents must be a nonnegative integer');
  if (typeof l.discountBps !== 'number' || !Number.isInteger(l.discountBps) || l.discountBps < 0 || l.discountBps > 10000) throw new RangeError('discountBps must be an integer from 0 to 10000');
}

function invoiceTotal(lines) {
  if (!Array.isArray(lines)) throw new RangeError('lines must be an array');
  let total = 0;
  for (const line of lines) {
    validateLine(line);
    // Round each line half up using integer arithmetic
    const raw = line.quantity * line.unitCents * (10000 - line.discountBps);
    const rounded = Math.floor((raw + 5000) / 10000);
    total += rounded;
  }
  return total;
}

function selectInvoices(rows, tenant, statuses) {
  if (!Array.isArray(rows)) throw new RangeError('rows must be an array');
  if (typeof tenant !== 'string') throw new RangeError('tenant must be a string');
  if (!Array.isArray(statuses)) throw new RangeError('statuses must be an array');
  const result = [];
  for (const row of rows) {
    if (row.tenantId !== tenant) continue;
    if (row.archivedAt !== null) continue;
    if (!statuses.includes(row.status)) continue;
    result.push(row);
  }
  return result;
}

module.exports = { invoiceTotal, selectInvoices };
