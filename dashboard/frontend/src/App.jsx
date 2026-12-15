import React, { useEffect, useMemo, useRef, useState } from 'react'
import { api } from './api.js'
import Sidebar from './Sidebar.jsx'
import MapView from './MapView.jsx'
import Eval from './Eval.jsx'
import Kerala from './Kerala.jsx'

// group touching 300 m² boxes of the same class into one change cluster (= one detected patch)
function clusterBlocks(fc) {
  const F = fc.features, par = F.map((_, i) => i)
  const find = i => { while (par[i] !== i) { par[i] = par[par[i]]; i = par[i] } return i }
  const seen = {}
  F.forEach((f, i) => f.geometry.coordinates[0].slice(0, 4).forEach(([x, y]) => {
    const k = f.properties.c + Math.round(x * 2e4) + '_' + Math.round(y * 2e4)   // ~5 m snap
    if (k in seen) { const a = find(i), b = find(seen[k]); if (a !== b) par[a] = b } else seen[k] = i
  }))
  const S = {}
  F.forEach((f, i) => { const r = find(i), c = f.geometry.coordinates[0]; const s = S[r] || (S[r] = { n: 0, m: 0, x: 0, y: 0 })
    s.n++; s.m += f.properties.m; s.x += (c[0][0] + c[2][0]) / 2; s.y += (c[0][1] + c[2][1]) / 2 })
  F.forEach((f, i) => { const s = S[find(i)]; Object.assign(f.properties, { k: find(i), kn: s.n, km: s.m, kx: +(s.x / s.n).toFixed(6), ky: +(s.y / s.n).toFixed(6) }) })
}

