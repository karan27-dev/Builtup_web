const j = async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d.error || r.statusText); return d }
export const api = {
  health: () => fetch('/api/health').then(j),
  districts: () => fetch('/api/districts').then(j),
  village: (c) => fetch(`/api/village/${c}`).then(j),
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
