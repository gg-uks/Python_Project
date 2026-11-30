"""⑧ 재료 네트워크 — 레시피 간 식재료 공유 네트워크 → 연관성이 많은 재료가 레시피 기준 사용량도 많다
담당: 4팀 (⑦⑧) · 이 파일만 고치면 돼요.
  - 2026-11-28 4팀 추가, 2026-11-29 고침: chart7_78()와 data_78 폴더 (a7_network.py, a8_measure.py 옆에 같이 둠).
  - 노트북 notebooks/4팀_⑦⑧.ipynb 에서 고치고 바로 실행해 볼 수 있어요.
  - 서버는 매일 18:30 charts_v4.py 가 이 파일의 chart7()을 불러 그림을 다시 그려요.
  - 관리자 화면 › 데이터 분석 탭의 '차트 그리기' 코드 칸에 이 파일 내용이 그대로 보여요.
"""
from common import *

# [1단계] DB에서 데이터 불러오기 (q = SQL → pandas DataFrame)
# [2단계] pandas 로 가공
# [3단계] matplotlib 으로 그리고 save()로 저장 (PNG + SVG)

def net_data(n_menu=12, n_ing=14, min_share=0.4):
    d = q("""SELECT m.menu_id, m.name AS menu, m.recipe_count AS mc, i.name AS ing, count(DISTINCT r.recipe_id) AS n
             FROM omm_menus m JOIN omm_recipes r USING (menu_id) JOIN omm_recipe_ingredients ri USING (recipe_id)
             JOIN omm_ingredients i ON i.ingredient_id = ri.ingredient_id AND NOT i.is_seasoning
             GROUP BY m.menu_id, m.name, m.recipe_count""".replace('GROUP BY m.menu_id, m.name, m.recipe_count', 'GROUP BY m.menu_id, m.name, m.recipe_count, i.name'))
    if d.empty: return None
    d['share'] = d.n / d.mc
    omm_menus = d.drop_duplicates('menu').nlargest(n_menu, 'mc').menu.tolist()
    e = d[d.menu.isin(omm_menus) & (d.share >= min_share)]
    deg = e.groupby('ing').menu.nunique()
    ings = deg[deg >= 2].sort_values(ascending=False).head(n_ing).index.tolist() or deg.sort_values(ascending=False).head(n_ing).index.tolist()
    e = e[e.ing.isin(ings)]
    omm_menus = [m for m in omm_menus if m in set(e.menu)]
    # 선이 덜 겹치게: 연결된 반대편 순서의 평균으로 여러 번 정렬
    for _ in range(8):
        pos = {m: i for i, m in enumerate(omm_menus)}
        ings.sort(key=lambda x: e[e.ing == x].menu.map(pos).mean())
        pos = {g: i for i, g in enumerate(ings)}
        omm_menus.sort(key=lambda x: e[e.menu == x].ing.map(pos).mean())
    return ings, omm_menus, e

def chart7_team(draw_centrality=False):
    nd = net_data()
    if not nd: return empty('7_네트워크.png', 7, '레시피 간 식재료 공유 네트워크', '메뉴 · 재료 데이터 없음')
    ings, omm_menus, e = nd
    H = max(len(ings), len(omm_menus))
    yi = {g: (i + 0.5) * H / len(ings) for i, g in enumerate(ings)}; ym = {m: (i + 0.5) * H / len(omm_menus) for i, m in enumerate(omm_menus)}
    fig, ax = plt.subplots(figsize=(11, 1.4 + H * 0.95)); ax.axis('off'); ax.grid(False)
    for _, r in e.iterrows():
        ax.plot([0.12, 0.86], [yi[r.ing], ym[r.menu]], color='#9b9a95', lw=0.6 + r.share * 3, alpha=0.35 + r.share * 0.4, solid_capstyle='round', zorder=1)
    for g in ings:
        ax.scatter(0.08, yi[g], s=2200, color='#dbe9fb', edgecolor=S[0], linewidth=2, zorder=3)
        ax.text(0.08, yi[g], g, ha='center', va='center', color='#1d4f9a', weight='bold', fontsize=11, zorder=4)
    for m in omm_menus:
        ax.text(0.92, ym[m], m, ha='center', va='center', color='#0b5d1e', weight='bold', fontsize=12, zorder=4,
                bbox=dict(boxstyle='round,pad=0.6,rounding_size=0.8', fc='#e2f7e6', ec='#1a9a3c', lw=2))
    ax.set_xlim(0, 1); ax.set_ylim(H + 0.5, -0.6)
    ax.text(0.08, -0.45, '식재료', ha='center', color=INK2); ax.text(0.92, -0.45, '메뉴', ha='center', color=INK2)
    ax.set_title('⑦ 레시피 간 식재료 공유 네트워크 — 재료 ↔ 메뉴', loc='left')
    ax.text(0, -0.02, '선 = 그 메뉴 레시피의 40% 이상에 들어가는 재료 · 선이 굵을수록 비율 ↑ · 메뉴 2개 이상에 걸친 재료만 (양념 제외) · 마우스로 보려면 7_네트워크.html',
            transform=ax.transAxes, color=MUTED, fontsize=11)
    save(fig, '7_네트워크.png', 7, '재료 ↔ 메뉴 공유 네트워크', '같은 재료를 쓰는 메뉴끼리 이어짐')
    net_html(ings, omm_menus, e)
    if not draw_centrality: return   # 팀 중심성 차트 (다진마늘, 마늘 나뉨) 대신 4팀 7_중심재료.png (마늘 합침)를 씀
    n = q("""SELECT i.name, n.degree, n.betweenness, n.community_id FROM omm_ingredient_network_nodes n JOIN omm_ingredients i USING (ingredient_id)
             ORDER BY n.degree DESC, n.betweenness DESC LIMIT 15""")
    if not n.empty:
        fig, ax = plt.subplots(figsize=(9, 0.6 + len(n) * 0.42)); n = n[::-1]
        ax.barh(n.name, n.degree, color=S[0], height=0.6)
        for y, (dg, b) in enumerate(zip(n.degree, n.betweenness)): ax.text(dg, y, f'  {dg}개 재료와 연결 · 매개 {b:.2f}', va='center', fontsize=11, color=INK2)
        ax.set_title('만능 재료 — 함께 쓰이는 재료 수 (연결 중심성)'); ax.grid(axis='y', visible=False)
        note(ax, '매개 중심성이 높을수록 서로 다른 요리군을 잇는 "다리" 재료')
        save(fig, '7_중심성.png', 7, '만능 재료 순위', '연결 · 매개 중심성')

