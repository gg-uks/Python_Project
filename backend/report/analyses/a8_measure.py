"""⑦ 계량 신뢰도 — 레시피로 재료 사용량을 추정할 때의 문제점은 모호한 양 표기다 → 모호한 표기는 장식용, 마무리, 취향, 저렴한 재료에 집중되고 주재료는 정확히 적힌다.
결론 (민감도 분석, 식품수급표 비교) 그림도 이 파일의 chart8()이 그린다
담당: 4팀 (⑦⑧) · 이 파일만 고치면 돼요.
  - 2026-11-28 4팀 추가, 2026-11-29 고침: chart8_78()와 data_78 폴더 (a7_network.py, a8_measure.py 옆에 같이 둠).
  - 노트북 notebooks/4팀_⑦⑧.ipynb 에서 고치고 바로 실행해 볼 수 있어요.
  - 서버는 매일 18:30 charts_v4.py 가 이 파일의 chart8()을 불러 그림을 다시 그려요.
  - 관리자 화면 › 데이터 분석 탭의 '차트 그리기' 코드 칸에 이 파일 내용이 그대로 보여요.
"""
from common import *

# [1단계] DB에서 데이터 불러오기 (q = SQL → pandas DataFrame)
# [2단계] pandas 로 가공
# [3단계] matplotlib 으로 그리고 save()로 저장 (PNG + SVG)

