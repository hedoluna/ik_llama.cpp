function validateLine(l) {
  const fields = ['quantity', 'unitCents', 'discountBps'];
  for (const f of fields) {
    const v = l[f];
    if (v !== Math.floor(v) || typeof v !== 'number' || !isFinite(v) || Number.isNaN(v)) {
      throw new RangeError('invalid ' + f);
    }
  }
  if (l.quantity <= 0) throw new RangeError('quantity must be positive');
  if (l.discountBps < 0 || l.discountBps > 10000) throw new RangeError('discountBps out of range');
}

exports.invoiceTotal = function(lines) {
  if (!Array.isArray(lines)) throw new RangeError('lines must be an array');
  let total = 0;
  for (const l of lines) {
    validateLine(l);
    // integer arithmetic: Math.floor((q * cents * (10000 - bps) + 5000) / 10000)
    const lineTotal = Math.floor((l.quantity * l.unitCents * (10000 - l.discountBps) + 5000) / 10000);
    total += lineTotal;
  }
  return total;
};

exports.selectInvoices = function(rows, tenant, statuses) {
  if (!Array.isArray(rows)) throw new RangeError('rows must be an array');
  if (!Array.isArray(statuses)) throw new RangeError('statuses must be an array');
  return rows.filter(r => {
    if (r.tenantId !== tenant) return false;
    if (r.archivedAt !== null) return false;
    if (!statuses.includes(r.status)) return false;
    return true;
  });
};
