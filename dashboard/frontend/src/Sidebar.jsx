import React, { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, Eye, EyeOff, Search, Play, Loader2, Check, X, Crosshair, AlertTriangle, Layers, MapPin, BarChart3, Info, Map as MapIcon } from 'lucide-react'
import { PRED, TIERS, classOf, tierOf } from './layers.js'

const Section = ({ icon: I, title, right, children, defaultOpen = true }) => {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="sec">
      <div className="sec-h" onClick={() => setOpen(!open)}>
        <div className="sec-t">{open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}<I size={14} className="muted" />{title}</div>
        <div onClick={e => e.stopPropagation()}>{right}</div>
      </div>
      {open && <div className="sec-b">{children}</div>}
    </div>
  )
}

const EyeBtn = ({ on, onClick }) => (
  <button className={`eye ${on ? 'on' : ''}`} onClick={e => { e.stopPropagation(); onClick() }}>{on ? <Eye size={14} /> : <EyeOff size={14} />}</button>
)

const Row = ({ color, title, sub, value, on, onToggle, hollow = true }) => (
  <div className="lrow" onClick={onToggle}>
    <div className="lrow-l">
      <span className={hollow ? 'pill' : 'sw'} style={hollow ? { borderColor: color } : { background: color }} />
      <div><div className="lrow-t">{title}</div>{sub && <div className="lrow-s">{sub}</div>}</div>
    </div>
    <div className="lrow-r"><span className="mono">{value}</span><EyeBtn on={on} onClick={onToggle} /></div>
  </div>
)

const STEP_ORDER = ['p1', 'p2', 'p2c', 'p3a', 'p3b', 'p4', 'p5']

