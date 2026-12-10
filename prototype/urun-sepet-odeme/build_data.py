# PROTOTYPE: fixture + R2'den indirilen (img/, rclone) görsellerle 4 örnek ürünün verisini data.js'e döker.
import json, collections
PKS = [119, 40, 21, 47, 167, 14]
f = json.load(open('catalog/fixtures/catalog_demo.json', encoding='utf-8'))
L = {str(p['id']): p for p in json.load(open('abruzzo_products.json', encoding='utf-8'))['products']}
by = collections.defaultdict(list)
for o in f: by[o['model']].append(o)
P = {o['pk']: o['fields'] for o in by['catalog.product']}
S = {o['pk']: o['fields'] for o in by['catalog.size']}
C = {o['pk']: o['fields']['name'] for o in by['catalog.category']}
out = []
for pk in PKS:
    p = P[pk]; l = L[p['trendyol_id']]
    var = [(S[v['fields']['size']]['order'], S[v['fields']['size']]['name'], v['fields']['stock'])
           for v in by['catalog.productvariant'] if v['fields']['product'] == pk and v['fields']['size']]
    attrs = sorted([(a['fields']['order'], a['fields']['name'], a['fields']['value'])
            for a in by['catalog.productattribute'] if a['fields']['product'] == pk])
    imgs = ['img/' + i['fields']['image'].split('/')[-1] for i in sorted(by['catalog.productimage'], key=lambda i: i['fields']['order']) if i['fields']['product'] == pk]
    out.append(dict(id=pk, t=p['title'], cat=C[p['category']], p=float(p['base_price']),
                    op=l.get('originalPrice'), desc=p['description'], mat=p['material'],
                    sizes=[dict(n=n, s=s) for _, n, s in sorted(set(var))],
                    attrs=[[n, v] for _, n, v in attrs], imgs=imgs))
    print(pk, len(imgs), 'img', len(var), 'beden', p['title'][:50])
open('prototype/urun-sepet-odeme/data.js', 'w', encoding='utf-8').write(
    '// PROTOTYPE: build_data.py ile üretildi\nwindow.PRODUCTS=' + json.dumps(out, ensure_ascii=False, indent=0) + ';\n')