def chart8_team():
    a = q("SELECT amount_class AS c, count(*) AS n FROM omm_recipe_ingredients GROUP BY 1")
    if a.empty: return empty('8_신뢰도.png', 8, '수량 표기 신뢰도', '레시피 재료 데이터 없음')
    lab = {'AMOUNT_MEASURED': '정량 (g · T · 컵)', 'AMOUNT_COUNTED': '개수 (개 · 모 · 대)', 'AMOUNT_VAGUE': '모호 (약간 · 넉넉히)', 'AMOUNT_MISSING': '수량 없음'}
    col = {'AMOUNT_MEASURED': S[0], 'AMOUNT_COUNTED': S[2], 'AMOUNT_VAGUE': S[1], 'AMOUNT_MISSING': MUTED}
    a = a.set_index('c').reindex(list(lab)).fillna(0)
    g = q("""SELECT rm.reliability_grade AS g, count(*) AS n, avg(r.avg_rating) AS r, percentile_cont(0.5) WITHIN GROUP (ORDER BY r.view_count) AS v
             FROM omm_recipe_metrics rm JOIN omm_recipes r USING (recipe_id) WHERE rm.reliability_grade IS NOT NULL GROUP BY 1 ORDER BY 1""")
    v = q("SELECT unit AS u, count(*) AS n FROM omm_recipe_ingredients WHERE amount_class = 'AMOUNT_VAGUE' AND unit IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
    fig, axs = plt.subplots(1, 4, figsize=(17, 6), gridspec_kw={'width_ratios': [1.2, 1, 1, 1]})
    w, _ = axs[0].pie(a.n, colors=[col[c] for c in a.index], startangle=90, counterclock=False,
                      wedgeprops={'width': 0.38, 'edgecolor': SURF, 'linewidth': 2})
    tot = a.n.sum()
    axs[0].legend(w, [f'{lab[c]}  {n / tot * 100:.1f}%' for c, n in zip(a.index, a.n)], loc='upper center', bbox_to_anchor=(0.5, 0.02), ncol=2, fontsize=11)
    axs[0].text(0, 0, f'재료줄\n{tot:,.0f}', ha='center', va='center', color=INK, weight='bold'); axs[0].set_title('⑧ 재료 수량 표기 방식')
    gc = {'REL_A': S[0], 'REL_B': S[2], 'REL_C': S[3], 'REL_D': S[1]}
    g['lbl'] = g.g.str.replace('REL_', '', regex=False)     # 화면에는 A · B · C · D
    axs[1].bar(g.lbl, g.n, color=[gc[x] for x in g.g], width=0.6)
    for i, n in enumerate(g.n): axs[1].text(i, n, f'{n:,}', ha='center', va='bottom', color=INK2)
    axs[1].set_title('레시피 신뢰도 등급'); axs[1].grid(axis='x', visible=False)
    axs[2].bar(g.lbl, g.r, color=[gc[x] for x in g.g], width=0.6)
    for i, r in enumerate(g.r): axs[2].text(i, r, f'★{r:.2f}', ha='center', va='bottom', color=INK)
    axs[2].set_ylim(max(0, g.r.min() - 0.8) if len(g) else 0, 5.2); axs[2].set_title('등급별 평균 별점'); axs[2].grid(axis='x', visible=False)
    vv = v[::-1]
    axs[3].barh(vv.u, vv.n, color=S[1], height=0.6)
    for y, n in enumerate(vv.n): axs[3].text(n, y, f'  {n:,}', va='center', color=INK2, fontsize=11)
    axs[3].set_title('자주 쓰는 모호한 표현'); axs[3].grid(axis='y', visible=False)
    note(axs[1], '등급 = 정량 · 개수로 적은 재료 비율 · A ≥ 90% · B ≥ 70% · C ≥ 50% · D < 50%')
    save(fig, '7_신뢰도.png', 7, '수량 표기 신뢰도', '"약간 · 넉넉히"처럼 모호하게 적은 레시피 비율과 별점')

# ───────── 4팀 추가 (2026-11-29 판): 모호한 양은 어디에 집중되나 + 결론 (민감도 분석, 식품수급표 비교) ─────────
# 조리 순서 (팀 MongoDB), 1인분 재료비 (KAMIS), 주재료 / 장식용, 식품수급표 (한국농촌경제연구원 2023)는 data_78 폴더의 작은 표에서 읽는다.
# 2026-11-30 형진: 홈페이지도 발표와 같은 순서 (⑦ 계량 신뢰도, ⑧ 재료 네트워크). 파일 이름 a8_measure.py 와 chart8()은 서버 약속이라 그대로 두고, 그림 번호만 7 로 씀 (report.py SOURCES, 화면 탭 이름도 같이 바꿈).
import os
import pandas as pd
try:
    DATA78 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data_78')
except NameError:                       # 노트북에서 이 내용을 그대로 실행할 때는 __file__ 이 없음
    DATA78 = os.path.join(os.getcwd(), 'data_78')

def dumbbell(ax, rows, xmax):
    # rows = [(줄 이름, 왼쪽 이름, 왼쪽 값, 오른쪽 이름, 오른쪽 값)] → 정확 (파랑) ●─● 모호하게 (주황)
    for y, (lab, a, va, b, vb) in enumerate(rows[::-1]):
        ax.plot([va, vb], [y, y], color='#bbbbbb', lw=3, zorder=1)
        ax.scatter([va], [y], s=150, color=S[0], zorder=2); ax.scatter([vb], [y], s=150, color=S[1], zorder=2)
        ax.annotate(f'{a}\n{va:.1f}%', (va, y), xytext=(-6, 11), textcoords='offset points', ha='right', fontsize=10, color=S[0])
        ax.annotate(f'{b}\n{vb:.1f}%', (vb, y), xytext=(6, 11), textcoords='offset points', ha='left', fontsize=10, color=S[1])
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows[::-1]])
    ax.set_ylim(-0.6, len(rows) - 0.1); ax.set_xlim(0, xmax); ax.set_xlabel('모호하게 적은 줄 비율 (%)')
    ax.grid(axis='y', visible=False)

# ── 결론 ① 히트맵 그리는 함수 ──
# 결론 ① 히트맵: 중심 재료 10 × (⑧ 연결 수, ⑧ 레시피 기준 사용량, ⑦ 모호 비율, 결론 ① 사용량 변동 폭, 결론 ② 식품수급표 순위, 판정)
# 노트북 셀과 홈페이지 a8에서 같이 쓰는 함수. 입력은 이미 읽어 둔 표 넷.
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

