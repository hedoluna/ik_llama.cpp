function validateLine(line) {
	if (typeof line !== 'object' || line === null || Array.isArray(line)) {
		throw new RangeError('invalid line');
	}
	const { quantity, unitCents, discountBps } = line;
	if (!Number.isInteger(quantity) || quantity <= 0) {
		throw new RangeError('invalid quantity');
	}
	if (!Number.isInteger(unitCents) || unitCents < 0) {
		throw new RangeError('invalid unitCents');
	}
	if (!Number.isInteger(discountBps) || discountBps < 0 || discountBps > 10000) {
		throw new RangeError('invalid discountBps');
	}
}

function invoiceTotal(lines) {
	if (!Array.isArray(lines)) {
		throw new RangeError('invalid input');
	}
	let total = 0;
	for (const line of lines) {
		validateLine(line);
		const { quantity, unitCents, discountBps } = line;
		// integer arithmetic: floor((quantity * unitCents * (10000 - discountBps) + 5000) / 10000)
		const discounted = Math.floor((quantity * unitCents * (10000 - discountBps) + 5000) / 10000);
		total += discounted;
	}
	return total;
}

function selectInvoices(rows, tenant, statuses) {
	if (!Array.isArray(rows)) {
		return [];
	}
	const result = [];
	for (const row of rows) {
		if (row.tenantId !== tenant) {
			continue;
		}
		if (!statuses.includes(row.status)) {
			continue;
		}
		if (row.archivedAt !== null) {
			continue;
		}
		result.push(row);
	}
	return result;
}

exports.invoiceTotal = invoiceTotal;
exports.selectInvoices = selectInvoices;
