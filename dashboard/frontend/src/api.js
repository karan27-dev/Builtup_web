const j = async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d.error || r.statusText); return d }
// village boundaries ship as a static file (works without the backend)
let VG = null
const vgeo = () => VG || (VG = fetch('/kerala/all/villages.geojson').then(r => r.json()).then(fc => {
  const m = {}; fc.features.forEach(f => { f.properties.VILLAGE_CODE = f.properties.code; m[f.properties.code] = f }); return m
}).catch(e => { VG = null; throw e }))
export const api = {
  villageMap: vgeo,
  health: () => fetch('/api/health').then(j),
  districts: () => fetch('/api/districts').then(j),
  village: (c) => vgeo().then(m => { if (!m[c]) throw new Error('no boundary for ' + c); return m[c] }),
  outline: (d) => fetch(`/api/district/${encodeURIComponent(d)}/outline`).then(j),
  run: (codes, cutoff) => fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ codes, cutoff }) }).then(j),
  job: (id) => fetch(`/api/jobs/${id}`).then(j),
  jobs: () => fetch('/api/jobs').then(j),
  wbTimeline: (c) => fetch(`/api/wayback/timeline/${c}`).then(j),
  wbReleases: () => fetch('/api/wayback/releases').then(j),
  tiles: (layer) => fetch(`/api/tiles/${layer}`).then(j),
  evalLabels: () => fetch('/api/eval/labels').then(j),
  setEvalLabel: (key, label) => fetch('/api/eval/label', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key, label }) }).then(j),
  results: (codes) => fetch(`/api/results?codes=${codes.join(',')}`).then(j),
}
