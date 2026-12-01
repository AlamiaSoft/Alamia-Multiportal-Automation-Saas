/**
 * Number to Words helper using the South Asian numbering system (Crore, Lakh, Thousand, Hundred)
 * and Western fallbacks for receipt vouchers and sales invoices.
 */

const ONES: string[] = [
    '', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
    'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
    'Seventeen', 'Eighteen', 'Nineteen'
];

const TENS: string[] = [
    '', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'
];

function convertBelowThousand(n: number): string {
    const parts: string[] = [];
    if (n >= 100) {
        parts.push(ONES[Math.floor(n / 100)] + ' Hundred');
        n %= 100;
    }
    if (n > 0) {
        if (n < 20) {
            parts.push(ONES[n]);
        } else {
            const ten = TENS[Math.floor(n / 10)];
            const one = ONES[n % 10];
            parts.push(one ? `${ten} ${one}` : ten);
        }
    }
    return parts.join(' ');
}

/**
 * Convert a non-negative integer to English words using South Asian numbering system (Crore, Lakh, Thousand, Hundred).
 */
export function numberToWords(value: number): string {
    let num = Math.floor(Math.abs(value));
    if (num === 0) return 'Zero';

    const parts: string[] = [];

    // Crore (10,000,000)
    if (num >= 10000000) {
        const crore = Math.floor(num / 10000000);
        parts.push(`${numberToWords(crore)} Crore`);
        num %= 10000000;
    }

    // Lakh (100,000)
    if (num >= 100000) {
        const lakh = Math.floor(num / 100000);
        parts.push(`${convertBelowThousand(lakh)} Lakh`);
        num %= 100000;
    }

    // Thousand (1,000)
    if (num >= 1000) {
        const thousand = Math.floor(num / 1000);
        parts.push(`${convertBelowThousand(thousand)} Thousand`);
        num %= 1000;
    }

    // Remaining < 1000
    if (num > 0) {
        parts.push(convertBelowThousand(num));
    }

    return parts.join(' ').trim().replace(/\s+/g, ' ');
}

/**
 * Convert an amount to receipt wording, e.g. amountInWords(150000, 'Rupees') -> "One Lakh Fifty Thousand Rupees Only".
 */
export function amountInWords(amount: number, currencyWord: string = 'Rupees'): string {
    const total = Number(amount) || 0;
    const rupees = Math.floor(Math.abs(total));
    const paisa = Math.round((Math.abs(total) - rupees) * 100);

    let result = `${numberToWords(rupees)} ${currencyWord}`;

    if (paisa > 0) {
        result += ` and ${numberToWords(paisa)} Paisa`;
    }

    return `${result} Only`;
}
