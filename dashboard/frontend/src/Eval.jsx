import React, { useEffect, useMemo, useState, useCallback } from 'react'
import { ChevronLeft, ChevronRight, MapPin, Shuffle } from 'lucide-react'
import { classOf, colorOf } from './layers.js'

// Visual check of predicted patches: best Wayback 2025 vs 2026 pair (any release), Sentinel-2 fallback.
const LABELS = [
  { k: 'NEW', key: '1', txt: 'New building', pos: true },
  { k: 'CLR', key: '2', txt: 'Construction / cleared', pos: true },
  { k: 'NC', key: '3', txt: 'No change', pos: false },
  { k: 'VEG', key: '4', txt: 'Vegetation / crop', pos: false },
  { k: 'RENO', key: '5', txt: 'Repaint / renovation', pos: false },
  { k: 'UNSURE', key: '6', txt: 'Unsure / no image', pos: null },
]
const POS = new Set(['NEW', 'CLR'])
const EVAL_CLASSES = ['NEW_OPEN', 'NEW_INFILL', 'NEW_BARE', 'REPAINT', 'DROPPED']

const hash = (s) => { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619) } return h >>> 0 }
const wilson = (k, n) => {
  if (!n) return [0, 0]
  const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
  return [Math.max(0, c - h), Math.min(1, c + h)]
}