export default function Sidebar({ health, districts, byCode, selected, openDistrict, openDist, toggleVillage, focusVillage, focusDistrict, clear,
  cutoff, setCutoff, run, job, results, vis, setVis, err, basemap, setBasemap, wb, setWb, wbName, tiles, mode, setMode, selectCodes, krank, kranking, ksum, kvis, setKvis, kblocks }) {
  const [q, setQ] = useState('')
  const [showTowns, setShowTowns] = useState(true)
  const tog = (k) => setVis(v => ({ ...v, [k]: !v[k] }))
  const running = job && (job.status === 'running' || job.status === 'queued')

  const ql = q.trim().toLowerCase()
  // flat Kerala ranking (1 = most new built-up 300 m grids)
  const R = krank || {}
  const filtered = useMemo(() => (kranking || []).filter(v => (showTowns || !v.name.startsWith('Town ')) &&
    (!ql || v.name.toLowerCase().includes(ql) || String(v.village_code).includes(ql) || (v.taluk || '').toLowerCase().includes(ql) || (v.district || '').toLowerCase().includes(ql))),
    [kranking, ql, showTowns])
  const [nShow, setNShow] = useState(150)
  // district ranking: sum of village 300 m grids, rank 1 = most new built-up grids
  const drank = useMemo(() => {
    const m = {}
    ;(kranking || []).forEach(v => { const d = m[v.district] || (m[v.district] = { name: v.district, n: 0, g: 0, b: 0, c: 0 })
      d.n++; d.g += v.grid_village || 0; d.b += v.grid_builtup || 0; d.c += v.grid_clr || 0 })
    return Object.values(m).sort((a, b) => b.b - a.b).map((d, i) => ({ ...d, rank: i + 1, gr: d.g ? (100 * d.b / d.g).toFixed(1) : '0.0' }))
  }, [kranking])
  const kt = k => setKvis(v => ({ ...v, [k]: !v[k] }))
  const selR = selected.map(c => R[c]).filter(Boolean)
  const sumSel = k => selR.reduce((s, v) => s + (v[k] || 0), 0)

  // stats with the live cut-off
  const P = results?.patches?.features?.map(f => f.properties) || []
  const st = useMemo(() => {
    const s = { NEW_OPEN: [0, 0], NEW_INFILL: [0, 0], REPAINT: [0, 0], DROPPED: [0, 0], NEW_BARE: [0, 0], A: 0, B: 0, C: 0, TOP: 0, HIGH: 0, KEEP: 0, DROP: 0 }
    P.forEach(p => {
      const c = classOf(p, cutoff); s[c][0]++; s[c][1] += +p.area_m2 || 0
      if (p.branch === 'A_DW') { s.A++; const t = tierOf(p.score); if (s[t] != null) s[t]++ } else if (p.branch === 'C_BARE') s.C++; else s.B++
    })
    return s
  }, [P, cutoff])
  const ha = (m2) => (m2 / 1e4).toFixed(2)
  const nCand = results?.n_candidates || 0

  const perVillage = useMemo(() => {
    const m = {}
    P.forEach(p => {
      const r = m[p.village_code] ||= { code: p.village_code, name: p.village, open: 0, infill: 0, bare: 0, repaint: 0, area: 0 }
      const c = classOf(p, cutoff)
      if (c === 'NEW_OPEN') { r.open++; r.area += +p.area_m2 } else if (c === 'NEW_INFILL') { r.infill++; r.area += +p.area_m2 } else if (c === 'NEW_BARE') { r.bare++; r.area += +p.area_m2 } else if (c === 'REPAINT') r.repaint++
    })
    return Object.values(m).sort((a, b) => (b.open + b.infill + b.bare) - (a.open + a.infill + a.bare))
  }, [P, cutoff])
  const notRun = selected.filter(c => !byCode[c]?.last_run)

  return (
    <aside className="side">
      <div className="side-head">
        <div className="eyebrow">Kerala · New built-up detection</div>
        <h1>Village Change Dashboard</h1>
        <div className="sub">2025 → 2026 · new built-up &amp; clear construction (CLR) · 300 m grids · all Kerala terrains</div>
        <div className="status">
          <span className={`led ${health ? (health.gee_project || health.gee_auth === 'key' ? 'ok' : 'warn') : 'bad'}`} />
          {health ? <>GEE: <b>{health.gee_project || (health.gee_auth === 'key' ? 'service key' : 'not set')}</b></> : 'backend offline'}
        </div>
        <div className="modes">
          <button className={mode === 'map' ? 'on' : ''} onClick={() => setMode('map')}>Map</button>
          <button className={mode === 'kerala' ? 'on' : ''} onClick={() => setMode('kerala')}>Kerala · all-terrain ranking</button>
        </div>
        {err && <div className="err"><AlertTriangle size={13} /> {err}</div>}
      </div>

      <div className="side-scroll">
        {/* ---------------- Study area ---------------- */}
        <Section icon={MapPin} title={`Village ranking · ${filtered.length.toLocaleString('en-IN')}`} right={<span className="muted small">{selected.length} selected</span>}>
          <div className="search"><Search size={14} /><input placeholder="Search village, town, taluk, district or code" value={q} onChange={e => { setQ(e.target.value); setNShow(150) }} /></div>
          <label className="chk small"><input type="checkbox" checked={showTowns} onChange={e => setShowTowns(e.target.checked)} /> include census / statutory towns (unnamed)</label>
          <div className="rhead small muted"><span>Rank</span><span>Village · district</span><span title="new built-up / CLR 300 m grids">Built-up / CLR grids</span></div>
          <div className="vlist flat">
            {filtered.slice(0, nShow).map(v => {
              const on = selected.includes(v.village_code)
              return (
                <div key={v.village_code} className={`vrow ${on ? 'on' : ''}`} onClick={() => toggleVillage(v.village_code)}>
                  <span className={`cb ${on ? 'on' : ''}`}>{on && <Check size={11} />}</span>
                  <span className="vrank">#{v.rank_builtup}</span>
                  <div className="v-main">
                    <div className="v-n">{v.name}</div>
                    <div className="v-s">{v.district} · {v.taluk} · {v.village_code} · growth {v.growth_pct}%</div>
                  </div>
                  <span className="vgb">{v.grid_builtup}<i>/{v.grid_clr}</i></span>
                  <span className={`terr ${(v.terrain || '').toLowerCase()}`}>{v.terrain}</span>
                  <button className="icon" title="Zoom to village" onClick={e => { e.stopPropagation(); focusVillage(v.village_code) }}><Crosshair size={13} /></button>
                </div>
              )
            })}
            {filtered.length > nShow && <button className="more" onClick={() => setNShow(n => n + 300)}>Show more ({(filtered.length - nShow).toLocaleString('en-IN')} left)</button>}
            {!kranking && <div className="muted small pad">Loading ranking…</div>}
          </div>
        </Section>

        {/* ---------------- District ranking ---------------- */}
        <Section icon={MapIcon} title={`District ranking · ${drank.length}`} right={<span className="muted small">click to zoom</span>}>
          <div className="rhead small muted"><span>Rank</span><span>District · villages · growth</span><span title="new built-up / CLR 300 m grids">Built-up / CLR grids</span></div>
          <div className="vlist flat">
            {drank.map(d => (
              <div key={d.name} className={`vrow ${openDistrict === d.name ? 'on' : ''}`} onClick={() => focusDistrict(d.name)}>
                <span className="vrank">#{d.rank}</span>
                <div className="v-main">
                  <div className="v-n">{d.name}</div>
                  <div className="v-s">{d.n} villages · {d.g.toLocaleString('en-IN')} grids · growth {d.gr}%</div>
                </div>
                <span className="vgb">{d.b.toLocaleString('en-IN')}<i>/{d.c.toLocaleString('en-IN')}</i></span>
                <button className="icon" title="Zoom to district" onClick={e => { e.stopPropagation(); focusDistrict(d.name) }}><Crosshair size={13} /></button>
              </div>
            ))}
            {!kranking && <div className="muted small pad">Loading ranking…</div>}
          </div>
        </Section>

        {/* ---------------- Results: 2 classes ---------------- */}
        <Section icon={BarChart3} title="Prediction results" right={selected.length > 0 ? <button className="link" onClick={clear}>clear selection</button> : <span className="muted small">all Kerala</span>}>
          {selected.length > 0 && <div className="chips">
            {selected.map(c => (
              <span key={c} className="chip" onClick={() => focusVillage(c)}>
                {byCode[c]?.name || R[c]?.name || c}<X size={11} onClick={e => { e.stopPropagation(); toggleVillage(c) }} />
              </span>
            ))}
          </div>}
          <div className="kpis">
            <div className="kpi"><div className="kpi-v" style={{ color: '#d92d20' }}>{(selR.length ? sumSel('grid_builtup') : ksum?.grid_builtup ?? 0).toLocaleString('en-IN')}</div><div className="kpi-l">New built-up grids</div></div>
            <div className="kpi"><div className="kpi-v" style={{ color: '#c26a00' }}>{(selR.length ? sumSel('grid_clr') : ksum?.grid_clr ?? 0).toLocaleString('en-IN')}</div><div className="kpi-l">CLR grids</div></div>
            <div className="kpi"><div className="kpi-v">{selR.length ? (sumSel('grid_village') ? (100 * sumSel('grid_builtup') / sumSel('grid_village')).toFixed(1) : '0') : ksum?.growth_pct}%</div><div className="kpi-l">Growth</div></div>
          </div>
          {selR.length > 0 && (
            <table className="tbl">
              <thead><tr><th>Rank</th><th>Village</th><th>Built-up</th><th>CLR</th><th>Grids</th><th>Growth</th></tr></thead>
              <tbody>{[...selR].sort((a, b) => a.rank_builtup - b.rank_builtup).map(r => (
                <tr key={r.village_code} className="click" onClick={() => focusVillage(r.village_code)}><td>#{r.rank_builtup}</td><td>{r.name}</td><td>{r.grid_builtup}</td><td>{r.grid_clr}</td><td>{r.grid_village}</td><td>{r.growth_pct}%</td></tr>
              ))}</tbody>
            </table>
          )}
          <div className="muted small pad">300 m × 300 m grids. All branches (A, B, C and Sneha's models) are merged into these two classes.</div>
        </Section>

        {/* ---------------- Layers ---------------- */}
        <Section icon={Layers} title="Map layers">
          <div className="lgrp">
            <div className="lgrp-h"><span>Prediction layer · 2 classes</span></div>
            <Row color="#ff3b3b" title="New built-up · 300 m grid" sub="grid with ≥ 100 m² new building" value={(ksum?.map_grid_builtup ?? 0).toLocaleString('en-IN')} on={kvis.gridB} onToggle={() => kt('gridB')} />
            <Row color="#ffa31a" title="CLR · 300 m grid" sub="clear / construction site" value={(ksum?.map_grid_clr ?? 0).toLocaleString('en-IN')} on={kvis.gridC} onToggle={() => kt('gridC')} />
            <Row hollow={false} color="#ff3b3b" title="New built-up · 300 m² patches" sub="loads for districts of selected villages" value={(ksum?.blocks_builtup ?? 0).toLocaleString('en-IN')} on={kvis.patchB} onToggle={() => kt('patchB')} />
            <Row hollow={false} color="#ffa31a" title="CLR · 300 m² patches" sub="loads for districts of selected villages" value={(ksum?.blocks_clr ?? 0).toLocaleString('en-IN')} on={kvis.patchC} onToggle={() => kt('patchC')} />
            {(kvis.patchB || kvis.patchC) && <div className="muted small" style={{ padding: '2px 8px' }}>
              {selected.length ? <>Patches shown: {Object.keys(kblocks || {}).map(d => kblocks[d] === 'loading' ? d + ' (loading…)' : d).join(', ') || '–'}</> : 'Select a village to load its district\'s patches.'}</div>}
          </div>
          <div className="lgrp-h sat-h"><span>Satellite imagery</span></div>
          <div className="lgrp sat">
            <div className="lgrp-h"><span>Esri Wayback · 2025 vs 2026</span><EyeBtn on={vis.wayback} onClick={() => tog('wayback')} /></div>
            {vis.wayback && (
              <div className="wb">
                {!wb.where ? <div className="muted small">Select a village, or click a patch on the map and press “Compare 2025 ↔ 2026 here”.</div>
                  : wb.loading ? <div className="muted small"><Loader2 size={12} className="spin" /> Finding Wayback captures at {wb.where}…</div> : <>
                  <div className="wb-where">At <b>{wb.where}</b>{wb.latest ? <> · newest Wayback release {wb.latest}</> : null}</div>
                  <label className="wbsel">Left · before<select value={wb.before ?? ''} onChange={e => setWb(w => ({ ...w, before: +e.target.value }))}>
                    {!wb.list.length && <option value="">no 2025 capture</option>}
                    {wb.list.map(r => <option key={r.id} value={r.id}>{r.capture}{r.res ? ` · ${r.res} m` : ''}</option>)}</select></label>
                  <label className="wbsel">Right · after<select value={wb.after?.id ?? ''} onChange={e => setWb(w => ({ ...w, after: (w.afterList || []).find(r => r.id === +e.target.value) || w.after }))}>
                    {(wb.afterList?.length ? wb.afterList : wb.after ? [wb.after] : []).map(r => <option key={r.id} value={r.id}>{r.capture || 'date n/a'}{r.res ? ` · ${r.res} m` : ''}</option>)}</select></label>
                  {wb.after?.capture && wb.after.capture < '2026-01-01' && <div className="err small"><AlertTriangle size={12} /> No 2026 Wayback capture here yet; the right side shows {wb.after.capture}.</div>}
                  <div className="muted small">Dates are real capture dates at this spot. Drag ⟷ on the map to swipe.</div>
                </>}
              </div>
            )}
          </div>
          <div className="lgrp sat">
            <div className="lgrp-h"><span>Sentinel-2 · true colour, Jan–Mar (10 m)</span></div>
            {[['s2_2025', '2025'], ['s2_2026', '2026']].map(([k, y]) => (
              <Row key={k} hollow={false} color={y === '2025' ? '#8d6e63' : '#66bb6a'} title={`Sentinel-2 ${y}`} sub="cloud-masked median"
                value={tiles?.[k] === 'loading' ? 'loading…' : ''} on={vis[k]} onToggle={() => tog(k)} />
            ))}
          </div>
          <div className="lgrp sat">
            <div className="lgrp-h"><span>Sentinel-1 · radar VV, Jan–Mar (10 m)</span></div>
            {[['s1_2025', '2025'], ['s1_2026', '2026']].map(([k, y]) => (
              <Row key={k} hollow={false} color={y === '2025' ? '#777' : '#ddd'} title={`Sentinel-1 VV ${y}`} sub="bright = buildings / hard surfaces"
                value={tiles?.[k] === 'loading' ? 'loading…' : ''} on={vis[k]} onToggle={() => tog(k)} />
            ))}
            <div className="muted small" style={{ padding: '2px 8px' }}>When both years are on, 2026 is drawn on top. Toggle to compare.</div>
          </div>
          <div className="lgrp">
            <div className="lgrp-h"><span>Boundaries</span></div>
            <Row color="#ffffff" title="Selected villages" sub="white outline" value={selected.length} on={vis.boundary} onToggle={() => tog('boundary')} />
            <Row color="#bbbbbb" title="District villages" sub="click to select" value={openDistrict || '–'} on={vis.outline} onToggle={() => tog('outline')} />
          </div>
          <div className="base">
            {[['sat', 'Satellite'], ['hyb', 'Hybrid'], ['esri', 'Esri'], ['osm', 'Streets']].map(([k, l]) => (
              <button key={k} className={basemap === k ? 'on' : ''} onClick={() => setBasemap(k)}>{l}</button>
            ))}
          </div>
        </Section>

        <Section icon={Info} title="Model rules" defaultOpen={false}>
          <div className="rules">
            <b>Branch A, DW rule:</b> P(built) 2025 &lt; 0.30 · drift-corrected rise ≥ 0.15 · Feb rise ≥ 0.15 · ≥ 2 of Jan/Feb/Mar · trees fall · ≥ 3 px.
            Then L1 logistic (32 features) → TOP ≥ 0.65 · HIGH ≥ 0.50 · KEEP ≥ 0.40 · DROP.<br /><br />
            <b>Branch B, infill:</b> outside A (+20 m) · z(Δbright) ≥ 2.5 · persists in ≥ 2 months · ΔNDVI ≤ −0.05 or z(ΔVH) ≥ 1.5.
            5 checks: Δbright ≥ 0.04, bright ≥ 0.10, ΔNDVI ≤ −0.05, ΔVH ≥ 0, ≥ 300 m². Open Buildings 2023 presence ≥ 0.30 → REPAINT.<br /><br />
            Plain terrain (&lt; 5°) is validated. Rolling/hilly precision is lower.
          </div>
        </Section>
      </div>
    </aside>
  )
}
