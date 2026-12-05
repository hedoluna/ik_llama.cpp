exports.invoiceTotal = lines => Math.round(lines.reduce((s,l)=>s+l.quantity*l.unitCents*(1-l.discountBps/10000),0));
exports.selectInvoices = (rows,tenant,statuses) => rows.filter(r=>r.tenantId===tenant || statuses.includes(r.status));
