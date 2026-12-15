// Layer definitions: colours + legend. Prediction = final class; Scoring = L1 score tiers.
export const PRED = [
  { key: 'NEW_OPEN', label: 'New · open land', sub: 'Branch A, score ≥ cut-off', color: '#ff4d4f' },
  { key: 'NEW_INFILL', label: 'New · infill (built-up + CLR)', sub: 'Branch B, new building or cleared site', color: '#ffb020' },
  { key: 'REPAINT', label: 'Repaint / renovation', sub: 'Branch B, building already in 2023', color: '#4da3ff' },
  { key: 'NEW_BARE', label: 'New · bare → building', sub: 'Branch C (test), site cleared in 2025', color: '#e040fb' },
  { key: 'DROPPED', label: 'Dropped', sub: 'Branch A, score < cut-off', color: '#9aa0a6' },
]
export const TIERS = [
  { key: 'TOP', label: 'TOP', range: '≥ 0.65', color: '#d7191c' },
  { key: 'HIGH', label: 'HIGH', range: '0.50 – 0.65', color: '#fdae61' },
  { key: 'KEEP', label: 'KEEP', range: '0.40 – 0.50', color: '#ffffbf' },
  { key: 'DROP', label: 'DROP', range: '< 0.40', color: '#2b83ba' },
]
export const tierOf = (s) => s == null || Number.isNaN(s) ? 'NA' : s >= 0.65 ? 'TOP' : s >= 0.5 ? 'HIGH' : s >= 0.4 ? 'KEEP' : 'DROP'

// Branch A class depends on the live cut-off slider; Branch B class comes from the OB-2023 check.
export const classOf = (p, cutoff) => {
  if (p.branch === 'A_DW') return (p.score == null || p.score >= cutoff) ? 'NEW_OPEN' : 'DROPPED'
  return p.final_class
}
export const colorOf = Object.fromEntries([...PRED, ...TIERS].map(x => [x.key, x.color]))
