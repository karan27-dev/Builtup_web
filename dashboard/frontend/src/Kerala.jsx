import React, { useEffect, useMemo, useState } from 'react'
import { Eye, EyeOff, RefreshCw, X } from 'lucide-react'

export const KCOL = { NEW_BUILTUP: '#ff3b3b', CLR: '#ffa31a' }
export const TCOL = { Plain: '#157f3b', Rolling: '#a15c00', Hilly: '#b93815' }
const fmt = n => (n == null ? '–' : typeof n === 'number' ? n.toLocaleString('en-IN') : n)

const COLS = [
  ['rank_builtup', 'Rank'], ['name', 'Village / town'], ['district', 'District'], ['terrain', 'Terrain'], ['model', 'Model'],
  ['grid_builtup', 'New built-up grids'], ['grid_clr', 'CLR grids'], ['grid_village', 'Village grids'], ['growth_pct', 'Growth %'],
  ['rank_clr', 'CLR rank'], ['p300_builtup', 'New built 300 m²'], ['p300_clr', 'CLR 300 m²'],
  ['ntl_rank', 'NTL rank'], ['ntl_cagr_pct', 'NTL CAGR %'],
]

function Toggle({ on, set, color, label, n }) {
  return (
    <button className={'k-tog' + (on ? ' on' : '')} onClick={() => set(!on)}>
      {on ? <Eye size={14} /> : <EyeOff size={14} />}<i style={{ background: color }} />{label}<b>{n != null ? fmt(n) : ''}</b>
    </button>
  )
}