export default function Eval({ results, cutoff, labels, setLabel, showOnMap }) {
  const [classes, setClasses] = useState(new Set(['NEW_OPEN', 'NEW_INFILL', 'NEW_BARE']))
  const [sample, setSample] = useState(0)            // 0 = all, else N per class (random, fixed seed)
  const [onlyTodo, setOnlyTodo] = useState(false)
  const [i, setI] = useState(0)
  const [pair, setPair] = useState(null)

  const all = useMemo(() => (results?.patches?.features || []).map(f => {
    const p = f.properties; return { ...p, cls: classOf(p, cutoff), key: `${p.job}__${p.id}`, geom: f.geometry }
  }), [results, cutoff])

  const pool = useMemo(() => {
    let q = all.filter(p => classes.has(p.cls))
    if (sample) {
      const by = {}; q.forEach(p => (by[p.cls] ||= []).push(p))
      q = Object.values(by).flatMap(v => v.sort((a, b) => hash(a.key) - hash(b.key)).slice(0, sample))
    }
    return q.sort((a, b) => a.cls.localeCompare(b.cls) || a.village.localeCompare(b.village) || a.id.localeCompare(b.id))
  }, [all, classes, sample])
  const queue = useMemo(() => onlyTodo ? pool.filter(p => !labels[p.key]) : pool, [pool, onlyTodo, labels])
  const cur = queue[Math.min(i, queue.length - 1)]

  useEffect(() => { setI(0) }, [classes, sample, onlyTodo])
  useEffect(() => {
    setPair(null); if (!cur) return
    fetch(`/api/eval/pair/${cur.job}/${cur.id}`).then(r => r.json()).then(setPair).catch(() => {})
    queue.slice(i + 1, i + 4).forEach(n => ['before', 'after'].forEach(s => { new Image().src = `/api/eval/chip/${n.job}/${n.id}/${s}` }))
  }, [cur?.key])

  const mark = useCallback((k) => {
    if (!cur) return
    setLabel(cur.key, labels[cur.key]?.label === k ? null : k)
    if (!onlyTodo) setI(x => Math.min(x + 1, queue.length - 1))
  }, [cur, labels, onlyTodo, queue.length])

  useEffect(() => {
    const h = (e) => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return
      const l = LABELS.find(l => l.key === e.key); if (l) return mark(l.k)
      if (e.key === 'ArrowRight') setI(x => Math.min(x + 1, queue.length - 1))
      if (e.key === 'ArrowLeft') setI(x => Math.max(x - 1, 0))
    }
    window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h)
  }, [mark, queue.length])

  // metrics over the current pool (precision = NEW + CLR share of judged, UNSURE excluded)
  const metrics = useMemo(() => {
    const m = {}
    pool.forEach(p => {
      const r = m[p.cls] ||= { n: 0, judged: 0, pos: 0, reno: 0, area: 0, areaPos: 0 }
      r.n++; const l = labels[p.key]?.label
      if (l && l !== 'UNSURE') { r.judged++; r.area += +p.area_m2; if (POS.has(l)) { r.pos++; r.areaPos += +p.area_m2 } if (l === 'RENO') r.reno++ }
    })
    const newCls = ['NEW_OPEN', 'NEW_INFILL', 'NEW_BARE'].filter(c => m[c])
    if (newCls.length > 1) m['ALL NEW'] = newCls.reduce((a, c) => ({ n: a.n + m[c].n, judged: a.judged + m[c].judged, pos: a.pos + m[c].pos, reno: a.reno + m[c].reno, area: a.area + m[c].area, areaPos: a.areaPos + m[c].areaPos }), { n: 0, judged: 0, pos: 0, reno: 0, area: 0, areaPos: 0 })
    return m
  }, [pool, labels])
  const done = pool.filter(p => labels[p.key]).length

  if (!all.length) return <div className="eval empty">Select villages that have results (left panel), then come back here.</div>
  return (
    <div className="eval">
      <div className="ev-top">
        <div className="ev-filters">
          {EVAL_CLASSES.map(c => (
            <button key={c} className={classes.has(c) ? 'on' : ''} onClick={() => setClasses(s => { const n = new Set(s); n.has(c) ? n.delete(c) : n.add(c); return n })}>
              <i style={{ background: colorOf[c] }} />{c} <span className="mono">{all.filter(p => p.cls === c).length}</span>
            </button>
          ))}
        </div>
        <div className="ev-filters">
          <label><Shuffle size={13} /> Sample per class
            <select value={sample} onChange={e => setSample(+e.target.value)}>
              {[0, 25, 50, 100].map(v => <option key={v} value={v}>{v ? `random ${v}` : 'all'}</option>)}
            </select></label>
          <label className="chk"><input type="checkbox" checked={onlyTodo} onChange={e => setOnlyTodo(e.target.checked)} /> only unlabelled</label>
          <span className="mono muted">{done} / {pool.length} labelled</span>
        </div>
      </div>

      {cur ? (
        <div className="ev-main">
          <div className="ev-head">
            <button className="nav" onClick={() => setI(x => Math.max(x - 1, 0))}><ChevronLeft size={18} /></button>
            <div>
              <div className="ev-id"><i style={{ background: colorOf[cur.cls] }} />{cur.cls} · {cur.id}</div>
              <div className="muted small">{cur.village} · {Math.round(cur.area_m2)} m²{cur.score != null ? ` · L1 ${(+cur.score).toFixed(2)}` : ''}{cur.trigger ? ` · ${cur.trigger}` : ''} · {Math.min(i, queue.length - 1) + 1} / {queue.length}</div>
            </div>
            <button className="nav" onClick={() => setI(x => Math.min(x + 1, queue.length - 1))}><ChevronRight size={18} /></button>
            <button className="maplink" onClick={() => showOnMap(cur)}><MapPin size={13} /> map</button>
          </div>
          <div className="ev-imgs">
            {['before', 'after'].map(s => {
              const m = pair?.[s]
              return (
                <figure key={s}>
                  <img src={`/api/eval/chip/${cur.job}/${cur.id}/${s}`} alt={s} />
                  <figcaption>
                    <b>{s === 'before' ? 'BEFORE' : 'AFTER'}</b>{' '}
                    {pair ? (m ? <>Wayback {m.capture} · {m.res} m <span className="muted">(release {m.release})</span></> : <span className="warn">no Wayback {s === 'before' ? '≤ Mar 2025' : '2026'} → Sentinel-2 {s === 'before' ? '2025' : '2026'} (10 m)</span>) : 'finding imagery…'}
                  </figcaption>
                </figure>
              )
            })}
          </div>
          <div className="ev-btns">
            {LABELS.map(l => (
              <button key={l.k} className={`lb ${l.pos ? 'pos' : l.pos === false ? 'neg' : 'uns'} ${labels[cur.key]?.label === l.k ? 'on' : ''}`} onClick={() => mark(l.k)}>
                <span className="kbd">{l.key}</span>{l.txt}
              </button>
            ))}
          </div>
          {labels[cur.key] && <div className="muted small">labelled {labels[cur.key].label} by {labels[cur.key].by} · {labels[cur.key].t}</div>}
        </div>
      ) : <div className="eval empty">Nothing left in this queue.</div>}

      <table className="tbl ev-met">
        <thead><tr><th>Class</th><th>Patches</th><th>Judged</th><th>New+CLR</th><th>Precision</th><th>95% CI</th><th>Area prec.</th></tr></thead>
        <tbody>{Object.entries(metrics).map(([c, r]) => {
          const [lo, hi] = wilson(r.pos, r.judged)
          return <tr key={c} className={c === 'ALL NEW' ? 'tot' : ''}><td><i style={{ background: colorOf[c] || '#fff' }} />{c}</td><td>{r.n}</td><td>{r.judged}</td><td>{r.pos}</td>
            <td>{r.judged ? (r.pos / r.judged).toFixed(2) : '–'}</td><td>{r.judged ? `${lo.toFixed(2)}–${hi.toFixed(2)}` : '–'}</td><td>{r.area ? (r.areaPos / r.area).toFixed(2) : '–'}</td></tr>
        })}</tbody>
      </table>
      <div className="muted small">Keys: 1–6 label · ← → move. Precision = (New + Construction) / judged, Unsure excluded. For REPAINT and DROPPED, a low value is good.</div>
    </div>
  )
}
