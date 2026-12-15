import React, { useEffect, useRef } from 'react'

// Static blue pixel field (Poise style): white at the top, small blue squares gathering toward the bottom edge.
const PALETTE = ['#cfe3ff', '#91c5ff', '#5b9af8', '#3a81f6', '#2563ef', '#1a4eda']
const CELL = 7, SIZE = 4
const hash = (x, y) => { let h = (x * 374761393 + y * 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967295 }
const sm = t => t * t * (3 - 2 * t)
const noise = (x, y) => { const xi = Math.floor(x), yi = Math.floor(y), u = sm(x - xi), v = sm(y - yi)
  const a = hash(xi, yi), b = hash(xi + 1, yi), c = hash(xi, yi + 1), d = hash(xi + 1, yi + 1); return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v }
const fbm = (x, y) => 0.6 * noise(x, y) + 0.3 * noise(x * 2.1 + 17, y * 2.1 + 9) + 0.1 * noise(x * 4.3 + 3, y * 4.3 + 41)
const sstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }

export default function Pixels({ start = 0.45, strength = 1 }) {
  const ref = useRef(null)
  useEffect(() => {
    const cv = ref.current
    const draw = () => {
      const r = cv.getBoundingClientRect(), w = Math.max(1, Math.round(r.width)), h = Math.max(1, Math.round(r.height))
      const dpr = Math.min(window.devicePixelRatio || 1, 2); cv.width = w * dpr; cv.height = h * dpr
      const ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h)
      const cols = Math.ceil(w / CELL), rows = Math.ceil(h / CELL), off = (CELL - SIZE) / 2
      for (let y = 0; y < rows; y++) {
        const base = Math.pow(sstep(start, 1, (y + 0.5) / rows), 1.5); if (base <= 0) continue
        for (let x = 0; x < cols; x++) {
          const d = Math.min(1, base * (0.35 + 1.1 * fbm(x * 0.035, y * 0.06)) * strength)
          if (hash(x + 101, y + 307) > d) continue
          const k = Math.min(PALETTE.length - 1, Math.max(0, Math.floor((d * 0.95 + (hash(x, y + 999) - 0.5) * 0.35) * PALETTE.length)))
          ctx.globalAlpha = 0.45 + 0.4 * d; ctx.fillStyle = PALETTE[k]; ctx.fillRect(x * CELL + off, y * CELL + off, SIZE, SIZE)
        }
      }
      ctx.globalAlpha = 1
    }
    draw(); const ro = new ResizeObserver(draw); ro.observe(cv); return () => ro.disconnect()
  }, [start, strength])
  return <canvas ref={ref} className="pixels" />
}
