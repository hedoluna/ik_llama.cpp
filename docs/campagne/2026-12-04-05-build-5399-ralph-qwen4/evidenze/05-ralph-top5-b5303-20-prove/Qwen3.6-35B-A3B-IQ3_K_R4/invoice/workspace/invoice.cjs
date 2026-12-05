function validateLine(line) {
  if (!line || typeof line !== 'object') throw new RangeError();
  const { quantity, unitCents, discountBps } = line;
  if (typeof quantity !== 'number' || !Number.isInteger(quantity) || quantity <= 0) throw new RangeError();
  if (typeof unitCents !== 'number' || !Number.isInteger(unitCents) || unitCents < 0) throw new RangeError();
  if (typeof discountBps !== 'number' || !Number.isInteger(discountBps) || discountBps < 0 || discountBps > 10000) throw new RangeError();
}

exports.invoiceTotal = function invoiceTotal(lines) {
  if (!Array.isArray(lines)) throw new RangeError();
  if (lines.length === 0) return 0;
  let total = 0;
  for (let i = 0; i < lines.length; i++) {
    validateLine(lines[i]);
    const line = lines[i];
    const qty = line.quantity;
    const cents = line.unitCents;
    const bps = line.discountBps;
    // integer arithmetic: round half up
    const raw = qty * cents * (10000 - bps);
    const rounded = Math.floor((raw + 5000) / 10000);
    total += rounded;
  }
  return total;
};

exports.selectInvoices = function selectInvoices(rows, tenant, statuses) {
  if (!Array.isArray(rows)) return [];
  const result = [];
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    if (r.tenantId !== tenant) continue;
    if (!statuses.includes(r.status)) continue;
    if (r.archivedAt !== null) continue;
    result.push(r);
  }
  return result;
};
