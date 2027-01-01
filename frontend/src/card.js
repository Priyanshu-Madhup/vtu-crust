const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// The card is made by the server from the saved marks
export async function downloadCard(getToken, semesters) {
  const query = semesters.map((n) => `semesters=${n}`).join('&')
  let response
  try {
    response = await fetch(`${API}/api/card?${query}`, {
      headers: { Authorization: `Bearer ${await getToken()}` },
    })
  } catch {
    throw new Error('Could not reach the server. Check your connection and try again.')
  }
  if (!response.ok) throw new Error('The card could not be made. Try again.')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(await response.blob())
  link.download = `vtu-crust-${semesters.length === 1 ? 'sgpa' : 'cgpa'}-sem-${semesters.join('-')}.pdf`
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 10000)
}
