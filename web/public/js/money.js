// Money helpers. The app keeps every amount as a whole number of PAISE (1 rupee = 100 paise),
// exactly like the Python engine, so no rounding error can ever creep in.

const MAX_RUPEE_DIGITS = 10;

/**
 * Read what a person typed into a money box.
 * Returns { ok: true, paise } or { ok: false, error }. An empty box means 0.
 */
export function parseRupees(text) {
  // Remove the things people naturally type: rupee sign, "Rs", commas and spaces.
  const cleaned = String(text).replace(/₹|rs\.?/gi, '').replace(/[,\s]/g, '');
  if (cleaned === '') return { ok: true, paise: 0 };

  // Digits, optionally followed by a dot and one or two digits. We do NOT use parseFloat:
  // floating-point numbers cannot store 0.1 exactly, but whole-number paise can.
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(cleaned);
  if (!match) {
    return {
      ok: false,
      error: 'Use digits only, such as 150000 or 1,50,000.50 (at most 2 decimal places).',
    };
  }
  const [, rupees, fraction = ''] = match;
  if (rupees.length > MAX_RUPEE_DIGITS) return { ok: false, error: 'That number is too large.' };
  return { ok: true, paise: Number(rupees) * 100 + Number(fraction.padEnd(2, '0')) };
}

/** Paise to text with Indian digit grouping: 123456789 -> "₹12,34,567.89". */
export function formatInr(paise) {
  const sign = paise < 0 ? '-' : '';
  const absolute = Math.abs(paise);
  const rupees = String(Math.floor(absolute / 100));
  const remainder = String(absolute % 100).padStart(2, '0');
  let grouped = rupees;
  if (rupees.length > 3) {
    let head = rupees.slice(0, -3);
    const tail = rupees.slice(-3);
    const groups = [];
    while (head.length > 2) {
      groups.unshift(head.slice(-2));
      head = head.slice(0, -2);
    }
    if (head) groups.unshift(head);
    grouped = [...groups, tail].join(',');
  }
  return `${sign}₹${grouped}.${remainder}`;
}

/** Paise to plain text for an input box: 15000000 -> "150000", 123456 -> "1234.56", 0 -> "". */
export function paiseToPlain(paise) {
  if (paise === 0) return '';
  const rupees = Math.floor(paise / 100);
  const remainder = paise % 100;
  if (remainder === 0) return String(rupees);
  return `${rupees}.${String(remainder).padStart(2, '0').replace(/0$/, '')}`;
}