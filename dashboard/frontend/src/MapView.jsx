import React, { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, TileLayer, GeoJSON, useMap, Pane } from 'react-leaflet'
import L from 'leaflet'
import { classOf, colorOf, tierOf } from './layers.js'
import { KCOL, TCOL } from './Kerala.jsx'

const BASE = {
  sat: { url: 'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}', max: 21 },
  hyb: { url: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}', max: 21 },
  esri: { url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', max: 19 },
  osm: { url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', max: 19 },
}

function Flyer({ focus, geoms }) {
  const map = useMap()
  useEffect(() => {
    const g = focus?.geom || (focus && geoms[focus.code])
    if (!g) return
    const b = L.geoJSON(g).getBounds()
    if (b.isValid()) map.flyToBounds(b, { padding: [40, 40], duration: 1.1, maxZoom: focus.geom ? 18 : 16 })
  }, [focus?.t, geoms[focus?.code]])
  return null
}

// Esri Wayback: single capture, or swipe compare (left = before, right = after)
function Wayback({ wb, setWb, on }) {
  const map = useMap()
  const [, force] = useState(0)
  const byId = Object.fromEntries(wb.list.map(r => [r.id, r]))
  const compare = true
  const before = byId[wb.before], after = wb.after

  useEffect(() => {   // clip the "after" pane to the right of the divider, recomputed on every move
    const clip = () => {
      const pane = map.getPane('wbAfter'); if (!pane) return
      if (!compare || !on) { pane.style.clip = ''; return }
      const nw = map.containerPointToLayerPoint([0, 0]), se = map.containerPointToLayerPoint(map.getSize())
      const x = nw.x + map.getSize().x * wb.swipe
      pane.style.clip = `rect(${nw.y}px, ${se.x}px, ${se.y}px, ${x}px)`
    }
    clip(); map.on('move zoom resize', clip); force(n => n + 1)
    return () => map.off('move zoom resize', clip)
  }, [map, wb.swipe, compare, on])

  if (!on) return null
  const tl = (r, pane) => r && <TileLayer key={pane + r.id} pane={pane} url={r.url} maxZoom={21} maxNativeZoom={19} />
  return <>
    <Pane name="wbBefore" style={{ zIndex: 250 }}>{tl(before, 'wbBefore')}</Pane>
    <Pane name="wbAfter" style={{ zIndex: 260 }}>{compare && tl(after, 'wbAfter')}</Pane>
    {compare && <Divider map={map} wb={wb} setWb={setWb} before={before} after={after} />}
  </>
}

function Divider({ map, wb, setWb, before, after }) {
  const ref = useRef(null)
  const start = (e) => {
    e.preventDefault(); e.stopPropagation(); map.dragging.disable()
    const box = map.getContainer().getBoundingClientRect()
    const mv = (ev) => setWb(w => ({ ...w, swipe: Math.min(0.98, Math.max(0.02, ((ev.touches?.[0] || ev).clientX - box.left) / box.width)) }))
    const up = () => { map.dragging.enable(); window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up) }
    window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up)
  }
  return (
    <div className="swipe" style={{ left: `${wb.swipe * 100}%` }} ref={ref}>
      <div className="swipe-line" />
      <div className="swipe-h" onPointerDown={start}>⟷</div>
      <div className="swipe-lab l">BEFORE · {before ? before.capture : 'no 2025 image'}</div>
      <div className="swipe-lab r">AFTER · {after ? (after.capture || after.release) : '–'}</div>
    </div>
  )
}

const fmt = (v, d = 3) => v == null || v === '' ? '–' : (typeof v === 'number' ? v.toFixed(d) : v)

