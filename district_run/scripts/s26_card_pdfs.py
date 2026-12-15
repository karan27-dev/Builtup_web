"""Bundle the site cards into PDFs: one per category and recency group, 3 cards per A4 page, plus a cover page each."""
import os, glob, io, csv, collections, img2pdf
from PIL import Image, ImageDraw, ImageFont
ROOT = '/Users/karan/Desktop/Kerala/district_run/ernakulam'; CD = f'{ROOT}/targets/site_cards'; PD = f'{ROOT}/PDF_Reports/5_Site_Cards'
os.makedirs(PD, exist_ok=True)
HN = '/System/Library/Fonts/HelveticaNeue.ttc'
FT = ImageFont.truetype(HN, 54, index=1); FS = ImageFont.truetype(HN, 30); FF = ImageFont.truetype(HN, 22)
NAME = {'NEW_BUILDING': 'New building', 'POSSIBLE_ROOF': 'Possible new roof', 'SITE_PREP': 'Site preparation'}
T = {t['target_id']: t for t in csv.DictReader(open(f'{ROOT}/targets_all.csv'))}
W, H = 1500, 2122
def page_bytes(img):
    b = io.BytesIO(); img.save(b, 'JPEG', quality=82); return b.getvalue()
made = []
for cat in ('NEW_BUILDING', 'POSSIBLE_ROOF', 'SITE_PREP'):
    for gdir in sorted(glob.glob(f'{CD}/{cat}/*')):
        files = sorted(glob.glob(f'{gdir}/*.jpg'))
        if not files: continue
        grp = os.path.basename(gdir).replace('_', ' ')
        pages = []
        cov = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(cov)
        d.text((90, 160), f'Ernakulam · {NAME[cat]}', font=FT, fill=(13, 54, 107))
        d.text((90, 250), f'Change detected: {grp[2:]}', font=FS, fill=(82, 81, 78))
        d.text((90, 300), f'{len(files)} sites · Nov 2025 -> Nov 2026 · one card per site', font=FS, fill=(82, 81, 78))
        mc = collections.Counter(T[os.path.basename(f)[:-4]]['change_month_label'] for f in files)
        y = 420; d.text((90, y), 'Sites by change month', font=FS, fill=(11, 11, 11)); y += 50
        for m, n in sorted(mc.items(), key=lambda x: (x[0][-4:], ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'].index(x[0][:3]) if x[0] else 0)):
            d.text((110, y), f'{m or "undated":<10}', font=FF, fill=(11, 11, 11)); d.rectangle((330, y + 4, 330 + n * 900 // max(mc.values()), y + 24), fill=(37, 106, 191)); d.text((340 + n * 900 // max(mc.values()), y), str(n), font=FF, fill=(11, 11, 11)); y += 34
        y += 30
        for line in ['How to read a card:', '· top left / middle: Esri Wayback high-res before and latest, with capture dates',
                     '· right: why the site is in this category, the change values and the exact Sentinel-2 scene date and time',
                     '· bottom: one Sentinel-2 image per month, Nov 2025 to Nov 2026; red frame = month the change began',
                     '· if the latest Wayback capture is older than the change month, rely on the monthly strip',
                     '· coordinates are printed as LONGITUDE, LATITUDE - paste them as-is into the Esri Wayback search box',
                     '  (or use the N/E form shown next to them); the CSV also has a direct Wayback link per site']:
            d.text((90, y), line, font=FF, fill=(60, 60, 60)); y += 34
        pages.append(page_bytes(cov))
        for i in range(0, len(files), 3):
            pg = Image.new('RGB', (W, H), 'white'); dd = ImageDraw.Draw(pg)
            for k, f in enumerate(files[i:i + 3]):
                c = Image.open(f); pg.paste(c, (30, 40 + k * 690))
            dd.text((30, H - 50), f'Ernakulam · {NAME[cat]} · {grp[2:]} · page {i // 3 + 2}', font=FF, fill=(138, 137, 132))
            pages.append(page_bytes(pg))
        out = f"{PD}/{cat}_{os.path.basename(gdir)}.pdf"
        open(out, 'wb').write(img2pdf.convert(pages, layout_fun=img2pdf.get_layout_fun((img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297)))))
        made.append((out, len(files))); print(out, len(files), flush=True)
print('pdfs', len(made))
