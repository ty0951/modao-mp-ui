# analyze6.py —— 用 blocks 原始几何离线判定组件尺寸与布局常量
import json, re, sys, statistics
from collections import Counter, defaultdict
import colorsys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'full10.json'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'analysis10.json'

data = [t for t in json.load(open(SRC, encoding='utf8')) if t.get('pages')]
N = len(data)
PG = sum(len(t['pages']) for t in data)
print(f'模板 {N} 个 / 页 {PG} 页\n')

def hexof(c):
    m = re.match(r'rgba?\((\d+),\s*(\d+),\s*(\d+)', c.strip())
    if m: return '#%02X%02X%02X' % tuple(int(x) for x in m.groups())
    m = re.match(r'#([0-9a-fA-F]{6})', c)
    if m: return '#' + m.group(1).upper()
    m = re.match(r'#([0-9a-fA-F]{3})$', c)
    if m:
        h = m.group(1); return '#' + ''.join(x*2 for x in h).upper()
    return c

def pxof(v):
    m = re.match(r'(-?[\d.]+)px', str(v))
    return float(m.group(1)) if m else None

def cross(keyfn, pages_iter, tp_iter):
    """统计某取值的 模板覆盖数 / 页数 / 次数"""
    tpl = defaultdict(set); pages = defaultdict(int); cnt = Counter()
    for ti, pi, item in pages_iter:
        k = keyfn(item)
        if k is None: continue
        cnt[k] += item.get('count', 1); tpl[k].add(ti); pages[k] += 1
    return cnt, tpl, pages

# ---------- 通用 token（字号/色/圆角/描边/阴影/行高/字重）----------
def collect(field):
    it = []
    for ti, t in enumerate(data):
        for pi, p in enumerate(t['pages']):
            for e in p.get(field, []):
                it.append((ti, pi, e))
    return it

def show(field, label, keyfn, min_tpl=None, topn=12):
    cnt, tpl, pages = cross(keyfn, collect(field), None)
    print(f'=== {label} ===')
    rows = sorted(cnt.items(), key=lambda x: (-len(tpl[x[0]]), -x[1]))
    for k, c in rows[:topn]:
        n = len(tpl[k])
        if min_tpl and n < min_tpl: continue
        print(f'  {str(k):>10}  模板{n:2}/{N}  页{pages[k]:3}  次{c:4}')
    print()
    return {str(k): {'templates': len(v), 'pages': pages[k], 'count': cnt[k]} for k, v in tpl.items()}

res = {}
res['font'] = show('fonts', '字号（按模板覆盖排序）', lambda e: pxof(e['value']), topn=12)
res['text_color'] = show('colors', '文字色', lambda e: hexof(e['value']), topn=10)
res['bg'] = show('bgColors', '背景色', lambda e: hexof(e['value']), topn=10)
res['border_color'] = show('borderColors', '描边色', lambda e: hexof(e['value']), topn=8)
res['weight'] = show('weights', '字重', lambda e: e['value'], topn=5)
res['line_height'] = show('lineHeights', '行高', lambda e: pxof(e['value']), topn=8)

# 圆角：按值
rad_cnt = Counter(); rad_tpl = defaultdict(set)
for ti, t in enumerate(data):
    for p in t['pages']:
        for e in p.get('radius', []):
            v = e['value']
            m = re.match(r'([\d.]+)px', str(v))
            if not m: continue
            f = float(m.group(1))
            key = int(f) if f < 100 else 999
            rad_cnt[key] += e['count']; rad_tpl[key].add(ti)
print('=== 圆角（具体值，999=胶囊）===')
for k, c in rad_cnt.most_common(12):
    tag = 'pill' if k == 999 else f'{k}px'
    print(f'  {tag:>8}  模板{len(rad_tpl[k]):2}/{N}  次{c:4}')
print()

# 阴影
sh_tpl = defaultdict(set); sh_cnt = Counter(); none_pg = 0
for ti, t in enumerate(data):
    for p in t['pages']:
        if not p.get('shadow'): none_pg += 1
        for e in p.get('shadow', []):
            k = re.sub(r'\s+', ' ', e['value'])[:42]
            sh_cnt[k] += e['count']; sh_tpl[k].add(ti)
print(f'=== 阴影 ===\n  完全无阴影页 {none_pg}/{PG} ({none_pg*100//max(1,PG)}%)')
for k, c in sh_cnt.most_common(5):
    print(f'  {k}  模板{len(sh_tpl[k])}/{N} 次{c}')
print()

# ---------- blocks 离线判定 ----------
def blocks_of(p): return p.get('blocks', [])

