//// Neoffice — added file (no upstream equivalent). The Swiss banks: ERPNext's list (logos.ts) holds UBS alone. A Swiss bank is found
//// by the BIC of its Bank record first, then by the IID of the account's IBAN (`bank_iid`, sent by our get_list; swissBankCodes.ts),
//// and only then by its name: the banks of the fleet are named « Raiffeisen », « BCVS », « Banque Cantonal du Valais », « Banque »...
//// The order matters: Valais before Vaud, whose « BCV » « BCVS » contains, and this list is read before ERPNext's, whose German
//// « Raiffeisen » would win. The files are in erpnext/public/images/bank-logos/, each with its source and licence in a comment.
//// They have no version for the dark theme: PAPER puts them on white there.
import { SWISS_IID_BANK_CODES } from './swissBankCodes'

export interface SwissBank {
    keywords: string[]
    /** the first four letters of its BIC */
    bic: string[]
    logo: string
    logoDark?: string
    logoClassName?: string
    /** the file is the bank's symbol alone: shown beside its name, never in its place */
    mark?: boolean
}

const PAPER = 'dark:rounded-sm dark:bg-[#fff] dark:p-0.5'

const SWISS_BANKS: SwissBank[] = [
    { keywords: ['UBS'], bic: ['UBSW'], logo: 'UBS.svg', logoDark: 'UBS-dark.svg' },
    { keywords: ['Credit Suisse', 'Crédit Suisse', 'CS'], bic: ['CRES'], logo: 'Credit_Suisse.svg', logoClassName: PAPER },
    { keywords: ['PostFinance', 'Post Finance', 'Postfinance'], bic: ['POFI'], logo: 'PostFinance.svg', logoClassName: PAPER },
    { keywords: ['Raiffeisen'], bic: ['RAIF'], logo: 'Raiffeisen_Schweiz.svg', logoClassName: PAPER },
    { keywords: ['Zürcher Kantonalbank', 'ZKB', 'Zurcher Kantonalbank', 'Zuercher Kantonalbank'], bic: ['ZKBK'], logo: 'Zuercher_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale du Valais', 'Walliser Kantonalbank', 'BCVs', 'BCVS', 'WKB'], bic: ['BCVS'], logo: 'Banque_Cantonale_du_Valais.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale Vaudoise', 'BCV'], bic: ['BCVL'], logo: 'BCV.svg', logoClassName: PAPER },
    { keywords: ['Cembra', 'Cembra Money Bank'], bic: ['CMBN'], logo: 'Cembra.svg', logoClassName: PAPER },
    { keywords: ['Aargauische Kantonalbank', 'AKB'], bic: ['KBAG'], logo: 'Aargauische_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Appenzeller Kantonalbank', 'APPKB'], bic: ['AIKA'], logo: 'Appenzeller_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Basellandschaftliche Kantonalbank', 'BLKB'], bic: ['BLKB'], logo: 'Basellandschaftliche_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Basler Kantonalbank', 'BKB'], bic: ['BKBB'], logo: 'Basler_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Berner Kantonalbank', 'Banque Cantonale Bernoise', 'BEKB', 'BCBE'], bic: ['KBBE'], logo: 'Berner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale de Fribourg', 'Freiburger Kantonalbank', 'BCF', 'FKB'], bic: ['BEFR'], logo: 'Banque_Cantonale_de_Fribourg.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale de Genève', 'Banque Cantonale de Geneve', 'BCGE'], bic: ['BCGE'], logo: 'Banque_Cantonale_de_Geneve_icon.svg', logoClassName: PAPER, mark: true },
    { keywords: ['Glarner Kantonalbank', 'GLKB'], bic: ['GLKB'], logo: 'Glarner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Graubündner Kantonalbank', 'Graubuendner Kantonalbank', 'GKB'], bic: ['GRKB'], logo: 'Graubuendner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale du Jura', 'BCJ'], bic: ['BCJU'], logo: 'Banque_Cantonale_du_Jura.svg', logoClassName: PAPER },
    { keywords: ['Luzerner Kantonalbank', 'LUKB'], bic: ['LUKB'], logo: 'Luzerner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Banque Cantonale Neuchâteloise', 'Banque Cantonale Neuchateloise', 'BCN'], bic: ['BCNN'], logo: 'Banque_Cantonale_Neuchateloise.svg', logoClassName: PAPER },
    { keywords: ['Nidwaldner Kantonalbank', 'NKB'], bic: ['NIKA'], logo: 'Nidwaldner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Obwaldner Kantonalbank', 'OKB'], bic: ['OBWK'], logo: 'Obwaldner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['St. Galler Kantonalbank', 'St.Galler Kantonalbank', 'SGKB'], bic: ['KBSG'], logo: 'St_Galler_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Schaffhauser Kantonalbank', 'SHKB'], bic: ['SHKB'], logo: 'Schaffhauser_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Schwyzer Kantonalbank', 'SZKB'], bic: ['KBSZ'], logo: 'Schwyzer_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Thurgauer Kantonalbank', 'TKB'], bic: ['KBTG'], logo: 'Thurgauer_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['BancaStato', 'Banca dello Stato', 'Tessiner Kantonalbank'], bic: ['BSCT'], logo: 'BancaStato.svg', logoClassName: PAPER },
    { keywords: ['Urner Kantonalbank', 'UKB'], bic: ['URKN'], logo: 'Urner_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Zuger Kantonalbank', 'Zuger KB'], bic: ['KBZG'], logo: 'Zuger_Kantonalbank.svg', logoClassName: PAPER },
    { keywords: ['Migros Bank', 'Banque Migros', 'Banca Migros'], bic: ['MIGR'], logo: 'Migros_Bank.svg', logoClassName: PAPER },
    { keywords: ['Bank Cler', 'Banque Cler', 'Banca Cler'], bic: ['BCLR'], logo: 'Bank_Cler.svg', logoClassName: PAPER },
    { keywords: ['WIR Bank', 'Banque WIR'], bic: ['WIRB'], logo: 'WIR_Bank.svg', logoClassName: PAPER },
    { keywords: ['Swissquote'], bic: ['SWQB'], logo: 'Swissquote.svg', logoClassName: PAPER },
    { keywords: ['Julius Bär', 'Julius Baer'], bic: ['BAER'], logo: 'Julius_Baer.svg', logoClassName: PAPER },
    { keywords: ['Vontobel'], bic: ['VONT'], logo: 'Vontobel.svg', logoClassName: PAPER },
    { keywords: ['Lombard Odier'], bic: ['LOCY'], logo: 'Lombard_Odier.svg', logoClassName: PAPER },
    { keywords: ['EFG Bank', 'EFG International'], bic: ['EFGB'], logo: 'EFG.svg', logoClassName: PAPER },
]

