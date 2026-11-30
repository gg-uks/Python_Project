"""① 레시피 수요 — 사람들은 언제 · 무엇을 찾나 (만개의레시피 등록일)
  - 수요 신호 = 레시피 등록 수 (그 달에 그 메뉴를 해 먹고 올린 사람 수 → 조리 관심의 대리 지표)
      · 달마다 전체 등록 수가 달라서 '그 달 전체 중 이 메뉴 몫'으로 비교 (수요 지수 1 = 1년 평균)
      · 제철 음식(삼계탕 · 떡국 · 김장김치 …)의 정점이 실제 제철과 맞는지로 지표를 검증
  - chart1() 하나가 그림 4장을 차례로 그려요
      1-1 수요 달력        계절을 타는 메뉴 × 1~12월 수요 지수
      1-2 제철 검증        제철을 아는 메뉴로 등록 정점이 맞는지 확인
      1-3 계절 순위        계절을 가장 많이 타는 메뉴 · 1년 내내 고른 메뉴
      1-4 수요 × 가격      수요가 몰리는 달에 재료비도 비싼 메뉴 (② 집밥 물가와 연결)
"""
from common import *
import matplotlib.patheffects as pe
from matplotlib.colors import LinearSegmentedColormap

BLUE, ORANGE, GREEN, GRAY = '#1f5fbf', '#d0471f', '#138a5a', '#6f6e69'
MIN_MENU = 60                     # 수요 달력에 넣을 메뉴: 레시피 60개 이상
SEASON = {'삼계탕': [6, 7, 8], '떡국': [12, 1, 2], '김장김치': [11, 12], '냉면': [5, 6, 7, 8], '콩국수': [6, 7, 8],
          '팥죽': [11, 12, 1], '오이소박이': [4, 5, 6], '동치미': [11, 12, 1], '송편': [9, 10], '수박화채': [6, 7, 8]}   # 검증용 제철
CMAP = LinearSegmentedColormap.from_list('dem', [BLUE, '#ffffff', ORANGE])
MON = [f'{m}월' for m in range(1, 13)]

# [1단계] DB에서 데이터 불러오기 (q = SQL → pandas DataFrame)
# [2단계] pandas 로 가공
# [3단계] matplotlib 으로 그리고 save() 로 저장 (PNG + SVG)

SQL = """SELECT r.recipe_id, r.registered_at, m.name AS menu
         FROM omm_recipes r LEFT JOIN omm_menus m USING (menu_id)
         WHERE r.registered_at IS NOT NULL"""

_C = {}
def load():
    """레시피 표 + 메뉴 × 월 수요 지수 (같은 실행 안에서는 한 번만 계산)"""
    if 'd' in _C: return _C
    d = q(SQL)
    d['registered_at'] = pd.to_datetime(d.registered_at); d['mon'] = d.registered_at.dt.month
    # 수요 지수: (메뉴 × 달 등록 수) ÷ (메뉴 전체 × 그 달이 전체에서 차지하는 몫) → 1 = 그 메뉴의 평소 수준
    m = d[d.menu.notna()]
    tot = m.groupby('menu').size(); keep = tot[tot >= MIN_MENU].index
    cnt = m[m.menu.isin(keep)].pivot_table(index='menu', columns='mon', values='recipe_id', aggfunc='count', fill_value=0).reindex(columns=range(1, 13), fill_value=0)
    share = d.groupby('mon').size().reindex(range(1, 13)) / len(d)
    idx = cnt.div(cnt.sum(1), axis=0) / share.values
    arr = idx.values; sm = pd.DataFrame((np.roll(arr, 1, 1) + arr + np.roll(arr, -1, 1)) / 3, index=idx.index, columns=idx.columns)   # 앞뒤 달과 평균 (12월↔1월 이어짐)
    _C.update(d=d, cnt=cnt, idx=idx, sm=sm, tot=tot)
    return _C

