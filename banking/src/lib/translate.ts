//// Neoffice — words that have another meaning on this screen than elsewhere: the dictionary holds both, told apart by a context
//// (« Transfer » is « Transférer » for stock and assets, « Virement » for a bank). Said once here, not at each of the places it is written.
//// « Bank Entry » is a type of Journal Entry in the ERP (« Écriture Bancaire »); here it is the button that books a journal entry.
const BANK_WORDS: Record<string, string> = { "Transfer": "Bank transfer", "Bank Entry": "Bank reconciliation" }

function _(txt: string, replace?: string[], context: string | null = null) {
    if (!txt) return txt;
    if (typeof txt != "string") return txt;

    let translated_text = "";

    const key = txt; // txt.replace(/\n/g, "");
    if (window.frappe) {
        const said = context ?? BANK_WORDS[key] //// Neoffice — see BANK_WORDS
        if (said) {
            translated_text = window.frappe._messages?.[`${key}:${said}`];
        }

        if (!translated_text) {
            translated_text = window.frappe?._messages?.[key] || txt;
        }

    } else {
        translated_text = txt;
    }

    if (replace && typeof replace === "object") {
        translated_text = format(translated_text, replace);
    }
    return translated_text;
};

function format(str: string, args: string[]) {
    if (str == undefined) return str;

    let unkeyed_index = 0;
    return str.replace(
        /\{(\w*)\}/g,
        function (match, key) {
            if (key === "") {
                key = unkeyed_index;
                unkeyed_index++;
            }
            if (key == +key) {
                return args[key] ?? match;
            }
            return ""
        }
    );
}
export default _;