function validateLine(l) {
    if (l === null || typeof l !== 'object' || Array.isArray(l)) {
        throw new RangeError('invalid line');
    }
    const q = l.quantity, u = l.unitCents, d = l.discountBps;
    if (!Number.isInteger(q) || q <= 0) {
        throw new RangeError('invalid quantity');
    }
    if (!Number.isInteger(u) || u < 0) {
        throw new RangeError('invalid unitCents');
    }
    if (!Number.isInteger(d) || d < 0 || d > 10000) {
        throw new RangeError('invalid discountBps');
    }
}

function invoiceTotal(lines) {
    if (!Array.isArray(lines)) {
        throw new RangeError('invalid input');
    }
    let total = 0;
    for (const l of lines) {
        validateLine(l);
        const qty = l.quantity;
        const unit = l.unitCents;
        const disc = l.discountBps;
        const discounted = Math.floor((qty * unit * (10000 - disc) + 5000) / 10000);
        total += discounted;
    }
    return total;
}

function selectInvoices(rows, tenant, statuses) {
    if (!Array.isArray(rows)) {
        return [];
    }
    const result = [];
    for (const r of rows) {
        if (r.tenantId !== tenant) {
            continue;
        }
        if (!statuses.includes(r.status)) {
            continue;
        }
        if (r.archivedAt !== null) {
            continue;
        }
        result.push(r);
    }
    return result;
}

exports.invoiceTotal = invoiceTotal;
exports.selectInvoices = selectInvoices;