def net_html(ings, omm_menus, e):
    W, row = 760, 64; H = max(len(ings), len(omm_menus)) * row + 40
    yi = {g: 30 + (i + 0.5) * (H - 40) / len(ings) for i, g in enumerate(ings)}; ym = {m: 30 + (i + 0.5) * (H - 40) / len(omm_menus) for i, m in enumerate(omm_menus)}
    esc = html.escape
    lines = ''.join(f'<line x1="130" y1="{yi[r.ing]:.0f}" x2="560" y2="{ym[r.menu]:.0f}" data-i="{esc(r.ing)}" data-m="{esc(r.menu)}" '
                    f'stroke-width="{1 + r.share * 4:.1f}"><title>{esc(r.ing)} → {esc(r.menu)}: 레시피의 {r.share * 100:.0f}%</title></line>' for _, r in e.iterrows())
    nodes = ''.join(f'<g class="ing" data-i="{esc(g)}"><circle cx="90" cy="{yi[g]:.0f}" r="28"/><text x="90" y="{yi[g]:.0f}">{esc(g)}</text></g>' for g in ings)
    nodes += ''.join(f'<g class="menu" data-m="{esc(m)}"><rect x="560" y="{ym[m] - 22:.0f}" width="170" height="44" rx="12"/><text x="645" y="{ym[m]:.0f}">{esc(m)}</text></g>' for m in omm_menus)
    rows = ''.join(f'<tr><td>{esc(r.ing)}</td><td>{esc(r.menu)}</td><td>{r.share * 100:.0f}%</td></tr>' for _, r in e.sort_values(['menu', 'share'], ascending=[True, False]).iterrows())
    page = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>⑦ 재료 ↔ 메뉴 공유 네트워크</title><style>