KFBS_OF = {'다진마늘': '마늘', '대파': '파', '쪽파': '파', '양파': '양파', '계란': '달걀', '당근': '당근',
           '청양고추': '풋고추', '밥': '쌀', '오이': '오이', '우유': '우유'}

def heat_table(nodes, spread, use_g, kfbs):
    """nodes: label, degree / spread: std_name, 편차_pct, (모호비율_pct) / use_g: std_name → g 합 / kfbs: kfbs_item, 공급순위, 레시피순위"""
    j = nodes.merge(spread, left_on='label', right_on='std_name')
    top = j.sort_values('degree', ascending=False).head(10).copy()
    top['사용량_kg'] = top['label'].map(use_g) / 1000
    k = kfbs.set_index('kfbs_item')
    top['공식순위'] = [k.loc[KFBS_OF[n], '공급순위'] if KFBS_OF.get(n) in k.index else np.nan for n in top['label']]
    top['레시피순위'] = [k.loc[KFBS_OF[n], '레시피순위'] if KFBS_OF.get(n) in k.index else np.nan for n in top['label']]
    # 판정 = Statistics Canada (캐나다 통계청) 예전 품질 기준의 변동계수 구간을 빌려 옴: 16.5% 이하 / 16.6~33.3% / 33.3% 넘음
    top['판정'] = np.select([top['편차_pct'] <= 16.5, top['편차_pct'] <= 33.3], ['신뢰 가능', '주의 필요'], '신뢰 어려움')
    return top.reset_index(drop=True)

def draw_heat(ax, t, has_vague=True):
    cols = [('degree', '⑧ 연결 수', True, '{:,.0f}'),
            ('사용량_kg', '⑧ 레시피 기준\n사용량 (kg)', True, '{:,.0f}')]
    if has_vague: cols.append(('모호비율_pct', '⑦ 모호 비율\n(전체 줄, %)', False, '{:.1f}%'))
    cols += [('편차_pct', '결론 ① 사용량 변동 폭\n(민감도, %)', False, '{:.1f}%')]
    # 색: 연결 수, 사용량 = 크기만 (흰색 → 파랑, 칸 안 순위). 모호, 사용량 변동 폭, 순위 차이 = 기준값으로 파랑 (좋음) / 주황 (조심)
    score = []
    for c, _, hi_good, _ in cols:
        if hi_good: score.append(0.5 + 0.5 * t[c].rank(pct=True))
        else:       score.append(np.clip(1 - t[c] / 30, 0, 1))          # 0% 파랑, 15% 흰색, 30% 넘으면 주황
    gap = (t['공식순위'] - t['레시피순위']).abs()
    score.append(np.clip(1 - gap / 16, 0, 1))                          # 순위 차이 0 파랑, 8 흰색, 16 넘으면 주황
    score.append(t['판정'].map({'신뢰 가능': 1.0, '주의 필요': 0.3, '신뢰 어려움': 0.0}).values)
    M = np.vstack(score).T
    cmap = LinearSegmentedColormap.from_list('og_bl', ['#e07a2e', '#f7f3ee', '#2a78d6'])
    ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect='auto')
    labels = [x[1] for x in cols] + ['결론 ② 식품수급표\n순위 (공식 / 레시피)', '판정\n(캐나다 통계청 구간)']
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, fontsize=10)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(t))); ax.set_yticklabels(t['label'], fontsize=12)
    for i, r in t.iterrows():
        for jx, (c, _, _, fmt) in enumerate(cols):
            ax.text(jx, i, fmt.format(r[c]), ha='center', va='center', fontsize=10.5, color='#111')
        txt = '-' if pd.isna(r['공식순위']) else f"{int(r['공식순위'])}위 / {int(r['레시피순위'])}위"
        ax.text(len(cols), i, txt, ha='center', va='center', fontsize=10.5, color='#111')
        ax.text(len(cols) + 1, i, r['판정'], ha='center', va='center', fontsize=11, weight='bold', color='#111' if r['판정'] == '주의 필요' else 'white')
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xticks(np.arange(-.5, len(labels)), minor=True); ax.set_yticks(np.arange(-.5, len(t)), minor=True)
    ax.grid(which='minor', color='white', linewidth=2); ax.tick_params(which='minor', length=0)
    ax.tick_params(axis='both', length=0)

