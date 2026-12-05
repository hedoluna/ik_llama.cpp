function isValidInteger(v) {
  return typeof v === 'number' && isFinite(v) && v === Math.floor(v);
}

function isValidLine(line) {
  if (!line || typeof line !== 'object') return false;
  if (!isValidInteger(line.quantity) || line.quantity <= 0) return false;
  if (!isValidInteger(line.unitCents) || line.unitCents < 0) return false;
  if (!isValidInteger(line.discountBps) || line.discountBps < 0 || line.discountBps > 10000) return false;
  return true;
}

exports.invoiceTotal = function(lines) {
  if (!Array.isArray(lines)) throw new RangeError('lines must be an array');
  if (lines.length === 0) return 0;
  for (const line of lines) {
    if (!isValidLine(line)) throw new RangeError('invalid line');
  }
  let total = 0;
  for (const line of lines) {
    const cents = Math.floor((line.quantity * line.unitCents * (10000 - line.discountBps) + 5000) / 10000);
    total += cents;
  }
  return total;
};

exports.selectInvoices = function(rows, tenant, statuses) {
  if (!Array.isArray(rows)) throw new RangeError('rows must be an array');
  if (!Array.isArray(statuses)) throw new RangeError('statuses must be an array');
  const result = [];
  for (const row of rows) {
    if (row.tenantId !== tenant) continue;
    if (row.archivedAt !== null) continue;
    if (!statuses.includes(row.status)) continue;
    result.push(row);
  }
  return result;
};
