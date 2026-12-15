"""Run the 67 leftover rolling units (A+B+C pipeline) via the dashboard API across 4 GEE projects."""
import csv, json, time, urllib.request
API = 'http://localhost:8800/api'
L = list(csv.DictReader(open('/Users/karan/Downloads/Kerala_leftover_villages.csv')))
rf = [int(r['Village code']) for r in L if float(r['Median slope (°)']) >= 7.5]
lr = [int(r['Village code']) for r in L if float(r['Median slope (°)']) < 7.5]
batches = [lr[i:i + 4] for i in range(0, len(lr), 4)] + [rf[:3], rf[3:]]
PAR = {'my-first-project': 5, 'syltihe': 4, 'chm-chhelu': 3, 'kerala-buildup': 3}
json.dump({'lr': lr, 'rf': rf}, open('out/leftover_groups.json', 'w'))
def call(p, b=None):
    rq = urllib.request.Request(API + p, data=json.dumps(b).encode() if b else None, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(rq, timeout=60))
queue = [(b, 0) for b in batches]; running = {}; done = []; failed = []
print(f'{len(lr)} LR + {len(rf)} RF units in {len(batches)} jobs', flush=True)
while queue or running:
    for k, cap in PAR.items():
        while queue and sum(1 for v in running.values() if v[2] == k) < cap:
            b, t = queue.pop(0); j = call('/run', {'codes': b, 'cutoff': 0.48, 'gee_key': k}); running[j['job']] = (b, t, k)
    time.sleep(30)
    for jid in list(running):
        try: st = call(f'/jobs/{jid}')['status']
        except Exception: continue
        if st in ('done', 'error', 'failed'):
            b, t, k = running.pop(jid)
            if st == 'done': done.append(jid)
            elif t < 2: queue.append((b, t + 1))
            else: failed.append((jid, b))
            print(time.strftime('%H:%M'), jid, k, st, f'| done {len(done)}/{len(batches)} running {len(running)} queued {len(queue)}', flush=True)
json.dump(done, open('out/leftover_jobs.json', 'w'))
print('ALL DONE; failed:', failed, flush=True)
