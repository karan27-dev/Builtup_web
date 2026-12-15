"""Resume hung jobs from the step they stopped at (p3a/p3b/p4/p5), on the same GEE project, then mark done + update index."""
import json, os, subprocess, sys, time, csv
from concurrent.futures import ThreadPoolExecutor
K = '/Users/karan/Desktop/Kerala'; RUNS = f'{K}/dashboard/backend/runs'; PIPE = f'{K}/combined_pipeline/pipeline'
PY = '/opt/homebrew/opt/python@3.14/bin/python3.14'
STEPS = [('p3a', ['p3_features.py', 'dw'], 'dw_patches.geojson'), ('p3b', ['p3_features.py', 'infill'], 'infill_patches.geojson'),
         ('p4', ['p4_openbuildings.py'], 'infill_patches.geojson'), ('p5', ['p5_score_combine.py'], None)]


def has(out, n):
    try:
        return len(json.load(open(os.path.join(out, n)))['features']) > 0
    except Exception:
        return False


def env_for(j, out):
    e = dict(os.environ, VILLAGES=','.join(map(str, j['codes'])), OUT_DIR=out, CUTOFF='0.48', P3_THREADS='3', PYTHONUNBUFFERED='1', GEE_AUTH='key')
    k = j.get('gee_key')
    if k and k.startswith('project:'):
        e['GEE_AUTH'] = ''; e['GEE_PROJECT'] = k.split(':', 1)[1]
    elif k:
        e['GEE_KEY'] = k
    return e


def resume(j):
    out = f"{RUNS}/{j['id']}"; jf = f'{out}/job.json'; job = json.load(open(jf))
    log = open(f'{out}/log.txt', 'a'); env = env_for(j, out)
    job['status'] = 'running'; job['error'] = None; json.dump(job, open(jf, 'w'))
    for key, args, need in STEPS:
        if job['steps'].get(key) in ('done', 'skipped'):
            continue
        if need and not has(out, need):
            if key == 'p4':
                with open(f'{out}/infill_openbuildings.csv', 'w') as fh:
                    csv.writer(fh).writerow(['id', 'ob_any', 't_presence', 'existing'])
            job['steps'][key] = 'skipped'; json.dump(job, open(jf, 'w')); continue
        job['step'] = key; job['steps'][key] = 'running'; json.dump(job, open(jf, 'w'))
        log.write(f'\n===== resume {key} =====\n'); log.flush()
        for attempt in range(3):
            rc = subprocess.run([PY] + args, cwd=PIPE, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
            if rc == 0:
                break
        if rc != 0 and not (key == 'p5' and not has(out, 'dw_patches.geojson') and not has(out, 'infill_patches.geojson')):
            job['steps'][key] = 'failed'; job['status'] = 'failed'; job['error'] = f'resume {key} exited {rc}'; json.dump(job, open(jf, 'w'))
            return j['id'], 'failed ' + key
        job['steps'][key] = 'done'; json.dump(job, open(jf, 'w'))
    job['status'] = 'done'; job['step'] = None; job['ended'] = time.time(); json.dump(job, open(jf, 'w'))
    return j['id'], 'done'


if __name__ == '__main__':
    J = json.load(open(sys.argv[1]))
    with ThreadPoolExecutor(len(J)) as ex:
        for jid, st in ex.map(resume, J):
            print(time.strftime('%H:%M'), jid, st, flush=True)
            if st == 'done':
                ix = json.load(open(f'{RUNS}/index.json'))
                for c in next(x for x in J if x['id'] == jid)['codes']:
                    ix[str(c)] = jid
                json.dump(ix, open(f'{RUNS}/index.json', 'w'))
    open(f'{K}/dashboard/backend/kerala_plain/drive.log', 'a').write('ALL DONE; resumed jobs finished\n')
    print('ALL RESUMED', flush=True)
