exports.invoiceTotal = (lines) => {
  for (const l of lines) {
    if (typeof l.quantity !== 'number' || l.quantity <= 0 || !Number.isInteger(l.quantity)) {
      throw new RangeError('Invalid quantity');
    }
    if (typeof l.unitCents !== 'number' || l.unitCents < 0 || !Number.isInteger(l.unitCents)) {
      throw new RangeError('Invalid unitCents');
    }
    if (typeof l.discountBps !== 'number' || l.discountBps < 0 || l.discountBps > 10000 || !Number.isInteger(l.discountBps)) {
      throw new RangeError('Invalid discountBps');
    }
  }

  return lines.reduce((sum, l) => {
    const discountedPrice = l.quantity * l.unitCents * (1 - l.discountBps / 10000);
    return sum + Math.floor(discountedPrice + 0.5);
  }, 0);
};

exports.selectInvoices = (rows, tenant, statuses) => {
  const result = [];
  for (const r of rows) {
    if (r.tenantId === tenant && statuses.includes(r.status) && r.archivedAt === null) {
      result.push(r);
    }
  }
  return result;
};