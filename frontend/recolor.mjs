// Run ONCE from the frontend folder: node recolor.mjs
import { readFileSync, writeFileSync, readdirSync } from 'node:fs'

const SKIP = ['neon.css', 'scorebook.css', 'theme.css', 'ChaseConsole.css']

function neon(r, g, b) {
  const [x, y, z] = [r / 255, g / 255, b / 255]
  const max = Math.max(x, y, z), min = Math.min(x, y, z), d = max - min
  const l = (max + min) / 2
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1))
  let h = 0
  if (d) h = max === x ? ((y - z) / d) % 6 : max === y ? (z - x) / d + 2 : (x - y) / d + 4
  h = (h * 60 + 360) % 360

  if (l > 0.995) return '#161230'           // cards
  if (l > 0.975) return '#0a0817'           // page
  if (l > 0.92) return '#1e1942'            // tinted boxes
  if (l > 0.75) return '#3d3575'            // borders
  if (s < 0.25) return l < 0.3 ? '#f4f2ff' : '#aea8da' // text, muted text
  if (h >= 75 && h < 190) return '#00f0ff'  // old green -> cyan
  if (h >= 20 && h < 75) return '#f8ff3a'   // amber -> yellow
  if (h >= 190 && h < 280) return '#8c7bff' // blue -> violet
  return '#ff2bd6'                          // red -> magenta
}

const hex = (h) => {
  const full = h.length === 3 ? [...h].map((c) => c + c).join('') : h
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16))
  return neon(r, g, b) + full.slice(6)
}

for (const name of readdirSync('src')) {
  if (!/\.(css|tsx)$/.test(name) || SKIP.includes(name)) continue
  const path = `src/${name}`
  const before = readFileSync(path, 'utf8')
  const after = before
    .replace(/#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![\w-])/g, (_, h) => hex(h))
    .replace(/rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)\s*(?:[,/]\s*([\d.]+%?))?\s*\)/g, (_, r, g, b, a) => {
      const colour = neon(+r, +g, +b)
      if (a === undefined) return colour
      const alpha = a.endsWith('%') ? parseFloat(a) / 100 : +a
      return colour + Math.round(alpha * 255).toString(16).padStart(2, '0')
    })
    .replace(/(:\s*)white(?=\s*[;!}])/g, '$1#161230')
  if (after !== before) {
    writeFileSync(path, after)
    console.log('recoloured', name)
  }
}