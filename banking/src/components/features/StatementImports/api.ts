//// Neoffice — added file (no upstream equivalent). The server methods of the follow-up of the bank statement imports
//// (see lib/neofficeApi.ts).
import { neofficeApi } from "@/lib/neofficeApi"

export const API = neofficeApi("statement_follow_up")
//// The invoices a bank line settles when the import named none (or several).
export const LINE_API = neofficeApi("line_invoices")