body{{margin:0;padding:24px;background:#fcfcfb;color:#0b0b0b;font-family:"Malgun Gothic","Apple SD Gothic Neo",sans-serif}}
h1{{font-size:20px;margin:0 0 4px}} p{{color:#52514e;margin:0 0 16px;font-size:14px}}
svg line{{stroke:#9b9a95;stroke-opacity:.45;stroke-linecap:round;transition:.15s}}
svg text{{text-anchor:middle;dominant-baseline:central;font-weight:700;font-size:14px;pointer-events:none}}
.ing circle{{fill:#dbe9fb;stroke:#2a78d6;stroke-width:2}} .ing text{{fill:#1d4f9a}}
.menu rect{{fill:#e2f7e6;stroke:#1a9a3c;stroke-width:2}} .menu text{{fill:#0b5d1e}}
.ing,.menu{{cursor:pointer}} .dim{{opacity:.15}} line.on{{stroke:#2a78d6;stroke-opacity:.9}}
details{{margin-top:16px}} table{{border-collapse:collapse;font-size:13px}} td{{padding:3px 10px;border-bottom:1px solid #e6e5e0}}
</style></head><body><h1>⑦ 레시피 간 식재료 공유 네트워크</h1>
<p>왼쪽 재료나 오른쪽 메뉴에 마우스를 올리면 연결된 것만 강조돼요 · 선 굵기 = 그 메뉴 레시피 중 재료가 들어간 비율 · 선 위에 올리면 비율이 보여요</p>
<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}"><text x="90" y="12" style="font-weight:400;fill:#52514e">식재료</text>
<text x="645" y="12" style="font-weight:400;fill:#52514e">메뉴</text>{lines}{nodes}</svg>
<details><summary>표로 보기</summary><table><tr><td><b>재료</b></td><td><b>메뉴</b></td><td><b>비율</b></td></tr>{rows}</table></details>
<script>
const L=[...document.querySelectorAll('line')],G=[...document.querySelectorAll('.ing,.menu')];
function hi(key,val){{const on=new Set();L.forEach(l=>{{const h=l.dataset[key]===val;l.classList.toggle('on',h);l.classList.toggle('dim',!h);if(h){{on.add('i:'+l.dataset.i);on.add('m:'+l.dataset.m)}}}});
G.forEach(g=>g.classList.toggle('dim',!on.has(g.dataset.i!==undefined?'i:'+g.dataset.i:'m:'+g.dataset.m)))}}
function off(){{L.forEach(l=>l.classList.remove('on','dim'));G.forEach(g=>g.classList.remove('dim'))}}
G.forEach(g=>{{g.addEventListener('mouseenter',()=>g.dataset.i!==undefined?hi('i',g.dataset.i):hi('m',g.dataset.m));g.addEventListener('mouseleave',off)}});
</script></body></html>'''
    open(os.path.join(OUT, '7_네트워크.html'), 'w', encoding='utf-8').write(page); print('  ✔ 7_네트워크.html')

# ───────── 4팀 추가 (2026-11-29 판): 중심 재료 → 어디에 쓰이나 → 레시피 기준 사용량 ─────────
# 팀 DB 에 없는 값 (마늘 합친 연결 수, 1인분 그램, 메뉴별 비율)은 data_78 폴더의 작은 표에서 읽는다.
# 2026-11-30 형진: 홈페이지도 발표와 같은 순서 (⑦ 계량 신뢰도, ⑧ 재료 네트워크). 파일 이름 a7_network.py 와 chart7()은 서버 약속이라 그대로 두고, 그림 번호만 8 로 씀.
import os
import pandas as pd
try:
    DATA78 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data_78')
except NameError:                       # 노트북에서 이 내용을 그대로 실행할 때는 __file__ 이 없음
    DATA78 = os.path.join(os.getcwd(), 'data_78')

# ── 4팀 11-29: 발표 (캔바)와 같은 큰 글씨 가로판 차트 ──
def wide_central(top):
    fig, ax = plt.subplots(figsize=(12, 7.6))
    ax.barh(top.name, top.degree, color=S[0], height=0.62)
    for y, v in enumerate(top.degree): ax.text(v + 15, y, f'{v:,}', va='center', fontsize=15, color=INK, fontweight='bold')
    ax.tick_params(axis='y', labelsize=16); ax.tick_params(axis='x', labelsize=13)
    ax.set_xlabel('연결 수 (한 레시피에 같이 나온 다른 재료 수)', fontsize=14); ax.set_xlim(0, top.degree.max() * 1.12)
    for s in ['right', 'top']: ax.spines[s].set_visible(False)
    ax.grid(axis='x', color='#eee'); ax.grid(axis='y', visible=False); ax.set_axisbelow(True)
    fig.text(0.5, 0.975, '연결 중심성 상위 10 (다진마늘과 마늘을 합쳐 다시 집계)', ha='center', va='top', fontsize=17)
    fig.subplots_adjust(left=0.13, right=0.97, top=0.90, bottom=0.11)
    return fig

def wide_menu(mn):
    names = list(dict.fromkeys(mn['재료']))
    fig, axs = plt.subplots(1, len(names), figsize=(12, 7.6), sharex=True)
    for ax, name in zip(axs, names):
        d = mn[mn['재료'] == name][::-1]
        ax.barh(d['메뉴'], d['비율_pct'], color=S[0], height=0.6)
        for y, v in enumerate(d['비율_pct']): ax.text(v + 0.1, y, f'{v:.1f}%', va='center', fontsize=13, color=INK, fontweight='bold')
        ax.set_title(f"{name}\n메뉴 {int(d['메뉴수'].iat[0]):,}가지", fontsize=15)
        ax.tick_params(axis='y', labelsize=14); ax.tick_params(axis='x', labelsize=11); ax.grid(axis='y', visible=False)
        for s in ['right', 'top']: ax.spines[s].set_visible(False)
        ax.set_xlim(0, mn['비율_pct'].max() * 1.45)
    f0 = mn[mn['재료'] == names[0]].sort_values('비율_pct', ascending=False).iloc[0]
    fig.text(0.5, 0.975, '중심 재료가 많이 들어간 메뉴 상위 5', ha='center', va='top', fontsize=17)
    fig.text(0.5, 0.025, f"비율 = 그 재료가 들어간 레시피 가운데 그 메뉴의 비율. {names[0]}은 가장 많은 {f0['메뉴']}도 {f0['비율_pct']:.1f}%뿐. 수백 가지 메뉴에 폭넓게 쓰여 한 요리에 집중되지 않음", ha='center', fontsize=12.5, color='#555')
    fig.subplots_adjust(left=0.08, right=0.98, top=0.82, bottom=0.10, wspace=0.75)
    return fig

def wide_scatter(m1, r_use):
    fig, ax = plt.subplots(figsize=(12, 7.6))
    ax.scatter(m1.degree, m1['총사용량_g'], s=55, color=S[0], alpha=0.55)
    ax.set_yscale('log')
    pos = {'다진마늘': (-10, 12, 'right'), '양파': (8, 8, 'left'), '대파': (8, -16, 'left'), '계란': (-10, 10, 'right'), '밥': (8, 6, 'left')}
    for name, (dx, dy, ha) in pos.items():
        row = m1[m1.name == name]
        if row.empty: continue
        x, yv = row.degree.iat[0], row['총사용량_g'].iat[0]
        ax.scatter([x], [yv], s=120, color=S[1], zorder=3)
        ax.annotate(name, (x, yv), xytext=(dx, dy), textcoords='offset points', ha=ha, fontsize=16, color=S[1], fontweight='bold')
    ax.set_xlabel('연결 수 (한 레시피에 같이 나온 다른 재료 수)', fontsize=14); ax.set_ylabel('레시피 기준 사용량 (1인분 g 합, 로그 눈금)', fontsize=14)
    ax.tick_params(labelsize=13)
    for s in ['right', 'top']: ax.spines[s].set_visible(False)
    ax.grid(color='#eee')
    fig.text(0.5, 0.975, f'연결 수 vs 레시피 기준 사용량 (순위 상관 {r_use:.2f})', ha='center', va='top', fontsize=17)
    fig.text(0.5, 0.02, '사용량 = 레시피에 숫자로 적힌 1인분 g을 더한 값 (판매량 아님)', ha='center', fontsize=12.5, color='#555')
    fig.subplots_adjust(left=0.10, right=0.97, top=0.91, bottom=0.13)
    return fig

def chart7_78():
    # [1단계] data_78의 표 읽기
    #   팀 DB 네트워크는 「다진마늘」과 「마늘」이 나뉘어 있어서, 마늘을 합쳐 다시 집계한 연결 수 (7_연결수.csv)를 씀
    n = pd.read_csv(os.path.join(DATA78, '7_연결수.csv')).rename(columns={'label': 'name'})
    if n.empty: return empty('8_중심재료.png', 8, '중심 재료', '네트워크 데이터 없음')
    use = pd.read_csv(os.path.join(DATA78, '7_재료사용량.csv'))
    mn = pd.read_csv(os.path.join(DATA78, '7_메뉴상위5.csv'))
    # [3단계-1] 중심 재료 순위 (팀 중심성 차트 대신)
    top = n.sort_values('degree', ascending=False).head(10)[::-1]
    fig0 = wide_central(top)
    save(fig0, '8_중심재료.png', 8, '중심 재료 순위', '다진마늘과 마늘을 합쳐 연결 수를 다시 셈')
    # [3단계-2] 중심 재료는 어디에 쓰이나: 많이 들어간 메뉴 상위 5
    names = list(dict.fromkeys(mn['재료']))
    fig1 = wide_menu(mn)
    save(fig1, '8_어디에쓰이나.png', 8, '중심 재료는 어디에 쓰이나', '한 요리에 집중되지 않고 수백 가지 메뉴에 폭넓게 쓰임')
    # [3단계-3] 연결 수 vs 레시피 기준 사용량 (순위 상관)
    m1 = n.merge(use, left_on='name', right_on='std_name')
    r_use = round(m1.degree.rank().corr(m1['총사용량_g'].rank()), 2)   # 순위 상관 (Spearman). 팀 서버에 scipy 가 없어 순위로 바꿔 상관을 셈 (같은 값)
    fig = wide_scatter(m1, r_use)
    save(fig, '8_사용량.png', 8, '중심 재료와 레시피 기준 사용량', '연관성이 많은 재료가 레시피 기준 사용량도 많음')

def chart7():
    # chart7_team()    # 팀 원래 네트워크 차트. 2026-11-30 형진: 우리 그림만 남기려고 그리지 않음
    chart7_78()        # 4팀 추가 차트

if __name__ == '__main__':
    chart7()