function popupHtml(p, cls) {
  const rows = p.branch === 'C_BARE'
    ? [['Trigger', p.trigger], ['Δ brightness', fmt(p.d_bright)], ['Brightness after', fmt(p.bright_after)], ['Δ VV (dB)', fmt(p.d_vv, 2)],
       ['Δ VH (dB)', fmt(p.d_vh, 2)], ['NDVI before → after', `${fmt(p.ndvi_before, 2)} → ${fmt(p.ndvi_after, 2)}`], ['Visual label', p.visual_label || '–']]
    : p.branch === 'A_DW'
    ? [['L1 score', fmt(p.score)], ['Tier', p.tier], ['P(built) before', fmt(p.base_before)], ['P(built) after', fmt(p.now_after)],
       ['Rise (drift-corr.)', fmt(p.rise)], ['Feb rise', fmt(p.feb_rise)], ['Trees before → after', `${fmt(p.trees_before, 2)} → ${fmt(p.trees_after, 2)}`]]
    : [['z brightness', fmt(p.z_bright, 2)], ['Δ brightness', fmt(p.d_bright)], ['Brightness after', fmt(p.bright_after)],
       ['Δ NDVI', fmt(p.d_ndvi)], ['Δ VH (dB)', fmt(p.d_vh, 2)], ['OB 2023 presence', fmt(p.t_presence)], ['L1 score (info)', fmt(p.score)]]
  return `<div class="pp"><div class="pp-h"><span class="dot" style="background:${colorOf[cls]}"></span>${cls.replace('_', ' ')}</div>
    <div class="pp-id">${p.id} · ${p.village}</div>
    <table>${[['Branch', p.branch === 'A_DW' ? 'A · DW rule + L1' : p.branch === 'C_BARE' ? 'C · bare → building (test)' : 'B · infill brightness'], ['Area', `${Math.round(p.area_m2)} m²`], ...rows]
      .map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('')}</table>
    <div class="pp-ll">${p._ll}</div></div>`
}

function links(lat, lon) {
  return `<div class="pp-links">
    <a href="https://livingatlas.arcgis.com/wayback/#mapCenter=${lon}%2C${lat}%2C18" target="_blank" rel="noopener">Esri Wayback ↗</a>
    <a href="https://earth.google.com/web/@${lat},${lon},60a,600d,35y,0h,0t,0r" target="_blank" rel="noopener">Google Earth ↗</a>
    <a href="https://www.google.com/maps/@${lat},${lon},180m/data=!3m1!1e3" target="_blank" rel="noopener">Google Maps ↗</a></div>`
}
function kPopup(p, names) {
  const v = names?.[p.v] || {}
  return `<div class="pp"><div class="pp-h"><span class="dot" style="background:${p.c === 'C' ? KCOL.CLR : KCOL.NEW_BUILTUP}"></span>${p.c === 'C' ? 'Clear construction (CLR)' : 'New built-up'} · change cluster</div>
    <div class="pp-id">${v.name || p.v} · ${v.district || ''} · ${v.terrain || ''} · rank #${v.rank_builtup ?? '–'}</div><table>
    <tr><td>Cluster size</td><td><b>${p.kn} × 300 m² boxes</b> ≈ ${(p.km || 0).toLocaleString()} m²</td></tr>
    <tr><td>This box</td><td>20 m × 15 m · ${p.m} m² covered</td></tr>
    <tr><td>300 m grid cell</td><td>${p.g}</td></tr><tr><td>Model</td><td>${v.model || '–'}</td></tr>
    <tr><td>Location</td><td>${p.ky}, ${p.kx}</td></tr></table>
    <button class="pp-btn" data-lat="${p.ky}" data-lon="${p.kx}" data-label="${(v.name || p.v) + ' · patch'}">Compare 2025 ↔ 2026 here</button>${links(p.ky, p.kx)}</div>`
}
function gPopup(p, names) {
  const vs = (p.villages || []).map(c => names?.[c]?.name || c).join(', ')
  return `<div class="pp"><div class="pp-h">300 m × 300 m grid · ${p.class === 'BOTH' ? 'new built-up + CLR' : p.class === 'CLR' ? 'clear construction' : 'new built-up'}</div>
    <div class="pp-id">cell ${p.cell} · ${vs}</div><table>
    <tr><td>New built-up inside</td><td>${p.builtup_m2.toLocaleString()} m²</td></tr><tr><td>CLR inside</td><td>${p.clr_m2.toLocaleString()} m²</td></tr>
    <tr><td>District · terrain</td><td>${p.district || '–'} · ${p.terrain || '–'}</td></tr>
    <tr><td>Source</td><td>${({ plain: 'Karan (plain)', sneha: 'Sneha (rolling/hilly)', karan: 'Karan (leftover rolling)' })[p.source] || p.source.replace(/\+/g, ' + ')}</td></tr></table>${p.lat ? `<button class="pp-btn" data-lat="${p.lat}" data-lon="${p.lon}" data-label="grid ${p.cell}">Compare 2025 ↔ 2026 here</button>` + links(p.lat, p.lon) : ''}</div>`
}