export const findSwissBank = (bank: { bank?: string | null, bic?: string | null, bank_iid?: string | null }): SwissBank | undefined => {
    for (const code of [bicBankCode(bank.bic), iidBankCode(bank.bank_iid)]) {
        const byCode = code ? SWISS_BANKS.find((entry) => entry.bic.includes(code)) : undefined
        if (byCode) return byCode
    }
    const name = (bank.bank ?? '').toLowerCase()
    if (!name) return undefined
    return SWISS_BANKS.find((entry) => entry.keywords.some((keyword) => nameHas(name, keyword.toLowerCase())))
}

const bicBankCode = (bic?: string | null) => {
    const code = (bic ?? '').replace(/\s/g, '').slice(0, 4).toUpperCase()
    return /^[A-Z]{4}$/.test(code) ? code : undefined
}

// The IID (5th to 9th character of a Swiss or Liechtenstein IBAN) names its bank.
const iidBankCode = (iid?: string | null) => (iid && /^\d{5}$/.test(iid) ? SWISS_IID_BANK_CODES.get(Number(iid)) : undefined)

// A keyword of four letters or fewer is an acronym and matches a whole word only (« BCV » is not in « BCVS », « CS » not in a word).
const nameHas = (name: string, keyword: string) => {
    if (keyword.length > 4) return name.includes(keyword)
    const escaped = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    return new RegExp(`(^|[^\\p{L}\\p{N}])${escaped}($|[^\\p{L}\\p{N}])`, 'u').test(name)
}
