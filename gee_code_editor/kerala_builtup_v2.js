/**** Kerala built-up change 2025 → 2026 (v2: z-score + votes + objects + tiers)
 * Paste into code.earthengine.google.com and run.
 * STEP 0: Upload gee_code_editor/kerala_villages_upload.csv as a table asset
 *         (Assets → NEW → CSV file; geometry column = WKT, CRS EPSG:4326).
 *         Put the asset path below.
 ****/
var VILLAGES = ee.FeatureCollection('projects/gmp-demo-project-393576348/assets/kerala_villages'); // <-- change
var CODE = 628021;          // village code (628021 Mulavoor, 627966 Mookkannoor, 628527 Maranalloor, 627585 Koppam, 627296 Mananthavady)
var Z = 3;                  // noise test threshold (raise to 3.5 if Tier A precision < 95% in backtest)
var MIN_PX = 4;             // min object size (10 m px) ≈ 400 m²
var MAX_SLOPE = 15;         // degrees; steeper → radar layover, masked
var STATEWIDE = false;      // true = compute for all Kerala and only run the ranking export (no map detail)

// Seasons = dry, clear months Dec(y-1) → Mar(y). Target = 2026 season. Baseline = 2019..2025 seasons.
function season(y) { return [ee.Date.fromYMD(y - 1, 12, 1), ee.Date.fromYMD(y, 4, 1)]; }
var TARGET = 2026, BASE_YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025];
var REC = [ee.Date('2026-07-01'), ee.Date('2026-12-01')];   // recent window (persistence / latest activity)

var village = VILLAGES.filter(ee.Filter.eq('VILLAGE_CODE', CODE));
var geom = STATEWIDE ? VILLAGES.geometry() : village.geometry();
var region = STATEWIDE ? VILLAGES.geometry().bounds() : geom.bounds().buffer(400);
Map.centerObject(village, 14);

/* ---------- sensors ---------- */
var CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED');
function s2(d) {
  var img = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filterDate(d[0], d[1])
    .linkCollection(CSP, ['cs_cdf'])
    .map(function (i) { return i.updateMask(i.select('cs_cdf').gte(0.6)); }).median();
  var ndvi = img.normalizedDifference(['B8', 'B4']).rename('ndvi');
  var ndbi = img.normalizedDifference(['B11', 'B8']).rename('ndbi');
  var bsi = img.expression('((S+R)-(N+B))/((S+R)+(N+B))',
    { S: img.select('B11'), R: img.select('B4'), N: img.select('B8'), B: img.select('B2') }).rename('bsi');
  return ee.Image.cat(ndvi, ndbi, bsi).set('rgb', img.select(['B4', 'B3', 'B2']));
}
function s2rgb(d) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filterDate(d[0], d[1])
    .linkCollection(CSP, ['cs_cdf'])
    .map(function (i) { return i.updateMask(i.select('cs_cdf').gte(0.6)); }).median();
}
function dw(d) {
  return ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(region).filterDate(d[0], d[1])
    .select('built').mean().rename('p');
}
function s1(d) {
  var c = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(region).filterDate(d[0], d[1])
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))      // no ascending over these villages
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'));
  var m = c.select(['VV', 'VH']).median();
  return m.addBands(m.select('VV').subtract(m.select('VH')).rename('ratio'));
}
function stack(d) { return ee.Image.cat(dw(d), s1(d).select(['VV', 'ratio']), s2(d)).float(); }

/* ---------- per-pixel baseline & z-scores ---------- */
var BANDS = ['p', 'VV', 'ratio', 'ndvi', 'ndbi', 'bsi'];
var base = ee.ImageCollection(BASE_YEARS.map(function (y) { return stack(season(y)); }));
var mu = base.mean();
var sd = base.reduce(ee.Reducer.stdDev()).rename(BANDS)
  .max(ee.Image.constant([0.03, 0.5, 0.5, 0.03, 0.02, 0.02]).rename(BANDS));  // floors so calm pixels don't explode
var now = stack(season(TARGET));
var z = now.subtract(mu).divide(sd);

// direction: built-up ⇒ p↑ VV↑ ratio↑ ndvi↓ ndbi↑ bsi↑
var on = ee.Image.cat(
  z.select('p').gt(Z).And(now.select('p').subtract(mu.select('p')).gt(0.10)),
  z.select('VV').gt(Z),
  z.select('ratio').gt(Z),
  z.select('ndvi').lt(-Z),
  z.select('ndbi').gt(Z),
  z.select('bsi').gt(Z)
).rename(['s_p', 's_vv', 's_ratio', 's_ndvi', 's_ndbi', 's_bsi']);
var votes = on.reduce(ee.Reducer.sum()).rename('votes');
var radar = on.select('s_vv').or(on.select('s_ratio'));

/* ---------- persistence: radar still elevated in the recent window ---------- */
var rec = s1(REC);
var persist = rec.select('VV').subtract(mu.select('VV')).divide(sd.select('VV')).gt(2)
  .or(rec.select('ratio').subtract(mu.select('ratio')).divide(sd.select('ratio')).gt(2));

/* ---------- masks ---------- */
var slope = ee.Terrain.slope(ee.ImageCollection('COPERNICUS/DEM/GLO30').filterBounds(region)
  .select('DEM').mosaic().setDefaultProjection('EPSG:4326', null, 30));
var water = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(region)
  .filterDate(season(2025)[0], season(TARGET)[1]).select('water').mean().gt(0.5);
var valid = slope.lt(MAX_SLOPE).and(water.not()).clip(geom);