def chart1():
    _C.clear()
    D = load()
    if D['cnt'].empty: return empty('1_수요달력.png', '1-1', '수요 달력', '메뉴가 붙은 레시피가 부족')
    sm, idx, cnt = D['sm'], D['idx'], D['cnt']
    peak = sm.max(1); pm = sm.idxmax(1)
    sel = peak[(cnt.max(1) >= 8)].sort_values(ascending=False).head(24).index        # 계절을 가장 타는 24개
    sel = sorted(sel, key=lambda n: (pm[n] - 1) % 12)                                # 정점 달 순서로 (1월 → 12월)
    vals = np.log2(idx.loc[sel].clip(lower=0.2, upper=6))
    fig, ax = plt.subplots(figsize=(15, 0.42 * len(sel) + 2.6))
    ax.imshow(vals.values, cmap=CMAP, vmin=-2, vmax=2, aspect='auto')
    for i, n in enumerate(sel):
        for j in range(12):
            x = idx.at[n, j + 1]
            if x >= 1.5 or x <= 0.3:
                ax.text(j, i, f'×{x:.1f}', ha='center', va='center', fontsize=10, color='white' if abs(np.log2(max(x, .2))) > 1.3 else INK)
    ax.set_xticks(range(12), MON, fontsize=12)
    ax.set_yticks(range(len(sel)), [f'{n} ({cnt.loc[n].sum()})' for n in sel], fontsize=12)
    ax.grid(False); ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    ex = [n for n in ('떡국', '삼계탕', '김장김치', '냉면') if n in idx.index]
    ax.set_title('사람들은 제철에 맞춰 해 먹는다 — ' + ' · '.join(f'{n} {int(idx.loc[n].idxmax())}월 ×{idx.loc[n].max():.1f}' for n in ex[:3]), pad=12)
    note(ax, f'칸 = 수요 지수 (그 달 등록 중 이 메뉴 몫 ÷ 1년 평균 몫, 1 = 평소) · 주황 = 평소보다 많이 해 먹음 · 파랑 = 적게 · ×1.5 이상만 숫자 표시\n'
             f'레시피 {MIN_MENU}개 이상 메뉴 {len(cnt)}개 중 계절을 가장 많이 타는 {len(sel)}개 · 괄호 = 레시피 수 · 레시피 {len(D["d"]):,}개 ({D["d"].registered_at.min():%Y-%m} ~ {D["d"].registered_at.max():%Y-%m})')
    fig.tight_layout()
    save(fig, '1_수요달력.png', '1-1', '메뉴 수요 달력', f'계절을 가장 타는 메뉴 {len(sel)}개')

    for f in (chart1_check, chart1_rank, chart1_price):
        try: f()
        except Exception as ex_: print(f'  ✘ {f.__name__}: {type(ex_).__name__}: {ex_}')


# ── 1-2: 제철 검증 ──
def chart1_check():
    D = load(); idx, cnt = D['idx'], D['cnt']
    names = [n for n in SEASON if n in idx.index][:8]
    if not names: return empty('1b_제철검증.png', '1-2', '제철 검증', '제철 메뉴가 없음')
    rows = (len(names) + 3) // 4
    fig, axes = plt.subplots(rows, 4, figsize=(16, 3.6 * rows + 0.8), sharey=False); axes = np.atleast_1d(axes).ravel()
    hit = 0
    for ax, n in zip(axes, names):
        y = idx.loc[n].values; pk = int(np.argmax(y)) + 1; ok = pk in SEASON[n]; hit += ok
        for m in SEASON[n]: ax.axvspan(m - 0.5, m + 0.5, color='#f3d9cf', zorder=0)
        ax.bar(range(1, 13), y, color=[ORANGE if m == pk else '#9db6dc' for m in range(1, 13)], width=0.7, zorder=2)
        ax.axhline(1, color=GRAY, lw=1, ls=(0, (4, 4)))
        ax.set_xticks(range(1, 13), [str(m) for m in range(1, 13)], fontsize=10); ax.grid(axis='x', visible=False)
        ax.set_title(f'{n} · {"제철 맞음" if ok else "다름"} · 정점 {pk}월 ×{y.max():.1f}', fontsize=14, color=GREEN if ok else ORANGE, loc='left')
        ax.text(0.99, 0.95, f'레시피 {cnt.loc[n].sum()}개', transform=ax.transAxes, ha='right', va='top', fontsize=10, color=MUTED)
    for ax in axes[len(names):]: ax.axis('off')
    fig.suptitle(f'제철을 아는 메뉴 {len(names)}개 중 {hit}개는 등록이 제철 달에 가장 많다 → 등록 수는 계절 수요를 따라간다',
                 x=0.01, ha='left', fontsize=17, weight='bold', color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=2)
    fig.text(0.01, 0.005, '분홍 띠 = 알려진 제철 · 막대 = 수요 지수 (1 = 평소, 점선) · 주황 막대 = 등록이 가장 많은 달 · 등록 수는 실제 소비가 아니라 "해 먹고 올린" 조리 관심의 대리 지표',
             color=MUTED, fontsize=12)
    save(fig, '1b_제철검증.png', '1-2', '제철 메뉴로 검증', f'{len(names)}개 중 {hit}개 정점이 제철')
    return hit, len(names)


