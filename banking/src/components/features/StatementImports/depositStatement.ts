//// Neoffice — added file (no upstream equivalent). The way to bring in the statement of a Swiss bank by hand: XML (camt.053) or PDF,
//// deposited in the form of the desk for the bank account of the page. A CSV or an Excel file goes to ERPNext's own importer
//// (/statement-importer).
import { outerWindow } from "@/lib/embedded"

export const depositStatement = (bankAccount?: string) => {
    const query = bankAccount ? `?bank_account=${encodeURIComponent(bankAccount)}` : ""
    outerWindow().location.assign(`/desk/mint-bank-statement-import/new${query}`)
}
