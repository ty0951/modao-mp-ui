# analyze7.py —— 从 blocks 挖结构常量：导航栏 / tabBar / 胶囊 / 卡片
import json, re, sys
from collections import Counter, defaultdict

data = [t for t in json.load(open(sys.argv[1] if len(sys.argv)>1 else 'full10.json', encoding='utf8')) if t.get('pages')]
N = len(data); PG = sum(len(t['pages']) for t in data)
print(f'模板 {N} / 页 {PG}\n')

def dist(sel, label, key='h', topn=8, unit=True):
    cnt = Counter(); tpl = defaultdict(set); pages = defaultdict(int)
    for ti, t in enumerate(data):
        for p in t['pages']:
            for b in p.get('blocks', []):
                if not sel(b): continue
                v = b[key]
                cnt[v] += 1; tpl[v].add(ti); pages[v] += 1
    print(f'=== {label} ===')
    for v, c in cnt.most_common(topn):
        r = f' ({v*2:.0f}rpx)' if unit else ''
        print(f'  {v:>4}px{r:<11} 模板{len(tpl[v]):2}/{N}  页{pages[v]:3}  次{c:4}')
    print()
    return cnt, tpl

# 1) 导航栏：满宽、高 40~64、贴近顶部
dist(lambda b: b['w'] >= 340 and 40 <= b['h'] <= 64 and 0 <= b['t'] <= 90, '导航栏高度（满宽 + 顶部）')
# 2) 状态栏区域：画布最顶部的小块
dist(lambda b: b['t'] <= 24 and b['h'] <= 30 and b['w'] < 200, '状态栏文字位置(t)', key='t')
# 3) tabBar：满宽、高 40~100、靠底
dist(lambda b: b['w'] >= 340 and 40 <= b['h'] <= 100 and b['t'] >= 700, '底部条高度')
# 4) 全宽容器的高（卡片/区块）
dist(lambda b: 330 <= b['w'] <= 375 and 60 <= b['h'] <= 300, '全宽容器高度')
# 5) 按钮宽度
dist(lambda b: 28 <= b['h'] <= 60 and 60 <= b['w'] <= 340 and (b['rad'] > 0 or b['bg']) and 1 <= b['n'] <= 12, '按钮宽度', key='w')
# 6) 胶囊比例：圆角 >= 半高
cnt = 0; tot = 0; tpl = defaultdict(set)
for ti, t in enumerate(data):
    for p in t['pages']:
        for b in p.get('blocks', []):
            if b['rad'] > 0 and b['h'] > 0:
                tot += 1
                if b['rad'] >= b['h'] / 2 - 0.5:
                    cnt += 1; tpl['pill'].add(ti)
print(f'=== 胶囊（圆角 >= 半高）===\n  {cnt}/{tot} 块 ({cnt*100//max(1,tot)}%) 模板 {len(tpl["pill"])}/{N}\n')

# 7) 文字左边距：文本块（w<220）的左边界
print('=== 文本块左边距 ===')
lcnt = Counter(); ltpl = defaultdict(set)
for ti, t in enumerate(data):
    for p in t['pages']:
        for b in p.get('blocks', []):
            if b['n'] > 0 and b['w'] < 220 and 0 <= b['l'] <= 60:
                lcnt[b['l']] += 1; ltpl[b['l']].add(ti)
for v, c in lcnt.most_common(10):
    print(f'  {v:>3}px ({v*2:3.0f}rpx)  模板{len(ltpl[v]):2}/{N}  次{c:4}')
print()

# 8) 每个模板的页数与元素规模
print('=== 各模板规模 ===')
for t in data:
    el = sum(p['counted'] for p in t['pages'])
    bl = sum(len(p.get('blocks', [])) for p in t['pages'])
    print(f'  [{t["industry"]:5}] {t["title"][:26]:28} {len(t["pages"]):2}页 / 共{t["totalScreens"]:3}页  元素{el:6} 块{bl:5}')

# 9) 每模板字号前 3（看是否一致）
print('\n=== 各模板字号 Top3 ===')
for t in data:
    c = Counter()
    for p in t['pages']:
        for f in p.get('fonts', []):
            m = re.match(r'([\d.]+)px', f['value'])
            if m: c[int(float(m.group(1)))] += f['count']
    print(f'  [{t["industry"]:5}] ' + ', '.join(f'{k}px×{v}' for k, v in c.most_common(3)))

# 10) 每模板圆角 Top3
print('\n=== 各模板圆角 Top3 ===')
for t in data:
    c = Counter()
    for p in t['pages']:
        for r in p.get('radius', []):
            m = re.match(r'([\d.]+)px', str(r['value']))
            if m: c[int(float(m.group(1)))] += r['count']
    print(f'  [{t["industry"]:5}] ' + ', '.join(f'{k}px×{v}' for k, v in c.most_common(3)))