// buttons inside popups (plain HTML): "Compare 2025 ↔ 2026 here" -> Wayback swipe at that point
function PopupHooks({ wbPoint }) {
  const map = useMap()
  useEffect(() => {
    const on = (e) => {
      const el = e.popup.getElement(); if (!el) return
      el.querySelectorAll('.pp-btn').forEach(b => { b.onclick = () => { wbPoint && wbPoint(+b.dataset.lat, +b.dataset.lon, b.dataset.label); map.closePopup(); map.setView([+b.dataset.lat, +b.dataset.lon], Math.max(map.getZoom(), 17)) } })
    }
    map.on('popupopen', on); return () => map.off('popupopen', on)
  }, [map, wbPoint])
  return null
}

export default function MapView({ focus, geoms, selFeatures, outline, results, cutoff, vis, basemap, byCode, toggleVillage, selected, wb, setWb, tiles, kdata, kvis, kblocks, kfocus, wbPoint }) {
  const kGrid = useMemo(() => {
    if (!kdata?.grid) return null
    const f = kdata.grid.features.filter(x => (kvis.gridB && x.properties.class !== 'CLR') || (kvis.gridC && x.properties.class !== 'BUILTUP'))
    return { type: 'FeatureCollection', features: f }
  }, [kdata, kvis.gridB, kvis.gridC])
  const kPatch = useMemo(() => {
    if (!kdata || !(kvis.patchB || kvis.patchC)) return null
    const f = []
    Object.values(kblocks || {}).forEach(fc => { if (fc && fc.features) fc.features.forEach(x => { if ((kvis.patchB && x.properties.c === 'B') || (kvis.patchC && x.properties.c === 'C')) f.push(x) }) })
    return { type: 'FeatureCollection', features: f }
  }, [kdata, kblocks, kvis.patchB, kvis.patchC])
  const patches = results?.patches?.features || []

  // prediction layer: filter by class visibility (Branch A class follows the live cut-off)
  const pred = useMemo(() => ({
    type: 'FeatureCollection',
    features: patches.filter(f => vis[classOf(f.properties, cutoff)]),
  }), [patches, cutoff, vis])

  // scoring layer: Branch A always, Branch B only if 'scoreB'
  const scored = useMemo(() => ({
    type: 'FeatureCollection',
    features: patches.filter(f => (f.properties.branch === 'A_DW' || vis.scoreB) && vis[tierOf(f.properties.score)]),
  }), [patches, vis])

  const bind = (f, layer, cls) => {
    const c = layer.getBounds?.().getCenter()
    f.properties._ll = c ? `${c.lat.toFixed(5)}, ${c.lng.toFixed(5)}` : ''
    layer.bindPopup(popupHtml(f.properties, cls), { maxWidth: 300 })
  }
  const k = (fc, extra = '') => `${fc.features.length}-${cutoff}-${extra}-${fc.features[0]?.properties?.id || ''}`

  return (
    <div className="map">
      <MapContainer center={[10.4, 76.4]} zoom={8} zoomControl={false} preferCanvas style={{ height: '100%', width: '100%' }}>
        <TileLayer url={BASE[basemap].url} maxZoom={BASE[basemap].max} maxNativeZoom={BASE[basemap].max} />
        <Flyer focus={focus} geoms={geoms} />
        <Wayback wb={wb} setWb={setWb} on={vis.wayback} />
        <PopupHooks wbPoint={wbPoint} />
        <Pane name="sentinel" style={{ zIndex: 270 }}>
          {['s1_2025', 's1_2026', 's2_2025', 's2_2026'].map(k => vis[k] && tiles?.[k] && tiles[k] !== 'loading' &&
            <TileLayer key={k} pane="sentinel" url={tiles[k]} maxZoom={21} maxNativeZoom={17} />)}
        </Pane>

        <Pane name="kgrid" style={{ zIndex: 405 }}>
          {kGrid && kGrid.features.length > 0 && (
            <GeoJSON key={'kg' + kGrid.features.length + String(kvis.gridB) + String(kvis.gridC) + (kPatch?.features.length || 0)} data={kGrid}
              style={f => { const c = f.properties.class === 'CLR' || (f.properties.class === 'BOTH' && !kvis.gridB) ? KCOL.CLR : KCOL.NEW_BUILTUP
                const pOn = kPatch && kPatch.features.length > 0   // patches shown -> grid is outline only, so the 300 m² boxes stay visible
                return { color: c, weight: 1.2, opacity: pOn ? 0.55 : 0.9, fillColor: c, fillOpacity: pOn ? 0 : 0.12, dashArray: pOn ? '5 4' : (f.properties.class === 'BOTH' ? '6 4' : null) } }}
              onEachFeature={(f, l) => { const c = f.geometry.coordinates[0]; const xs = c.map(p => p[0]), ys = c.map(p => p[1]); f.properties.lon = +((Math.min(...xs) + Math.max(...xs)) / 2).toFixed(6); f.properties.lat = +((Math.min(...ys) + Math.max(...ys)) / 2).toFixed(6); l.bindPopup(gPopup(f.properties, kdata?.names), { maxWidth: 300 }) }} />
          )}
        </Pane>
        <Pane name="kpatch" style={{ zIndex: 430 }}>
          {kPatch && kPatch.features.length > 0 && (
            <GeoJSON key={'kp' + kPatch.features.length + String(kvis.patchB) + String(kvis.patchC)} data={kPatch}
              style={f => { const c = f.properties.c === 'C' ? KCOL.CLR : KCOL.NEW_BUILTUP; return { color: c, weight: 0.5, opacity: 0.9, fillColor: c, fillOpacity: 0.7 } }}
              onEachFeature={(f, l) => l.bindPopup(kPopup(f.properties, kdata?.names), { maxWidth: 280 })} />
          )}
        </Pane>
        {/* white boundaries sit above the grid and patch layers so they are always visible */}
        <Pane name="vbound" style={{ zIndex: 445 }}>
          {vis.outline && outline && (
            <GeoJSON key={'ol' + outline.features.length + outline.features[0]?.properties?.code}
              data={outline}
              style={() => ({ color: '#ffffff', weight: 1.4, opacity: 0.95, fill: false })}
              onEachFeature={(f, l) => {
                l.bindTooltip(f.properties.name, { sticky: true, className: 'tt' })
                l.on('click', () => toggleVillage(f.properties.code))
              }} />
          )}
          {vis.boundary && selFeatures.map(f => (
            <GeoJSON key={'b' + f.properties.VILLAGE_CODE} data={f} interactive={false}
              style={{ color: '#ffffff', weight: 2.6, opacity: 1, fill: false }} />
          ))}
        </Pane>
        <Pane name="kfocus" style={{ zIndex: 450 }}>
          {kfocus && <GeoJSON key={'kf' + (kfocus.properties?.VILLAGE_CODE || '')} data={kfocus} interactive={false}
            style={{ color: '#ffffff', weight: 2.6, opacity: 1, fill: false }} />}
        </Pane>
        <Pane name="score" style={{ zIndex: 410 }}>
          {vis.score && (
            <GeoJSON key={'s' + k(scored, Object.values(vis).join(''))} data={scored}
              style={f => { const t = tierOf(f.properties.score); return { color: colorOf[t] || '#fff', weight: 1.2, fillColor: colorOf[t] || '#fff', fillOpacity: 0.55 } }}
              pointToLayer={(f, ll) => L.circleMarker(ll)}
              onEachFeature={(f, l) => bind(f, l, classOf(f.properties, cutoff))} />
          )}
        </Pane>
        <Pane name="pred" style={{ zIndex: 420 }}>
          {vis.pred && (
            <GeoJSON key={'p' + k(pred, Object.values(vis).join(''))} data={pred}
              style={f => { const c = colorOf[classOf(f.properties, cutoff)]; return { color: c, weight: 1.6, fillColor: c, fillOpacity: 0.45 } }}
              onEachFeature={(f, l) => bind(f, l, classOf(f.properties, cutoff))} />
          )}
        </Pane>
      </MapContainer>
    </div>
  )
}
