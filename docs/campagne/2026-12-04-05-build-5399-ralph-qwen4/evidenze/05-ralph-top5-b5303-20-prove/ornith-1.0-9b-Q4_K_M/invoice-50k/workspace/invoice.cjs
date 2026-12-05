const HALF = 5000;

function validateLine(l) {
    if (!l || typeof l !== 'object') throw new RangeError('line must be an object');
    const { quantity, unitCents, discountBps } = l;
    if (typeof quantity !== 'number' || !Number.isInteger(quantity) || quantity <= 0) throw new RangeError('quantity must be a positive integer');
    if (typeof unitCents !== 'number' || !Number.isInteger(unitCents) || unitCents < 0) throw new RangeError('unitCents must be a nonnegative integer');
    if (typeof discountBps !== 'number' || !Number.isInteger(discountBps) || discountBps < 0 || discountBps > 10000) throw new RangeError('discountBps must be an integer from 0 to 10000');
}

function halfUpRound(n) {
    return Math.floor((n + HALF) / 10000);
}

exports.invoiceTotal = lines => {
    if (!lines || !Array.isArray(lines)) throw new RangeError('lines must be an array');
    let total = 0;
    for (const l of lines) {
        validateLine(l);
        const lineCents = l.quantity * l.unitCents;
        const discounted = lineCents * (10000 - l.discountBps);
        total += halfUpRound(discounted);
    }
    return total;
};

exports.selectInvoices = (rows, tenant, statuses) => {
    if (!rows || !Array.isArray(rows)) throw new RangeError('rows must be an array');
    if (typeof tenant !== 'string') throw new RangeError('tenant must be a string');
    if (!statuses || !Array.isArray(statuses)) throw new RangeError('statuses must be an array');
    return rows.filter(r => {
        if (r.tenantId !== tenant) return false;
        if (r.archivedAt !== null) return false;
        if (!statuses.includes(r.status)) return false;
        return true;
    });
};