def dist(sel, label, key='h', topn=10):
    cnt = Counter(); tpl = defaultdict(set); pages = defaultdict(int)
    for ti, t in enumerate(data):
        for p in t['pages']:
            for b in blocks_of(p):
                if not sel(b): continue
                v = b[key]
                cnt[v] += 1; tpl[v].add(ti); pages[v] += 1
    print(f'=== {label}（{key}）===')
    for v, c in cnt.most_common(topn):
        print(f'  {v:>5}px ({v*2:.0f}rpx)  模板{len(tpl[v]):2}/{N}  页{pages[v]:3}  次{c:4}')
    print()
    return {str(k): {'templates': len(v2), 'pages': pages[k], 'count': cnt[k]} for k, v2 in tpl.items()}

# 按钮：宽 60~340、高 28~60、有圆角或底或边、文字 1~12
res['button_h'] = dist(lambda b: 28 <= b['h'] <= 60 and 60 <= b['w'] <= 340 and (b['rad'] > 0 or b['bg'] or b['bd']) and 1 <= b['n'] <= 12, '按钮高度')
# 列表行：宽 >= 300、高 36~96
res['row_h'] = dist(lambda b: b['w'] >= 300 and 36 <= b['h'] <= 96, '列表行高')
# 输入框：有描边、高 30~56
res['input_h'] = dist(lambda b: b['bd'] and 30 <= b['h'] <= 56 and b['w'] >= 120, '输入框高度')
# 卡片：宽 >= 300、高 90~400
res['card_h'] = dist(lambda b: b['w'] >= 300 and 90 <= b['h'] <= 400, '卡片高度')
# 底部条
res['bar_h'] = dist(lambda b: b['w'] >= 330 and 40 <= b['h'] <= 110 and b['t'] > 600, '底部条高度')

# ---------- 左边距 ----------
print('=== 内容块左边距 ===')
lcnt = Counter(); ltpl = defaultdict(set)
for ti, t in enumerate(data):
    for p in t['pages']:
        for b in blocks_of(p):
            if b['w'] >= 300 and b['l'] >= 0 and b['l'] <= 60:
                lcnt[b['l']] += 1; ltpl[b['l']].add(ti)
for v, c in lcnt.most_common(10):
    print(f'  {v:>3}px ({v*2:3.0f}rpx)  模板{len(ltpl[v]):2}/{N}  次{c:4}')
print()

# ---------- 模块间距（块级：宽>=300 高 40~400，按 t 排序合并后求间隙）----------
print('=== 模块间距 ===')
gcnt = Counter(); gtpl = defaultdict(set)
for ti, t in enumerate(data):
    for p in t['pages']:
        bs = sorted([b for b in blocks_of(p) if b['w'] >= 300 and 40 <= b['h'] <= 400 and b['t'] >= 0],
                    key=lambda x: x['t'])
        merged = []
        for b in bs:
            if merged and b['t'] <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], b['t'] + b['h'])
            else:
                merged.append([b['t'], b['t'] + b['h']])
        for i in range(1, len(merged)):
            g = merged[i][0] - merged[i-1][1]
            if 0 < g <= 64:
                gcnt[g] += 1; gtpl[g].add(ti)
for v, c in gcnt.most_common(12):
    print(f'  {v:>3}px ({v*2:3.0f}rpx)  模板{len(gtpl[v]):2}/{N}  次{c:4}')
print()

# ---------- 各模板主色 ----------
print('=== 各模板主色（高饱和、出现最多）===')
tpl_color = {}
for t in data:
    cand = Counter()
    for p in t['pages']:
        for e in p.get('bgColors', []) + p.get('colors', []) + p.get('borderColors', []):
            h = hexof(e['value'])
            if not re.match(r'#[0-9A-F]{6}$', h): continue
            r, g, b = int(h[1:3],16)/255, int(h[3:5],16)/255, int(h[5:7],16)/255
            hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
            if ss > 0.5 and 0.25 < ll < 0.7:
                cand[h] += e['count']
    top = cand.most_common(3)
    tpl_color[t['title'][:22]] = [k for k, _ in top]
    print(f'  [{t["industry"]:5}] {t["title"][:24]:26} ' + ', '.join(f'{k}×{v}' for k, v in top))

# ---------- 安全区 ----------
print('\n=== 安全区 ===')
ft = [p['safe']['firstTop'] for t in data for p in t['pages'] if p['safe'].get('firstTop') is not None]
bh = [p['safe']['barH'] for t in data for p in t['pages'] if p['safe'].get('barH')]
print('  firstTop 众数', Counter(ft).most_common(5))
print('  底部条高 众数', Counter(bh).most_common(5))

json.dump({'templates': N, 'pages': PG, 'tokens': res, 'tpl_color': tpl_color}, open(OUT,'w',encoding='utf8'), ensure_ascii=False, indent=1)
print(f'\n→ {OUT}')