def draw_heat3(ax, t):
    """발표 (캔바 32장)와 같은 3칸 성적표: ⑦ 모호 비율 → 결론 ① 사용량 변동 폭 → 판정. 왼쪽부터 읽으면 원인 → 결과 → 판정"""
    cmap = LinearSegmentedColormap.from_list('bl_w_o', ['#2a78d6', '#ffffff', '#e07a2e'])
    col = lambda v: cmap(min(v, 30) / 30)                               # 0% 파랑, 15% 흰색, 30% 넘으면 주황
    JC = {'신뢰 가능': ('#2a78d6', 'white'), '주의 필요': ('#f0c39a', '#5a3000'), '신뢰 어려움': ('#e07a2e', 'white')}
    W = [1.0, 1.25, 1.1]; X = [0, 1.0, 2.25]
    heads = ['⑦ 모호 비율 (전체 줄)', '결론 ① 사용량 변동 폭', '판정']
    for i, r in t.iterrows():
        m, d, j = r['모호비율_pct'], r['편차_pct'], r['판정']
        cells = [(f'{m:.1f}%', col(m), 'black' if 6 < m < 24 else 'white'),
                 (f'{d:.1f}%', col(d), 'black' if 6 < d < 24 else 'white'),
                 (j, JC[j][0], JC[j][1])]
        for (txt, fc, tc), x, w in zip(cells, X, W):
            ax.add_patch(plt.Rectangle((x, i), w, 1, facecolor=fc, edgecolor='white', lw=3))
            ax.text(x + w / 2, i + 0.5, txt, ha='center', va='center', fontsize=15, color=tc, fontweight='bold' if x == X[2] else 'normal')
        ax.text(-0.08, i + 0.5, r['label'], ha='right', va='center', fontsize=15)
    for h, x, w in zip(heads, X, W):
        ax.text(x + w / 2, -0.35, h, ha='center', va='bottom', fontsize=13, color='#333')
    ax.annotate('', xy=(3.3, -1.05), xytext=(0.05, -1.05), arrowprops=dict(arrowstyle='->', color='#999', lw=1.5))
    ax.text(1.68, -1.2, '모호하게 적은 비율이 높으면 → 변동이 크고 → 판정이 낮다', ha='center', va='bottom', fontsize=12, color='#666')
    ax.set_xlim(-0.85, 3.4); ax.set_ylim(len(t) + 0.1, -1.9); ax.axis('off')

# ── 결론 ② 순위 대조 그리는 함수 ──
CENTER_KFBS = {'마늘', '파', '양파', '달걀', '당근', '풋고추', '쌀', '오이', '우유'}   # 결론 ① 성적표의 중심 재료 10개 (대파, 쪽파 = 파)

