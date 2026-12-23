
export interface PaymentEntryDeduction{
	name: string
	creation: string
	modified: string
	owner: string
	modified_by: string
	docstatus: 0 | 1 | 2
	parent?: string
	parentfield?: string
	parenttype?: string
	idx?: number
	/**	Account : Link - Account	*/
	account: string
	/**	Cost Center : Link - Cost Center	*/
	cost_center: string
	/**	Amount (Company Currency) : Currency	*/
	amount: number
	/**	Is Exchange Gain / Loss? : Check	*/
	is_exchange_gain_loss?: 0 | 1
	/**	Description : Small Text	*/
	description?: string
	//// Neoffice — added: marks of the screen alone, never saved. calculate_deductions_with_vat (ours) says which row is the VAT it
	//// took out and which row it was taken from.
	/** This row is the VAT taken out of another one */
	_is_vat_line?: boolean
	/** The VAT of this row was taken out */
	_is_base_for_vat?: boolean
	/** The account whose row the VAT comes from */
	_source_account?: string
}