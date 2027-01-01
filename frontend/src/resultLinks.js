// VTU publishes one result page per exam season. Add a line here when a new season is declared;
// the season pages are linked from https://results.vtu.ac.in
const page = (folder) => `https://results.vtu.ac.in/${folder}/index.php`

// key: year and month the exams were held ("12" = December to January, "06" = May to July)
export const SESSIONS = [
  ['2022-12', 'Jan / Feb 2023', 'JFEcbcs23'],
  ['2023-06', 'Jun / Jul 2023', 'JJEcbcs23'],
  ['2023-12', 'Dec 2023 / Jan 2024', 'DJcbcs24', 'DJRVcbcs24'],
  ['2024-06', 'Jun / Jul 2024', 'JJEcbcs24', 'JJRVcbcs24'],
  ['2024-12', 'Dec 2024 / Jan 2025', 'DJcbcs25', 'DJRVcbcs25'],
  ['2025-06', 'Jun / Jul 2025', 'JJEcbcs25', 'JJRVcbcs25'],
  ['2025-12', 'Dec 2025 / Jan 2026', 'D25J26Ecbcs', 'D25J26RVcbcs'],
  ['2026-06', 'May / Jun 2026', 'MJ26cbcs', 'MJ26rvcbcs'],
].map(([key, label, results, reval]) => ({ key, label, url: page(results), reval: reval && page(reval) }))

// the season a batch normally writes a semester: 1st in the December of the joining year
export function sessionKey(batch, semester) {
  const year = batch + Math.floor((semester - 1) / 2) + (semester % 2 ? 0 : 1)
  return `${year}-${semester % 2 ? '12' : '06'}`
}
