//// Neoffice — added file (no upstream equivalent). The server methods of Neoffice that these screens call, in ONE place.
//// The screens are part of ERPNext's banking module; what only exists here (the camt.053 follow-up, the payment gaps, the
//// reconciliation by party, the VAT of an entry) stays in our own application, called by name. When that application is
//// renamed, the prefix below is the only line that changes: no screen names it.
const SERVER = "mint.apis"

export const neofficeApi = (method: string) => `${SERVER}.${method}`
