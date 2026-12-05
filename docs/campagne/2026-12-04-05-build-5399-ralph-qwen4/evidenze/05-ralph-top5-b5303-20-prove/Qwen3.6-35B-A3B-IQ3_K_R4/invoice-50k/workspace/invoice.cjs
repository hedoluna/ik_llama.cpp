exports.invoiceTotal = function(lines) {
    if (!Array.isArray(lines)) {
        throw new RangeError('lines must be an array');
    }

    let total = 0;

    for (let i = 0; i < lines.length; i++) {
        const l = lines[i];

        // Validate each line
        if (l === null || l === undefined || typeof l !== 'object' || Array.isArray(l)) {
            throw new RangeError('invalid line item');
        }

        const keys = Object.keys(l);
        if (keys.length !== 3 || !keys.includes('quantity') || !keys.includes('unitCents') || !keys.includes('discountBps')) {
            throw new RangeError('invalid line item');
        }

        const quantity = l.quantity;
        const unitCents = l.unitCents;
        const discountBps = l.discountBps;

        // Validate quantity: positive integer
        if (typeof quantity !== 'number' || !Number.isInteger(quantity) || quantity <= 0) {
            throw new RangeError('invalid quantity');
        }

        // Validate unitCents: non-negative integer
        if (typeof unitCents !== 'number' || !Number.isInteger(unitCents) || unitCents < 0) {
            throw new RangeError('invalid unitCents');
        }

        // Validate discountBps: integer from 0 to 10000
        if (typeof discountBps !== 'number' || !Number.isInteger(discountBps) || discountBps < 0 || discountBps > 10000) {
            throw new RangeError('invalid discountBps');
        }

        // Integer arithmetic: Math.floor((quantity * unitCents * (10000 - discountBps) + 5000) / 10000)
        const discounted = Math.floor((quantity * unitCents * (10000 - discountBps) + 5000) / 10000);
        total += discounted;
    }

    return total;
};

exports.selectInvoices = function(rows, tenant, statuses) {
    if (!Array.isArray(rows)) {
        throw new RangeError('rows must be an array');
    }

    const result = [];

    for (let i = 0; i < rows.length; i++) {
        const r = rows[i];

        // Must be an object
        if (r === null || r === undefined || typeof r !== 'object' || Array.isArray(r)) {
            continue;
        }

        // Must match tenant
        if (r.tenantId !== tenant) {
            continue;
        }

        // Must match one of the requested statuses
        if (!statuses.includes(r.status)) {
            continue;
        }

        // archivedAt must be strictly null (missing is not active)
        if (r.archivedAt !== null) {
            continue;
        }

        result.push(r);
    }

    return result;
};
