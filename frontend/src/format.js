export const two = (n) => (n == null ? 'NA' : n.toFixed(2))
export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`