def draw_rank_compare(ax, kf, highlight=CENTER_KFBS):
    """kf: kfbs_item, g_per_day_2023, 공급순위, 레시피순위. 줄 = 품목 (식품수급표 순위 차례), 가로 = 순위.
    한 줄 안에서 파랑 = 식품수급표 순위, 주황 = 레시피 순위. ★ + 초록 바탕 = 중심 재료"""
    k = kf.sort_values('공급순위').reset_index(drop=True)
    n = len(k)
    for y, r in k.iterrows():
        if r['kfbs_item'] in highlight:
            ax.axhspan(y - 0.45, y + 0.45, color='#e3f4e6', zorder=0)
        a, b = r['공급순위'], r['레시피순위']
        far = abs(a - b) >= 10
        ax.plot([a, b], [y, y], color='#e07a2e' if far else '#c9c9c9', lw=2.5 if far else 2, zorder=1)
        ax.scatter([a], [y], s=60, color='#2a78d6', zorder=2)
        ax.scatter([b], [y], s=60, color='#e07a2e', zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{'★ ' if r['kfbs_item'] in highlight else ''}{int(r['공급순위'])}. {r['kfbs_item']} ({r['g_per_day_2023']:.1f} g)" for _, r in k.iterrows()], fontsize=10)
    for t, (_, r) in zip(ax.get_yticklabels(), k.iterrows()):
        if r['kfbs_item'] in highlight: t.set_fontweight('bold'); t.set_color('#1a7a32')
        if abs(r['공급순위'] - r['레시피순위']) >= 10: t.set_color('#c05a10')
    ax.set_ylim(n - 0.4, -0.6)
    ax.set_xlim(0, n + 1); ax.set_xticks([1, 5, 10, 15, 20, 25, 30, 35])
    ax.set_xlabel('순위 (1 = 가장 많음)    파랑 점 = 식품수급표 순위 / 주황 점 = 레시피 순위')
    ax.xaxis.set_label_position('top'); ax.xaxis.tick_top()
    for s in ['right', 'bottom']: ax.spines[s].set_visible(False)
    ax.grid(axis='x', color='#eee')

# ── 4팀 11-29: 발표 (캔바)와 같은 큰 글씨 가로판 차트 ──
def wide_criteria(rows, ex):
    """정확히 적는 쪽 ●─● 모호하게 적는 쪽, 네 기준 + 오른쪽 레시피 예시"""
    fig = plt.figure(figsize=(12, 7.6))
    ax = fig.add_axes([0.20, 0.12, 0.50, 0.72])
    for y, (lab, an, a, bn, b) in enumerate(rows):
        ax.plot([a, b], [y, y], color='#c9c9c9', lw=3, zorder=1)
        ax.scatter([a], [y], s=190, color=S[0], zorder=2); ax.scatter([b], [y], s=190, color=S[1], zorder=2)
        ax.annotate(f'{an}\n{a:.1f}%', (a, y), xytext=(-8, 14), textcoords='offset points', ha='right', fontsize=13.5, color=S[0], fontweight='bold')
        ax.annotate(f'{bn}\n{b:.1f}%', (b, y), xytext=(8, 14), textcoords='offset points', ha='left', fontsize=13.5, color=S[1], fontweight='bold')
        ax.text(-2, y, lab, ha='right', va='center', fontsize=16, color=INK)
    ax.set_ylim(len(rows) - 0.4, -0.75); ax.set_xlim(0, 75); ax.set_yticks([])
    ax.tick_params(axis='x', labelsize=13); ax.set_xlabel('모호하게 적은 줄 비율 (%)', fontsize=14)
    for s in ['left', 'right', 'top']: ax.spines[s].set_visible(False)
    ax.grid(axis='x', color='#eee')
    fig.text(0.45, 0.965, '정확히 적는 재료 vs 모호하게 적는 재료', ha='center', va='top', fontsize=17)
    fig.text(0.43, 0.905, '● 파랑 = 정확히 적는 쪽', ha='right', fontsize=13.5, color=S[0], fontweight='bold')
    fig.text(0.46, 0.905, '● 주황 = 모호하게 적는 쪽', ha='left', fontsize=13.5, color=S[1], fontweight='bold')
    bx = fig.add_axes([0.76, 0.12, 0.22, 0.72]); bx.axis('off')
    bx.add_patch(plt.Rectangle((0, 0), 1, 1, transform=bx.transAxes, facecolor='#f4f5f7', edgecolor='#ddd'))
    bx.text(0.06, 0.95, '레시피 한 개 예시', fontsize=14, fontweight='bold', va='top', transform=bx.transAxes)
    bx.text(0.06, 0.885, '파랑 = 숫자로 적음\n주황 = 약간, 적당량', fontsize=11, color='#666', va='top', transform=bx.transAxes)
    for i, (_, r) in enumerate(ex.iterrows()):
        amt = '' if pd.isna(r['raw_amount']) else str(r['raw_amount'])
        bx.text(0.06, 0.74 - i * 0.085, f"{r['raw_name']}  {amt}"[:22], fontsize=13.5, va='top', color=S[1] if r['모호'] else S[0], transform=bx.transAxes)
    return fig

def wide_dumbbell(md):
    """같은 재료: 주재료 ●─● 장식용. 맨 위 회색 줄 = 전체"""
    t = md.pivot(index='재료', columns='쓰임')
    order = [x for x in ['전체', '대파', '쪽파', '오이', '계란', '당근'] if x in t.index]
    fig, ax = plt.subplots(figsize=(12, 7.6))
    for y, g in enumerate(order):
        a, b = t.loc[g, ('모호_pct', '주재료')], t.loc[g, ('모호_pct', '장식용')]
        k = int(t.loc[g, ('줄수', '장식용')])
        if g == '전체': ax.axhspan(y - 0.42, y + 0.42, color='#f1f4f8', zorder=0)
        ax.plot([a, b], [y, y], color='#c9c9c9', lw=3, zorder=1)
        ax.scatter([a], [y], s=170, color=S[0], zorder=2); ax.scatter([b], [y], s=170, color=S[1], zorder=2)
        ax.annotate(f'{a:.1f}%', (a, y), xytext=(0, 13), textcoords='offset points', ha='center', fontsize=15, color=S[0], fontweight='bold')
        ax.annotate(f'{b:.1f}%', (b, y), xytext=(0, 13), textcoords='offset points', ha='center', fontsize=15, color=S[1], fontweight='bold')
        ax.text(-3, y - 0.08, '전체 (모든 재료)' if g == '전체' else g, ha='right', va='center', fontsize=17, color=INK, fontweight='bold' if g == '전체' else 'normal')
        ax.text(-3, y + 0.25, f"장식용 {k}줄" + (', 참고' if k < 15 else ''), ha='right', va='center', fontsize=11.5, color='#888')
    ax.set_ylim(len(order) - 0.4, -0.9); ax.set_xlim(-2, 100); ax.set_yticks([])
    ax.tick_params(axis='x', labelsize=13); ax.set_xlabel('모호하게 적은 줄 비율 (%)', fontsize=14)
    for s in ['left', 'right', 'top']: ax.spines[s].set_visible(False)
    ax.grid(axis='x', color='#eee')
    fig.text(0.5, 0.975, '같은 재료: 주재료 vs 장식용', ha='center', va='top', fontsize=17)
    fig.text(0.40, 0.915, '● 파랑 = 주재료로 쓸 때', ha='right', fontsize=13.5, color=S[0], fontweight='bold')
    fig.text(0.43, 0.915, '● 주황 = 장식용 (토핑, 고명)으로 쓸 때', ha='left', fontsize=13.5, color=S[1], fontweight='bold')
    fig.subplots_adjust(left=0.20, right=0.97, top=0.86, bottom=0.10)
    return fig

def chart8_78():
    # [1단계] data_78의 결과 표 읽기
    seg = pd.read_csv(os.path.join(DATA78, '8_조리순서구간.csv')).set_index('구간')
    sel = pd.read_csv(os.path.join(DATA78, '8_필수선택.csv'))
    pr  = pd.read_csv(os.path.join(DATA78, '8_가격대.csv')).set_index('가격대')
    md  = pd.read_csv(os.path.join(DATA78, '8_주재료장식용.csv'))
    ex  = pd.read_csv(os.path.join(DATA78, '8_예시레시피.csv'))
    sp  = pd.read_csv(os.path.join(DATA78, '78_사용량편차.csv'))
    n   = pd.read_csv(os.path.join(DATA78, '7_연결수.csv'))
    kf  = pd.read_csv(os.path.join(DATA78, '78_식품수급표비교.csv'))
    allmd = md[md['재료'] == '전체'].set_index('쓰임')
    # [2단계 + 3단계-1] 네 기준을 한 그림에: 정확 ●─● 모호하게 + 레시피 예시
    rows = [('① 조리 순서', '초반 재료', seg.loc['초반', '모호_pct'], '후반 재료', seg.loc['후반', '모호_pct']),
            ('② 필수 / 선택', '필수', sel['모호_pct'].iat[0], '취향, 생략 표시', sel['모호_pct'].iat[1]),
            ('③ 1인분 재료비', '가격이 높은 재료', pr.loc['가격이 높은 재료', '모호_pct'], '저렴한 재료', pr.loc['저렴한 재료', '모호_pct']),
            ('④ 주재료 / 장식용', '주재료', allmd.loc['주재료', '모호_pct'], '장식용', allmd.loc['장식용', '모호_pct'])]
    fig = wide_criteria(rows, ex)
    save(fig, '7_모호하게적는재료.png', 7, '모호한 양은 어디에 집중되나',
         '장식용, 마무리, 취향, 저렴한 재료는 모호하게 적고 주재료, 앞 단계, 필수, 가격이 높은 재료는 정확히 적음')
    # [3단계-2] 같은 재료: 주재료 ●─● 장식용
    per = md[md['재료'] != '전체'].pivot(index='재료', columns='쓰임', values=['모호_pct', '줄수'])
    order = [x for x in ['대파', '쪽파', '오이', '계란', '당근'] if x in per.index]
    rows2 = [(f"{g} (장식용 {int(per.loc[g, ('줄수', '장식용')])}줄{', 참고' if per.loc[g, ('줄수', '장식용')] < 15 else ''})",
              '주재료', per.loc[g, ('모호_pct', '주재료')], '장식용', per.loc[g, ('모호_pct', '장식용')]) for g in order]
    fig2 = wide_dumbbell(md)
    save(fig2, '7_주재료장식용.png', 7, '같은 재료도 주재료와 장식용에 따라 다르게 적음', '대파 주재료 11.2% → 장식용 73.9%')
    # [3단계-3] 결론 ① 민감도 분석: 중심 재료 성적표 (히트맵)
    #   사용량 변동 폭 = (모호한 줄에 가장 많은 값을 넣은 사용량 − 가장 적은 값을 넣은 사용량) ÷ 가장 적은 값을 넣은 사용량. 가장 적은 값 = 1g, 가장 많은 값 = 숫자로 적은 줄의 상위 25%
    use_g = pd.read_csv(os.path.join(DATA78, '7_재료사용량.csv')).set_index('std_name')['총사용량_g']
    kr = kf.copy()
    kr['공급순위'] = kr['g_per_day_2023'].rank(ascending=False).astype(int)
    kr['레시피순위'] = kr['레시피사용량_g'].rank(ascending=False).astype(int)
    tb = heat_table(n, sp, use_g, kr)
    fig3, ax3 = plt.subplots(figsize=(12, 7.6))
    draw_heat3(ax3, tb)
    ax3.set_title('결론 ① 중심 재료 성적표 (민감도 분석)', pad=6)
    fig3.text(0.5, 0.02, '판정 구간: 16.5% 이하 신뢰 가능 / 16.6~33.3% 주의 필요 / 33.3% 넘음 신뢰 어려움 (캐나다 통계청 기준)', ha='center', fontsize=11, color='#555')
    save(fig3, '7_민감도분석.png', 7, '결론 ① 민감도 분석 (중심 재료 성적표)', '모호한 줄의 양 가정을 바꿔도 중심 재료 10개 중 7개는 10% 안 (신뢰 가능). 대파, 쪽파는 주의 필요, 당근은 신뢰 어려움 (캐나다 통계청 변동계수 구간을 빌림)')
    # [3단계-4] 결론 ② 식품수급표 순위 대조: 식품수급표 품목 중 가정 레시피 재료와 맞춘 36개, 공식 순위 ●─● 레시피 순위
    kr2 = kf.copy()
    kr2['공급순위'] = kr2['g_per_day_2023'].rank(ascending=False, method='first').astype(int)
    kr2['레시피순위'] = kr2['레시피사용량_g'].rank(ascending=False, method='first').astype(int)
    rho = round(kr2['g_per_day_2023'].rank().corr(kr2['레시피사용량_g'].rank()), 2)   # 순위 상관 (Spearman). 팀 서버에 scipy 가 없어 순위로 바꿔 상관을 셈 (같은 값)
    fig4, ax4 = plt.subplots(figsize=(10, 12))
    draw_rank_compare(ax4, kr2)
    ax4.set_title(f'결론 ② 식품수급표 순위 vs 레시피 순위, 품목 {len(kr2)}개, 순위 상관 {rho}\n줄 = 품목 (식품수급표 순위 차례). ★ 초록 바탕 = 중심 재료 (성적표). 주황 이름 = 두 순위가 10 넘게 차이', pad=30)
    note(ax4, '출처: 한국농촌경제연구원 「2023 식품수급표」 4.4 (잠정치). 식품수급표 품목 중 가정 레시피 재료와 맞춘 36개')
    save(fig4, '7_식품수급표.png', 7, '결론 ② 공식 통계와 순위 대조', '전체 순서의 흐름은 같음 (순위 상관 0.74), 품목별 차이는 있음')

def chart8_label():
    """2026-11-30 형진: 팀 처음 차트에서 「재료 수량 표기 방식」 과 「자주 쓰는 모호한 표현」 두 칸만 살림 (신뢰도 등급, 등급별 별점은 뺌)"""
    a = q("SELECT amount_class AS c, count(*) AS n FROM omm_recipe_ingredients GROUP BY 1")
    if a.empty: return empty('7_표기방식.png', 7, '재료 수량 표기 방식', '레시피 재료 데이터 없음')
    lab = {'AMOUNT_MEASURED': '정량 (g · T · 컵)', 'AMOUNT_COUNTED': '개수 (개 · 모 · 대)', 'AMOUNT_VAGUE': '모호 (약간 · 넉넉히)', 'AMOUNT_MISSING': '수량 없음'}
    col = {'AMOUNT_MEASURED': S[0], 'AMOUNT_COUNTED': S[2], 'AMOUNT_VAGUE': S[1], 'AMOUNT_MISSING': MUTED}
    a = a.set_index('c').reindex(list(lab)).fillna(0)
    v = q("SELECT unit AS u, count(*) AS n FROM omm_recipe_ingredients WHERE amount_class = 'AMOUNT_VAGUE' AND unit IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
    fig, axs = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={'width_ratios': [1.1, 1]})
    w, _ = axs[0].pie(a.n, colors=[col[c] for c in a.index], startangle=90, counterclock=False,
                      wedgeprops={'width': 0.38, 'edgecolor': SURF, 'linewidth': 2})
    tot = a.n.sum()
    axs[0].legend(w, [f'{lab[c]}  {n / tot * 100:.1f}%' for c, n in zip(a.index, a.n)], loc='upper center', bbox_to_anchor=(0.5, 0.02), ncol=2, fontsize=11)
    axs[0].text(0, 0, f'재료줄\n{tot:,.0f}', ha='center', va='center', color=INK, weight='bold'); axs[0].set_title('⑦ 재료 수량 표기 방식')
    vv = v[::-1]
    axs[1].barh(vv.u, vv.n, color=S[1], height=0.6)
    for y, n in enumerate(vv.n): axs[1].text(n, y, f'  {n:,}', va='center', color=INK2, fontsize=11)
    axs[1].set_title('자주 쓰는 모호한 표현'); axs[1].grid(axis='y', visible=False)
    save(fig, '7_표기방식.png', 7, '재료 수량 표기 방식과 자주 쓰는 모호한 표현', '재료 줄을 정량, 개수, 모호, 수량 없음으로 나눈 비율과 모호하게 적을 때 가장 많이 쓰는 말')

def chart8():
    # chart8_team()    # 예전 표기 4분류 차트 (팀 분석). 그리지 않음 (도넛, 모호 표현 두 칸만 chart8_label 로 살림)
    chart8_label()     # ⑦ 첫 그림: 재료 수량 표기 방식 + 자주 쓰는 모호한 표현
    chart8_78()        # 4팀 분석 차트

if __name__ == '__main__':
    chart8()