# ── 1-3: 계절 순위 ──
def chart1_rank(top=15):
    D = load(); sm, idx, cnt = D['sm'], D['idx'], D['cnt']
    score = sm.max(1) / sm.min(1).clip(lower=0.1)                      # 가장 많은 달 ÷ 가장 적은 달 (앞뒤 달 평균)
    score = score[cnt.sum(1) >= MIN_MENU].sort_values()
    hi, lo = score.tail(top)[::-1], score.head(8)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(16, 7), gridspec_kw={'width_ratios': [1.5, 1]})
    ax.barh(range(len(hi)), hi.values, color=ORANGE, height=0.65)
    for y, (n, v) in enumerate(hi.items()): ax.text(v, y, f'  ×{v:.1f} · 정점 {int(sm.loc[n].idxmax())}월', va='center', fontsize=12, color=INK)
    ax.set_yticks(range(len(hi)), hi.index, fontsize=12); ax.invert_yaxis(); ax.set_xlim(0, hi.max() * 1.45)
    ax.set_title('계절을 가장 많이 타는 메뉴', pad=10); ax.grid(axis='y', visible=False); ax.set_xlabel('가장 많은 달 ÷ 가장 적은 달')
    ax2.barh(range(len(lo)), lo.values, color=BLUE, height=0.65)
    for y, v in enumerate(lo.values): ax2.text(v, y, f'  ×{v:.1f}', va='center', fontsize=12, color=INK)
    ax2.set_yticks(range(len(lo)), lo.index, fontsize=12); ax2.invert_yaxis(); ax2.set_xlim(0, max(3, lo.max() * 1.6))
    ax2.set_title('1년 내내 고르게 해 먹는 메뉴', pad=10); ax2.grid(axis='y', visible=False); ax2.set_xlabel('가장 많은 달 ÷ 가장 적은 달')
    fig.suptitle(f'{hi.index[0]}는 제철 달 수요가 비수기의 {hi.iloc[0]:.0f}배, {lo.index[0]}는 1년 내내 비슷', x=0.01, ha='left', fontsize=17, weight='bold', color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 1), w_pad=4)
    fig.text(0.01, 0.005, f'레시피 {MIN_MENU}개 이상 메뉴 {len(score)}개 · 수요 지수를 앞뒤 달과 평균해 잡음을 줄인 뒤 최대 ÷ 최소 · 마트 · 밀키트 재고와 기획전 시기를 잡는 기준',
             color=MUTED, fontsize=12)
    save(fig, '1c_계절순위.png', '1-3', '계절 순위', f'1위 {hi.index[0]} ×{hi.iloc[0]:.1f}')
    return score


# ── 1-4: 수요 × 가격 (② 집밥 물가와 연결) ──
def chart1_price(top=16):
    from analyses import a2_rating_cost as A2
    D = load(); P = A2.load(top=1000)
    if P is None or P['cost'].shape[0] < 13: return empty('1d_수요x가격.png', '1-4', '수요 × 가격', '월별 재료비가 부족')
    cost = P['cost']
    rel = cost / cost.rolling(12, center=True, min_periods=6).mean() - 1            # 그해 평균 대비 (물가 오름세 빼고 계절만)
    prof = rel.groupby(rel.index.month).mean().T * 100                              # 메뉴 × 1~12월 재료비 %
    sm = D['sm']; both = [n for n in sm.index if n in prof.index]
    if len(both) < 5: return empty('1d_수요x가격.png', '1-4', '수요 × 가격', '수요 · 가격이 같이 있는 메뉴가 부족')
    score = (sm.loc[both].max(1) / sm.loc[both].min(1).clip(lower=0.1)).sort_values(ascending=False).head(top)
    pk = {n: int(sm.loc[n].idxmax()) for n in score.index}
    at = pd.Series({n: prof.at[n, pk[n]] for n in score.index}).sort_values()
    corr = pd.Series({n: np.corrcoef(sm.loc[n].values, prof.loc[n].values)[0, 1] for n in score.index})
    fig, ax = plt.subplots(figsize=(14, 0.45 * len(at) + 2.4))
    ax.barh(range(len(at)), at.values, color=[ORANGE if v > 0 else BLUE for v in at], height=0.65)
    for y, (n, v) in enumerate(at.items()):
        ax.text(v + (0.3 if v >= 0 else -0.3), y, f'{v:+.0f}%  (수요 정점 {pk[n]}월 ×{sm.at[n, pk[n]]:.1f})', va='center', ha='left' if v >= 0 else 'right', fontsize=11, color=INK)
    ax.set_yticks(range(len(at)), at.index, fontsize=12); ax.axvline(0, color=INK, lw=1)
    lim = max(at.abs().max() * 2.2, 5); ax.set_xlim(-lim, lim); ax.grid(axis='y', visible=False)
    ax.set_xlabel('수요가 가장 몰리는 달의 1인분 재료비 (그해 평균 대비 %)')
    worst, best = at.index[-1], at.index[0]
    ax.set_title(f'수요가 몰리는 달에 {worst}는 재료비도 {at.iloc[-1]:+.0f}%, {best}는 오히려 {at.iloc[0]:+.0f}%', pad=12)
    note(ax, '계절을 많이 타는 메뉴 중 ② 집밥 물가 재료비가 있는 메뉴 · 주황 = 제철 수요와 비싼 시기가 겹침 (미리 사 두기 · 가격 방어 필요) · 파랑 = 제철에 재료도 쌈 (기획전 적기)')
    fig.tight_layout()
    save(fig, '1d_수요x가격.png', '1-4', '수요 × 가격 엇박자', f'겹침 최대 {worst} {at.iloc[-1]:+.0f}%')
    return pd.DataFrame({'정점월': pd.Series(pk), '정점_재료비%': at, '수요·가격_상관': corr}).round(2)

if __name__ == '__main__':
    chart1()