export default function App() {
  const [health, setHealth] = useState(null)
  const [districts, setDistricts] = useState([])
  const [selected, setSelected] = useState([])          // village codes chosen for the run
  const [focus, setFocus] = useState(null)              // code the map flies to
  const [geoms, setGeoms] = useState({})                // code -> Feature
  const [outline, setOutline] = useState(null)          // district outline FC
  const [openDistrict, setOpenDistrict] = useState(null)
  const [results, setResults] = useState(null)
  const [cutoff, setCutoff] = useState(0.5)
  const [job, setJob] = useState(null)
  const [err, setErr] = useState(null)
  const [basemap, setBasemap] = useState('sat')
  const [vis, setVis] = useState({
    pred: false, score: false, boundary: true, outline: true,
    NEW_OPEN: true, NEW_INFILL: true, REPAINT: false, DROPPED: false, NEW_BARE: true, s2_2025: false, s2_2026: false, s1_2025: false, s1_2026: false, wayback: false,
    TOP: true, HIGH: true, KEEP: true, DROP: true, scoreB: false,
  })
  const poll = useRef(null)
  const [mode, setMode] = useState(location.hash === '#ranking' ? 'kerala' : 'map')        // map | kerala (open the ranking panel with #ranking)
  // Kerala plain: 2-class verifier results + 300 m grid + ranking (static files written by kerala_plain/aggregate.py)
  const [kdata, setKdata] = useState(null)
  const [kvis, setKvis] = useState({ gridB: true, gridC: true, patchB: true, patchC: true, focus: true })
  const [kblocks, setKblocks] = useState({})          // district -> FeatureCollection of 300 m² patches | 'loading'
  const [kfocus, setKfocus] = useState(null)          // village code clicked in the ranking
  const loadKerala = async () => {
    try {
      const t = Date.now(), get = async f => { const r = await fetch(`/kerala/all/${f}?t=${t}`); if (!r.ok) throw new Error(f + ' ' + r.status); return r.json() }
      const [summary, ranking, grid] = await Promise.all([get('summary.json'), get('ranking.json'), get('grid.geojson')])
      const names = {}; ranking.forEach(r => { names[r.village_code] = r })
      setKdata({ summary, ranking, grid, names }); setKblocks({})
    } catch (e) { setKdata({ error: 'Kerala results not found: ' + e.message }) }
  }
  const loadBlocks = async (d) => {
    if (!d || kblocks[d]) return
    setKblocks(b => ({ ...b, [d]: 'loading' }))
    try {
      const r = await fetch(`/kerala/all/blocks/${d.replace(/[^A-Za-z]/g, '_')}.geojson`)
      const fc = await r.json(); clusterBlocks(fc); setKblocks(b => ({ ...b, [d]: fc }))
    } catch (e) { setErr('Patches ' + d + ': ' + e.message); setKblocks(b => { const n = { ...b }; delete n[d]; return n }) }
  }
  useEffect(() => { if (!kdata) loadKerala() }, [])
  useEffect(() => {
    if (!(kvis.patchB || kvis.patchC) || !kdata?.names) return
    const ds = new Set([...selected, focus?.code].filter(Boolean).map(c => kdata.names[c]?.district).filter(Boolean))
    ds.forEach(d => loadBlocks(d))
  }, [kvis.patchB, kvis.patchC, selected.join(','), focus?.code, kdata])
  const [labels, setLabels] = useState({})
  useEffect(() => { api.evalLabels().then(setLabels).catch(() => {}) }, [])
  const setLabel = (key, label) => {
    setLabels(l => { const n = { ...l }; if (label) n[key] = { label, by: 'human', t: new Date().toISOString().slice(0, 19) }; else delete n[key]; return n })
    api.setEvalLabel(key, label).catch(e => setErr('Label not saved: ' + e.message))
  }
  const selectCodes = async (codes, on = true) => {
    setSelected(s => on ? [...new Set([...s, ...codes])] : s.filter(c => !codes.includes(c)))
  }
  // Sentinel tile urls (Earth Engine, Jan-Mar composites), fetched when a layer is first switched on
  const [tiles, setTiles] = useState({})
  useEffect(() => {
    ['s2_2025', 's2_2026', 's1_2025', 's1_2026'].forEach(k => {
      if (vis[k] && !tiles[k]) {
        setTiles(t => ({ ...t, [k]: 'loading' }))
        api.tiles(k).then(r => setTiles(t => ({ ...t, [k]: r.url }))).catch(e => { setErr('Sentinel tiles: ' + e.message); setTiles(t => ({ ...t, [k]: null })) })
      }
    })
  }, [vis.s2_2025, vis.s2_2026, vis.s1_2025, vis.s1_2026])
  // Wayback: timeline of distinct captures at the focused village; compare = swipe 2025 vs 2026
  const [wb, setWb] = useState({ key: null, where: null, list: [], after: null, afterList: [], loading: false, before: null, swipe: 0.5 })
  const wbCode = focus?.code ?? selected[selected.length - 1]
  const applyWb = (key, where, req) => {
    setWb(w => ({ ...w, key, where, loading: true, list: [], after: null, afterList: [] }))
    req.then(({ before: list, after, after_list, latest_release }) => {
      const before = (list.filter(r => r.capture < '2025-04-01').pop() || list[list.length - 1])?.id ?? null
      setWb(w => w.key !== key ? w : ({ ...w, list, after, afterList: after_list || [], latest: latest_release, loading: false, before }))
    }).catch(e => { setErr('Wayback: ' + e.message); setWb(w => ({ ...w, loading: false })) })
  }
  const wbPrev = useRef(null)
  useEffect(() => {   // village centre: when the village changes, or when Wayback is turned on with nothing loaded
    const changed = wbPrev.current !== wbCode; wbPrev.current = wbCode
    if (!vis.wayback || !wbCode || wb.key === 'v:' + wbCode) return
    if (!changed && wb.key) return
    applyWb('v:' + wbCode, byCode[wbCode]?.name || kdata?.names?.[wbCode]?.name || String(wbCode), api.wbTimeline(wbCode))
  }, [vis.wayback, wbCode])
  const wbPoint = (lat, lon, label) => {   // from a patch popup: compare 2025 vs 2026 exactly there
    setVis(v => ({ ...v, wayback: true }))
    applyWb(`pt:${lat},${lon}`, label || `${lat}, ${lon}`, fetch(`/api/wayback/point?lat=${lat}&lon=${lon}`).then(r => { if (!r.ok) throw new Error(r.status); return r.json() }))
  }

  useEffect(() => {
    api.health().then(setHealth).catch(e => setErr('Backend not reachable: ' + e.message))
    api.districts().then(setDistricts).catch(() => {})
    api.jobs().then(js => { const r = js.find(x => x.status === 'running' || x.status === 'queued'); if (r) track(r.id) }).catch(() => {})
  }, [])

  const byCode = useMemo(() => {
    const m = {}; districts.forEach(d => d.villages.forEach(v => { m[v.code] = { ...v, district: d.name } })); return m
  }, [districts])

  const ensureGeom = async (code) => {
    if (geoms[code]) return geoms[code]
    const f = await api.village(code); setGeoms(g => ({ ...g, [code]: f })); return f
  }

  const openDist = async (name) => {
    setOpenDistrict(o => o === name ? null : name)
    if (name && name !== openDistrict) api.outline(name).then(setOutline).catch(() => {})
  }

  const toggleVillage = async (code) => {
    const on = !selected.includes(code)
    setSelected(s => on ? [...s, code] : s.filter(c => c !== code))
    if (on) { try { await ensureGeom(code); setFocus({ code, t: Date.now() }) } catch (e) { setErr('Zoom: ' + e.message) } }
  }
  const focusVillage = async (code) => {
    try { await ensureGeom(code); setFocus({ code, t: Date.now() }) } catch (e) { setErr('Zoom: ' + e.message) }
  }
  const focusDistrict = async (name) => {   // fly to a district and outline its villages
    try {
      const m = await api.villageMap()
      const features = (kdata?.ranking || []).filter(r => r.district === name && m[r.village_code])
        .map(r => ({ ...m[r.village_code], properties: { ...m[r.village_code].properties, name: r.name } }))
      const fc = { type: 'FeatureCollection', features }
      setOutline(fc); setOpenDistrict(name); setVis(v => ({ ...v, outline: true })); setFocus({ geom: fc, t: Date.now() })
    } catch (e) { setErr('Zoom: ' + e.message) }
  }

  // load existing results for whatever is selected
  const refreshResults = (codes = selected) => {
    if (!codes.length) { setResults(null); return }
    api.results(codes).then(setResults).catch(e => setErr(e.message))
  }
  useEffect(() => { refreshResults() }, [selected.join(',')])

  const track = (id) => {
    clearInterval(poll.current)
    const tick = () => api.job(id).then(j => {
      setJob(j)
      if (j.status === 'done' || j.status === 'failed') {
        clearInterval(poll.current)
        api.districts().then(setDistricts)
        if (j.status === 'done') refreshResults(j.codes)
      }
    })
    tick(); poll.current = setInterval(tick, 3000)
  }

  const run = async () => {
    setErr(null)
    try { const r = await api.run(selected, cutoff); track(r.job) } catch (e) { setErr(e.message) }
  }

  const selFeatures = selected.map(c => geoms[c]).filter(Boolean)

  return (
    <div className="app">
      <Sidebar {...{
        health, districts, byCode, selected, openDistrict, openDist, toggleVillage, focusVillage, focusDistrict,
        clear: () => setSelected([]), cutoff, setCutoff, run, job, results, vis, setVis, err, basemap, setBasemap, wb, setWb, wbName: byCode[wbCode]?.name, tiles, mode, setMode, selectCodes, krank: kdata?.names, kranking: kdata?.ranking, ksum: kdata?.summary ? { ...kdata.summary.by_terrain.All, ...kdata.summary } : null, kvis, setKvis, kblocks,
      }} />
      {mode === 'eval' && <div className="eval-wrap"><Eval {...{ results, cutoff, labels, setLabel,
        showOnMap: (p) => { setMode('map'); setFocus({ code: p.village_code, geom: { type: 'Feature', geometry: p.geom }, t: Date.now() }) } }} /></div>}
      {mode === 'kerala' && <Kerala {...{ kdata, reload: loadKerala, kvis, setKvis, kblocks, loadBlocks, close: () => setMode('map'),
        flyTo: (code) => { setKfocus(code); focusVillage(code) } }} />}
      <MapView {...{ focus, geoms, selFeatures, outline: openDistrict ? outline : null, results, cutoff, vis, basemap, byCode, toggleVillage, selected, wb, setWb, tiles,
        kdata, kvis, kblocks, wbPoint, kfocus: mode === 'kerala' && kvis.focus ? geoms[kfocus] : (focus?.code ? geoms[focus.code] || null : null) }} />
    </div>
  )
}