/* ---------- tiers (pixel) → objects ---------- */
var tierA = radar.and(votes.gte(4)).and(persist);
var tierB = votes.gte(3).and(tierA.not());
var tierC = votes.eq(2);
var tier = ee.Image(0).where(tierC, 1).where(tierB, 2).where(tierA, 3).updateMask(valid).selfMask().rename('tier');
// object = connected cluster (≥ MIN_PX) of same-tier pixels
var anyChange = tier.gt(0);
var big = anyChange.connectedPixelCount(100, true).gte(MIN_PX);
tier = tier.updateMask(big);
var objects = tier.reduceToVectors({
  geometry: geom, scale: 10, geometryType: 'polygon', eightConnected: true,
  labelProperty: 'tier', maxPixels: 1e10, bestEffort: true
}).map(function (f) { return f.set('area_m2', f.geometry().area(1)); });

/* ---------- v1 rule (pilot, for comparison) ---------- */
var d25 = season(2025), d26 = season(TARGET);
var dP = dw(d26).subtract(dw(d25)), dV = s1(d26).select('VV').subtract(s1(d25).select('VV'));
var dN = s2(d26).select('ndvi').subtract(s2(d25).select('ndvi'));
var v1 = dP.gt(0.15).and(dV.gt(2).or(dN.lt(-0.15))).clip(geom).selfMask();

/* ---------- display ---------- */
var vis = { min: 150, max: 2200, gamma: 1.25, bands: ['B4', 'B3', 'B2'] };
Map.addLayer(s2rgb(d25).clip(region), vis, 'S2 2025 dry season', false);
Map.addLayer(s2rgb(d26).clip(region), vis, 'S2 2026 dry season');
Map.addLayer(dw(d25).clip(geom), { min: 0, max: 0.8, palette: ['0b0f14', '8a3b5c', 'f7b23b', 'fff2a8'] }, 'DW built 2025', false);
Map.addLayer(dw(d26).clip(geom), { min: 0, max: 0.8, palette: ['0b0f14', '8a3b5c', 'f7b23b', 'fff2a8'] }, 'DW built 2026', false);
Map.addLayer(z.select('VV').clip(geom), { min: -5, max: 5, palette: ['2166ac', 'f7f7f7', 'b2182b'] }, 'z ΔVV', false);
Map.addLayer(votes.updateMask(votes.gt(0)).clip(geom), { min: 1, max: 6, palette: ['ffffb2', 'fd8d3c', 'bd0026'] }, 'votes (0–6)', false);
Map.addLayer(v1, { palette: ['ff2d55'] }, 'v1 rule (pilot)', false);
Map.addLayer(tier, { min: 1, max: 3, palette: ['74add1', 'fdae61', 'd7191c'] }, 'TIER  C=blue B=orange A=red');
Map.addLayer(ee.Image().byte().paint(village, 1, 2), { palette: ['00e5ff'] }, 'village boundary');

/* ---------- stats ---------- */
var ha = ee.Image.pixelArea().divide(1e4);
print('Village', village.first().get('VILLAGE_NAME'));
print('Tier ha (1=C,2=B,3=A)', ha.addBands(tier).reduceRegion({
  reducer: ee.Reducer.sum().group(1, 'tier'), geometry: geom, scale: 10, maxPixels: 1e10, tileScale: 4 }));
print('Objects', objects.size(), objects.sort('area_m2', false).limit(20));

/* ---------- click → monthly time series (DW built, VV) ---------- */
var months = ee.List.sequence(0, 34).map(function (k) { return ee.Date('2024-01-01').advance(k, 'month'); });
Map.onClick(function (c) {
  var pt = ee.Geometry.Point([c.lon, c.lat]).buffer(25);
  var ts = ee.FeatureCollection(months.map(function (d) {
    d = ee.Date(d); var e = d.advance(1, 'month');
    var p = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(pt).filterDate(d, e).select('built').mean();
    var v = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(pt).filterDate(d, e)
      .filter(ee.Filter.eq('instrumentMode', 'IW')).filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING')).select('VV').mean();
    var r = ee.Image.cat(p.unmask(-1).rename('built'), v.unmask(-99).rename('VV'))
      .reduceRegion(ee.Reducer.mean(), pt, 10);
    return ee.Feature(null, r).set('t', d.millis());
  }));
  print(ui.Chart.feature.byFeature(ts.filter(ee.Filter.gt('built', -1)), 't', ['built']).setOptions({ title: 'DW built prob (monthly)' }));
  print(ui.Chart.feature.byFeature(ts.filter(ee.Filter.gt('VV', -50)), 't', ['VV']).setOptions({ title: 'S1 VV dB (monthly)' }));
});

/* ---------- exports ---------- */
Export.table.toDrive({ collection: objects, description: 'kerala_' + CODE + '_tier_objects', fileFormat: 'GeoJSON' });
Export.table.toDrive({ collection: objects, description: 'kerala_' + CODE + '_tier_objects_kml', fileFormat: 'KML' });

// All-village ranking (Tier A/B ha per village) — run once, takes a while:
var tierAll = tier.unmask(0);   // set STATEWIDE = true for this to cover all villages
var scoreImg = ha.multiply(tierAll.eq(3)).rename('A_ha')
  .addBands(ha.multiply(tierAll.eq(2)).rename('B_ha'))
  .addBands(ha.multiply(tierAll.eq(1)).rename('C_ha'));
if (STATEWIDE) Export.table.toDrive({
  collection: scoreImg.reduceRegions({ collection: VILLAGES, reducer: ee.Reducer.sum(), scale: 20, tileScale: 8 })
    .map(function (f) { return f.setGeometry(null); }),
  description: 'kerala_village_tier_scores', fileFormat: 'CSV'
});
