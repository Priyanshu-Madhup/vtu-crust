// Eight black and white faces drawn for VTU Crust
const eyes = {
  dots: (c) => `<circle cx="92" cy="112" r="12" fill="${c}"/><circle cx="164" cy="112" r="12" fill="${c}"/>`,
  lines: (c) => `<path d="M76 112h32M148 112h32" stroke="${c}" stroke-width="12" stroke-linecap="round"/>`,
  glasses: (c) => `<g fill="none" stroke="${c}" stroke-width="9"><circle cx="88" cy="112" r="26"/><circle cx="168" cy="112" r="26"/><path d="M114 112h28"/></g>`,
  wink: (c) => `<circle cx="92" cy="112" r="12" fill="${c}"/><path d="M148 112h32" stroke="${c}" stroke-width="12" stroke-linecap="round"/>`,
}
const mouths = {
  smile: 'M88 164q40 40 80 0',
  flat: 'M100 176h56',
  grin: 'M86 160h84q-8 40-42 40t-42-40z',
  smirk: 'M98 178q36 10 62-16',
}

const face = (eye, mouth, dark) => {
  const [back, ink] = dark ? ['#1a1a1a', '#fff'] : ['#fff', '#000']
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><rect width="256" height="256" fill="${back}"/>${eyes[eye](ink)}<path d="${mouths[mouth]}" fill="none" stroke="${ink}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/></svg>`
  return `data:image/svg+xml,${encodeURIComponent(svg)}`
}

export const AVATARS = [
  face('dots', 'smile', false),
  face('glasses', 'flat', true),
  face('wink', 'grin', false),
  face('lines', 'smirk', true),
  face('dots', 'grin', true),
  face('glasses', 'smile', false),
  face('wink', 'smirk', true),
  face('lines', 'flat', false),
]

// Clerk takes photos, not SVG, so draw the chosen face onto a canvas first
export async function toPng(url) {
  const image = new Image()
  image.src = url
  await image.decode()
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 512
  canvas.getContext('2d').drawImage(image, 0, 0, 512, 512)
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
  return new File([blob], 'avatar.png', { type: 'image/png' })
}
