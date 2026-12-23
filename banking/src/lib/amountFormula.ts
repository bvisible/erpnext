//// Neoffice — rewritten. The amount of a rule's line is a number or a calculation on `transaction_amount`, like
//// "transaction_amount * 0.5": numbers, transaction_amount, + - * / % and parentheses, and nothing else.
////
//// Upstream reads it with the package safe-expr-eval 1.0.4, which skips what it does not know instead of refusing it: an amount
//// came out wrong without a word ("-transaction_amount" gave 0, "transaction_amount ^ 2" the amount itself, "* .5" five times the
//// amount), and the entry was written with it. Same names as upstream, so that its callers do not change. The server refuses the
//// same things at the save (bank_transaction_rule.py). To drop if the package refuses what it cannot read.

/** A number or the name stops where it is written: "12abc", "0.5.5" and "transaction_amounts" are read as neither. */
const TOKEN = /\s*((?:transaction_amount|[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?![\w.])|[-+*/%()])/y

const tokenize = (formula: string): string[] => { //// Neoffice — ours, see the top
    const text = formula.trim()
    const tokens: string[] = []
    TOKEN.lastIndex = 0
    while (TOKEN.lastIndex < text.length) {
        const position = TOKEN.lastIndex
        const token = TOKEN.exec(text)
        if (!token) throw new SyntaxError(`Not a calculation, from position ${position}: ${formula}`)
        tokens.push(token[1])
    }
    return tokens
}

const calculate = (formula: string, transactionAmount: number): number => {
    const tokens = tokenize(formula)
    let next = 0

    const operand = (): number => { //// Neoffice — ours, see the top
        const token = tokens[next++]
        if (token === "-") return -operand()
        if (token === "+") return operand()
        if (token === "(") {
            const value = sum()
            if (tokens[next++] !== ")") throw new SyntaxError(`A parenthesis is not closed: ${formula}`)
            return value
        }
        const value = token === "transaction_amount" ? transactionAmount : Number(token)
        if (Number.isNaN(value)) throw new SyntaxError(`A number is missing: ${formula}`)
        return value
    }

    const product = (): number => { //// Neoffice — ours, see the top
        let value = operand()
        while (["*", "/", "%"].includes(tokens[next])) {
            const operator = tokens[next++]
            const right = operand()
            value = operator === "*" ? value * right : operator === "/" ? value / right : value % right
        }
        return value
    }

    const sum = (): number => { //// Neoffice — ours, see the top
        let value = product()
        while (["+", "-"].includes(tokens[next])) {
            value = tokens[next++] === "+" ? value + product() : value - product()
        }
        return value
    }

    const value = sum()
    if (next < tokens.length) throw new SyntaxError(`An operator is missing: ${formula}`) //// Neoffice — ours, see the top
    return value
}

/** What the formula gives for this transaction, or null when it is not a calculation. */
export const computeAmountFormula = (formula: string, transactionAmount: number): number | null => {
    try {
        const value = calculate(formula, transactionAmount)
        return Number.isFinite(value) ? value : null
    } catch { //// Neoffice — ours, see the top
        return null
    }
}

/** The amount to write in the entry: 0 for an empty amount, and for one that cannot be computed. */
export const evaluateAmountFormula = (formula: string, transactionAmount: number): number => //// Neoffice — ours, see the top
    computeAmountFormula(formula, transactionAmount) ?? 0