export default function Kerala({ kdata, reload, kvis, setKvis, flyTo, close, kblocks, loadBlocks }) {
  const [sort, setSort] = useState(['rank_builtup', 1])
  const [dist, setDist] = useState('')
  const [terr, setTerr] = useState('')
  const [q, setQ] = useState('')
  const S = kdata?.summary
  const all = kdata?.ranking || []
  const rows = useMemo(() => {
    const r = all.filter(x => (!dist || x.district === dist) && (!terr || x.terrain === terr) &&
      (!q || (x.name || '').toLowerCase().includes(q.toLowerCase()) || String(x.village_code).includes(q)))
    const [k, d] = sort
    return [...r].sort((a, b) => {
      const x = a[k], y = b[k]
      if (x == null && y == null) return 0
      if (x == null) return 1
      if (y == null) return -1
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * d
    })
  }, [all, sort, dist, terr, q])
  const districts = useMemo(() => [...new Set(all.map(r => r.district))].sort(), [all])
  const set = k => v => setKvis(s => ({ ...s, [k]: v }))
  // 300 m² patches are big: load them per district (filter or clicked row)
  const patchOn = kvis.patchB || kvis.patchC
  useEffect(() => { if (patchOn && dist) loadBlocks(dist) }, [patchOn, dist])
  const loaded = Object.keys(kblocks || {}).filter(d => kblocks[d] !== 'loading')
  const loading = Object.keys(kblocks || {}).filter(d => kblocks[d] === 'loading')

  if (!kdata) return <div className="kpanel"><div className="k-empty">Loading Kerala results…</div></div>
  if (kdata.error) return <div className="kpanel"><div className="k-empty">{kdata.error}</div></div>
  const T = S.by_terrain

  return (
    <div className="kpanel">
      <div className="k-head">
        <div>
          <div className="k-eyebrow">Kerala · all-terrain ranking</div>
          <h3>New built-up &amp; clear construction, 2025 → 2026</h3>
          <div className="k-sub">{fmt(T.All.villages)} villages &amp; towns ranked by new built-up 300 m × 300 m grids (rank 1 = most) · plain + 67 leftover rolling = Karan run, other rolling / hilly = Sneha (built_pulse)</div>
        </div>
        <div className="k-btns">
          <button onClick={reload} title="Reload"><RefreshCw size={14} /></button>
          <button onClick={close} title="Close"><X size={14} /></button>
        </div>
      </div>

      <div className="k-tiles">
        <div><b>{fmt(T.All.villages)}</b><span>villages &amp; towns</span></div>
        <div style={{ borderColor: KCOL.NEW_BUILTUP }}><b>{fmt(T.All.grid_builtup)}</b><span>new built-up grids (300 m)</span></div>
        <div style={{ borderColor: KCOL.CLR }}><b>{fmt(T.All.grid_clr)}</b><span>CLR grids (300 m)</span></div>
        <div><b>{T.All.growth_pct}%</b><span>growth · built-up ÷ {fmt(T.All.grid_village)} village grids</span></div>
      </div>
      <table className="k-terr">
        <thead><tr><th>Terrain</th><th>Villages</th><th>Built-up grids</th><th>CLR grids</th><th>Growth</th></tr></thead>
        <tbody>{['Plain', 'Rolling', 'Hilly'].map(t => T[t] && (
          <tr key={t} className={terr === t ? 'on' : ''} onClick={() => setTerr(terr === t ? '' : t)}>
            <td><i style={{ background: TCOL[t] }} />{t}</td><td>{fmt(T[t].villages)}</td><td>{fmt(T[t].grid_builtup)}</td><td>{fmt(T[t].grid_clr)}</td><td>{T[t].growth_pct}%</td>
          </tr>))}</tbody>
      </table>

      <div className="k-layers">
        <Toggle on={kvis.gridB} set={set('gridB')} color={KCOL.NEW_BUILTUP} label="300 m grid · new built-up" n={S.map_grid_builtup} />
        <Toggle on={kvis.gridC} set={set('gridC')} color={KCOL.CLR} label="300 m grid · clear construction" n={S.map_grid_clr} />
        <Toggle on={kvis.patchB} set={set('patchB')} color={KCOL.NEW_BUILTUP} label="Patches 300 m² · new built-up" n={S.blocks_builtup} />
        <Toggle on={kvis.patchC} set={set('patchC')} color={KCOL.CLR} label="Patches 300 m² · clear construction" n={S.blocks_clr} />
        <Toggle on={kvis.focus} set={set('focus')} color="#ffffff" label="Selected village boundary" />
      </div>
      {patchOn && <div className="k-hint">
        300 m² patches load per district — pick a district below or click a village row.
        {loaded.length > 0 && <> Shown: {loaded.join(', ')}.</>}{loading.length > 0 && <> Loading {loading.join(', ')}…</>}
      </div>}

      <div className="k-filter">
        <select value={dist} onChange={e => setDist(e.target.value)}>
          <option value="">All districts</option>
          {districts.map(d => <option key={d}>{d}</option>)}
        </select>
        <select value={terr} onChange={e => setTerr(e.target.value)}>
          <option value="">All terrains</option>
          {['Plain', 'Rolling', 'Hilly'].map(t => <option key={t}>{t}</option>)}
        </select>
        <input placeholder="search village / town / code" value={q} onChange={e => setQ(e.target.value)} />
        <span className="k-count">{rows.length}</span>
        <a href="/kerala/all/ranking.csv" download="Kerala_all_terrains_ranking.csv">CSV</a>
      </div>

      <div className="k-table">
        <table>
          <thead><tr>{COLS.map(([k, l]) => (
            <th key={k} onClick={() => setSort(([s, d]) => [k, s === k ? -d : (['name', 'district', 'terrain', 'model'].includes(k) || k.startsWith('rank') || k === 'ntl_rank' ? 1 : -1)])}>
              {l}{sort[0] === k ? (sort[1] > 0 ? ' ▲' : ' ▼') : ''}</th>))}</tr></thead>
          <tbody>
            {rows.map(r => (
              <tr key={r.village_code} onClick={() => { flyTo(r.village_code); if (patchOn) loadBlocks(r.district) }}>
                {COLS.map(([k]) => <td key={k} className={k === 'name' ? 'nm' : ''}>
                  {k === 'name' ? <>{r.name}<em>{r.village_code}</em></>
                    : k === 'terrain' ? <span className="k-t" style={{ color: TCOL[r.terrain] }}>{r.terrain}</span>
                    : k === 'model' ? <span className="k-m">{r.model === 'Logistic regression' ? 'LR' : r.model === 'Random Forest' ? 'RF' : 'RF v3'}</span>
                    : k === 'growth_pct' ? `${r.growth_pct}%` : fmt(r[k])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="k-note">
        Rank = by new built-up 300 m × 300 m grids (ties: CLR grids, then growth). A grid counts when it holds ≥ 100 m² of that change. Growth = new built-up grids ÷ village grids.
        300 m² columns = changed area ÷ 300 m² (Sneha's unit). Plain: Jan–Mar 2025 vs 2026, verifier p ≥ 0.48. Rolling 5–7.5°: logistic regression; 7.5°+ and hilly: Random Forest ensemble v3 (Nov–Mar seasons). The 67 leftover rolling units: Jan–Mar, LR (5–7.5°) / Random Forest (7.5°+). Night lights: VIIRS Jan–Feb 2023–2026 (towns computed the same way).
        Model output, not photo-checked. Towns 803288 / 803306: only the Paravur / Karunagappally parts are included.
      </div>
    </div>
  )
}
