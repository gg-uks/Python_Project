"""② 집밥 물가 지수 — 메뉴 1인분 재료비가 언제 · 얼마나 · 왜 움직이나 (KAMIS 월별 소매가 × 만개 레시피 재료량)
이 파일만 고치면 돼요. (파일 이름은 사이트 자동 그리기 때문에 a2_rating_cost.py 그대로 둬요)
  - 서버는 매일 18:30 charts_v4.py 가 이 파일의 chart2() 을 불러 그림을 다시 그려요.
  - 관리자 화면 › 데이터 분석 탭의 '차트 그리기' 코드 칸에 이 파일 내용이 그대로 보여요.
  - 별점 분석은 뺐어요: 후기가 적고 별점이 5.0 에 몰려 있어 재료비와 비교할 만한 차이가 없었음
  - 방법: 메뉴마다 '대표 장바구니' = 그 메뉴 레시피들의 1인분 평균 재료량(g, 양념 제외)
          → 달마다 KAMIS 소매 100g 가격을 곱해 메뉴 1인분 재료비를 다시 계산 (장바구니는 고정, 가격만 바뀜)
  - chart2() 하나가 그림 6장을 차례로 그려요
      2_집밥물가          인기 메뉴 장바구니 재료비 지수 (월별, 몇 년 흐름)
      2b_이번달_메뉴      이번 달 평년(지난 몇 년 같은 달 평균)보다 비싼 · 싼 메뉴
      2c_오른_이유        많이 오른 메뉴는 어떤 재료 때문에 올랐나 (재료별 기여 원)
      2f_내린_이유        많이 내린 메뉴는 어떤 재료 때문에 내렸나 (2c 와 같은 방식)
      2d_싼_달            메뉴별로 1년 중 재료비가 싼 달 · 비싼 달 (해 먹기 좋은 때)
      2e_변동성           재료비가 가장 출렁이는 메뉴 (가격 책정 위험)
"""
from common import *
import matplotlib.patheffects as pe

BLUE, ORANGE, GRAY = '#1f5fbf', '#d0471f', '#6f6e69'
LINES = ['#d0471f', '#138a5a', '#b07800', '#7a3fb0']
MIN_RECIPES, TOP_MENUS = 20, 40        # 레시피 20개 이상인 메뉴 중 조회수 합 상위 40개

# [1단계] DB에서 데이터 불러오기 (q = SQL → pandas DataFrame)
# [2단계] pandas 로 가공
# [3단계] matplotlib 으로 그리고 save() 로 저장 (PNG + SVG)

SQL_MENU = f"""SELECT r.menu_id, m.name AS menu, count(*) AS n, coalesce(sum(r.view_count), 0) AS views
               FROM omm_recipes r JOIN omm_menus m USING (menu_id) JOIN omm_recipe_metrics rm USING (recipe_id)
               WHERE rm.priced_ratio >= 0.6 GROUP BY r.menu_id, m.name HAVING count(*) >= {MIN_RECIPES}"""
SQL_BASKET = """SELECT r.menu_id, ri.ingredient_id, i.name AS ing, sum(least(ri.grams / greatest(coalesce(r.servings, 1), 1), 1000)) AS g
                FROM omm_recipes r JOIN omm_recipe_metrics rm USING (recipe_id)
                JOIN omm_recipe_ingredients ri USING (recipe_id) JOIN omm_ingredients i USING (ingredient_id)
                WHERE rm.priced_ratio >= 0.6 AND r.menu_id IS NOT NULL AND NOT i.is_seasoning AND ri.grams > 0
                GROUP BY r.menu_id, ri.ingredient_id, i.name"""
SQL_PRICE = """SELECT ingredient_id, ym, price_per_100g AS p FROM omm_price_monthly
               WHERE market_type = 'MARKET_RETAIL' AND price_per_100g > 0"""

_CACHE = {}
def load(top=None):
    """메뉴 × 월 1인분 재료비 표를 만들어 돌려줌 (같은 실행 안에서는 한 번만 계산) · top = 조회수 상위 몇 개 메뉴 (기본 TOP_MENUS)"""
    top = top or TOP_MENUS
    if top in _CACHE: return _CACHE[top]
    menus = q(SQL_MENU).sort_values('views', ascending=False).head(top).set_index('menu_id')
    bk = q(SQL_BASKET); pr = q(SQL_PRICE)
    if menus.empty or bk.empty or pr.empty: return None
    pr['ym'] = pd.to_datetime(pr.ym)
    P = pr.pivot_table(index='ym', columns='ingredient_id', values='p').sort_index()
    bk = bk[bk.menu_id.isin(menus.index)]
    used = bk.ingredient_id.unique()
    P = P.reindex(columns=[c for c in used if c in P.columns])
    # 기간 고르기: 길게(60개월)부터 줄여 가며, 그 기간 80% 이상 달에 가격이 있는 재료가 장바구니 무게의 60% 이상인 가장 긴 기간
    #   (재료마다 가격이 시작된 달이 달라서, '가격 있는 재료 수'로 달을 거르면 새 재료가 들어올 때 기간이 갑자기 짧아짐)
    wt = bk.groupby('ingredient_id').g.sum()
    for L in (60, 48, 36, 24, 13):
        sub = P[P.index > P.index.max() - pd.DateOffset(months=L)]
        good = sub.columns[sub.notna().mean() >= 0.8]
        covw = wt.reindex(good).sum() / wt.sum()
        if covw >= 0.6: break
    P = sub[good].ffill().bfill()                                           # 빈 달은 앞뒤 값
    print(f'  ② 가격 기간 {P.index.min():%Y-%m} ~ {P.index.max():%Y-%m} ({len(P)}개월) · 가격 있는 재료 {len(good)}개 · 장바구니 무게 {covw:.0%}')
    B = bk.pivot_table(index='menu_id', columns='ingredient_id', values='g', fill_value=0)
    B = B.div(menus.n.reindex(B.index), axis=0)                             # 메뉴 레시피 1개당 평균 1인분 g = 대표 장바구니
    cover = B.reindex(columns=P.columns, fill_value=0).sum(1) / B.sum(1)    # 장바구니 무게 중 가격 있는 재료 비율
    keep = cover[cover >= 0.5].index
    B = B.loc[keep].reindex(columns=P.columns, fill_value=0)
    cost = (P @ (B.T / 100)); cost.columns = menus['menu'].reindex(cost.columns).values   # 월 × 메뉴 1인분 재료비 (원)
    names = dict(zip(bk.ingredient_id, bk.ing))
    _CACHE[top] = dict(cost=cost, P=P, B=B.rename(index=menus['menu'].to_dict()), menus=menus.loc[keep].set_index('menu'),
                       cover=cover.loc[keep].median(), names=names)
    return _CACHE[top]

def _normal(cost, now):
    """평년 = 지난 해들의 같은 달 평균 (최대 5년)"""
    same = cost[(cost.index.month == now.month) & (cost.index < now)].tail(5)
    return same.mean(), len(same)

def chart2():
    _CACHE.clear()
    D = load()
    if D is None or D['cost'].shape[0] < 13: return empty('2_집밥물가.png', '2-1', '집밥 물가 지수', '가격 · 재료량 데이터가 부족')
    cost, menus = D['cost'], D['menus']
    w = (menus.views / menus.views.sum()).reindex(cost.columns).fillna(0)
    basket = (cost * w).sum(1)                                              # 조회수 가중 '인기 메뉴 장바구니'
    base = basket.iloc[:12].mean()
    idx = basket / base * 100
    fig, ax = plt.subplots(figsize=(15, 6.8))
    top4 = menus.views.sort_values(ascending=False).index[:4]
    ends = []                                                               # 오른쪽 끝 글자 (값, 이름, 색, 크기, 굵기) — 아래에서 겹치지 않게 배치
    for i, m in enumerate(top4):
        s = cost[m] / cost[m].iloc[:12].mean() * 100
        ax.plot(s.index, s, color=LINES[i], lw=1.6, alpha=0.75, label=m)
        ends.append((s.iloc[-1], m, LINES[i], 11, 'normal'))
    ax.plot(idx.index, idx, color=BLUE, lw=4, label=f'인기 메뉴 {len(cost.columns)}개 장바구니', zorder=5,
            path_effects=[pe.Stroke(linewidth=7, foreground='white'), pe.Normal()])
    ax.axhline(100, color=GRAY, lw=1, ls=(0, (4, 4)))
    pk = idx.idxmax()
    ax.annotate(f'최고 {idx.max():.0f}\n({pk:%Y-%m})', (pk, idx.max()), xytext=(-12, 16), textcoords='offset points', ha='right', fontsize=12, weight='bold', color=BLUE, zorder=6, path_effects=[pe.withStroke(linewidth=4, foreground='white')])
    ends.append((idx.iloc[-1], f'지금 {idx.iloc[-1]:.0f}', BLUE, 13, 'bold'))
    lo, hi = ax.get_ylim(); gap = (hi - lo) * 0.045                         # 글자끼리 최소 간격
    ends.sort(key=lambda e: e[0]); ys = []
    for k, e in enumerate(ends): ys.append(e[0] if k == 0 else max(e[0], ys[-1] + gap))
    for (v, name, col, fs, wt), y in zip(ends, ys):
        ax.annotate(name, (idx.index[-1], y), xytext=(8, 0), textcoords='offset points', va='center', fontsize=fs, weight=wt, color=col)
    ax.set_ylabel(f'재료비 지수 (처음 12개월 평균 = 100)'); ax.legend(loc='upper left', fontsize=11, ncol=5, frameon=False)
    ax.margins(x=0.06)
    chg = idx.iloc[-1] - 100
    ax.set_title(f'집밥 재료비는 처음 1년 평균보다 {chg:+.0f}% — 가장 비쌌던 때는 {pk:%Y년 %m월}', pad=12)
    note(ax, f'인기 메뉴 {len(cost.columns)}개의 대표 장바구니(레시피 평균 1인분 재료량, 양념 제외)에 매달 KAMIS 소매가를 곱함 · 메뉴 조회수로 가중\n'
             f'장바구니는 고정하고 가격만 바꿔서 순수한 물가 변화만 봄 · 장바구니 무게 중 가격 있는 재료 비율 중앙값 {D["cover"] * 100:.0f}%')
    fig.tight_layout()
    save(fig, '2_집밥물가.png', '2-1', '집밥 물가 지수', f'지금 {idx.iloc[-1]:.0f} (처음 = 100)')

    for f in (chart2_now, chart2_why, chart2_why_down, chart2_season, chart2_risk):
        try: f()
        except Exception as ex: print(f'  ✘ {f.__name__}: {type(ex).__name__}: {ex}')


# ── 2b: 이번 달 평년보다 비싼 · 싼 메뉴 ──
def _vs_normal():
    D = load(); cost = D['cost']; now = cost.index[-1]
    nm, k = _normal(cost, now)
    return (cost.iloc[-1] / nm - 1) * 100, nm, now, k

def chart2_now(top=10):
    D = load()
    if D is None: return empty('2b_이번달_메뉴.png', '2-2', '이번 달 메뉴', '데이터 부족')
    pct, nm, now, k = _vs_normal()
    if k == 0: return empty('2b_이번달_메뉴.png', '2-2', '이번 달 메뉴', '지난해 같은 달 가격이 없음')
    pct = pct.dropna().sort_values()
    sel = pd.concat([pct.head(top), pct.tail(top)]).drop_duplicates()
    fig, ax = plt.subplots(figsize=(13, max(6, 0.42 * len(sel) + 1.5)))
    cols = [BLUE if v < 0 else ORANGE for v in sel]
    ax.barh(range(len(sel)), sel.values, color=cols, height=0.7)
    for y, (m, v) in enumerate(sel.items()):
        ax.text(v + (0.4 if v >= 0 else -0.4), y, f'{v:+.0f}%  ({D["cost"][m].iloc[-1]:,.0f}원)', va='center', ha='left' if v >= 0 else 'right', fontsize=11, color=INK)
    ax.set_yticks(range(len(sel)), sel.index, fontsize=12); ax.axvline(0, color=INK, lw=1)
    lim = sel.abs().max() * 1.6; ax.set_xlim(-lim, lim); ax.grid(axis='y', visible=False)
    ax.set_xlabel('평년 대비 1인분 재료비 (%)')
    low = f'가장 싼 메뉴는 {pct.index[0]}({pct.iloc[0]:+.0f}%)' if pct.iloc[0] < 0 else f'모든 메뉴가 올랐고 가장 덜 오른 메뉴는 {pct.index[0]}({pct.iloc[0]:+.0f}%)'
    ax.set_title(f'{now:%Y년 %m월} 평년보다 가장 비싼 메뉴는 {pct.index[-1]}({pct.iloc[-1]:+.0f}%), {low}', pad=12)
    note(ax, f'평년 = 지난 {k}년 같은 달 재료비 평균(물가 오름세 포함) · 파랑 = 평년보다 쌈 (이번 달 추천) · 주황 = 평년보다 비쌈 · 괄호 = 이번 달 1인분 재료비')
    fig.tight_layout()
    save(fig, '2b_이번달_메뉴.png', '2-2', '이번 달 평년 대비 메뉴', f'최고 {pct.index[-1]} {pct.iloc[-1]:+.0f}% · 최저 {pct.index[0]} {pct.iloc[0]:+.0f}%')
    return pct


# ── 2c · 2f: 많이 오른 · 내린 메뉴는 어떤 재료 때문에 ──
def chart2_why(n_menu=6, n_ing=5, rising=True):
    """rising=True → 2c 오른 이유 · rising=False → 2f 내린 이유 (그리는 방식은 같고 메뉴만 반대쪽에서 고름)"""
    fn, no, word = ('2c_오른_이유.png', '2-3', '오른') if rising else ('2f_내린_이유.png', '2-6', '내린')
    D = load()
    if D is None: return empty(fn, no, f'{word} 이유', '데이터 부족')
    pct, nm, now, k = _vs_normal()
    if k == 0: return empty(fn, no, f'{word} 이유', '지난해 같은 달 가격이 없음')
    P = D['P']; Pn = P[(P.index.month == now.month) & (P.index < now)].tail(5).mean()
    dP = P.iloc[-1] - Pn                                                      # 재료별 100g 가격 변화 (원)
    movers = pct.dropna().sort_values(ascending=not rising).head(n_menu).index
    fig, axes = plt.subplots(2, 3, figsize=(16, 8.5)); out = {}
    for ax, m in zip(axes.flat, movers):
        contrib = (D['B'].loc[m] / 100 * dP).dropna()                         # 재료별 기여 = 장바구니 g × 가격 변화
        contrib = contrib[contrib.abs() > 0].sort_values(key=abs, ascending=False).head(n_ing)[::-1]
        labels = [D['names'].get(i, str(i)) for i in contrib.index]
        out[m] = labels[-1] if labels else ''
        ax.barh(range(len(contrib)), contrib.values, color=[ORANGE if v > 0 else BLUE for v in contrib], height=0.65)
        for y, v in enumerate(contrib.values): ax.text(v, y, f' {v:+,.0f}원 ', va='center', ha='left' if v >= 0 else 'right', fontsize=11, color=INK)
        ax.set_yticks(range(len(contrib)), labels, fontsize=12); ax.axvline(0, color=INK, lw=1)
        lim = max(contrib.abs().max() * 1.7, 1); ax.set_xlim(-lim, lim); ax.grid(axis='y', visible=False)
        tot = D['cost'][m].iloc[-1] - nm[m]
        ax.set_title(f'{m}  {pct[m]:+.0f}% ({tot:+,.0f}원)', fontsize=14, color=INK)
    for ax in list(axes.flat)[len(movers):]: ax.axis('off')
    lead = movers[0]
    fig.suptitle(f'평년보다 가장 많이 {word} {lead} — 주범은 {out.get(lead, "")}', x=0.01, ha='left', fontsize=17, weight='bold', color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=2.5, w_pad=3)
    fig.text(0.01, 0.005, f'{now:%Y년 %m월} vs 평년(지난 {k}년 같은 달) · 막대 = 그 재료 때문에 1인분 재료비가 오른(+) · 내린(−) 금액 = 장바구니 재료량 × 100g 가격 변화',
             color=MUTED, fontsize=12)
    save(fig, fn, no, f'{word} 이유', ' · '.join(f'{m}: {v}' for m, v in out.items()))
    return out

def chart2_why_down():
    return chart2_why(rising=False)


# ── 2d: 메뉴별로 1년 중 싼 달 · 비싼 달 ──
def chart2_season(top=20):
    D = load()
    if D is None or D['cost'].shape[0] < 24: return empty('2d_싼_달.png', '2-4', '싼 달', '2년 이상 가격이 필요')
    cost = D['cost']; menus = D['menus']
    sel = [m for m in menus.views.sort_values(ascending=False).index if m in cost.columns][:top]
    rel = cost[sel] / cost[sel].rolling(12, center=True, min_periods=6).mean() - 1   # 그해 평균 대비 (물가 오름세 빼고 계절만)
    prof = rel.groupby(rel.index.month).mean().T * 100                    # 메뉴 × 1~12월
    fig, ax = plt.subplots(figsize=(15, 0.45 * len(sel) + 2.2))
    lim = max(np.nanpercentile(prof.abs().values, 95), 3)
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list('sea', [BLUE, '#ffffff', ORANGE])
    ax.imshow(prof.values, cmap=cmap, vmin=-lim, vmax=lim, aspect='auto')
    for i in range(prof.shape[0]):
        for j in range(prof.shape[1]):
            v = prof.iat[i, j]
            if np.isfinite(v): ax.text(j, i, f'{v:+.0f}', ha='center', va='center', fontsize=10, color='white' if abs(v) > lim * 0.65 else INK)
        j = int(np.nanargmin(prof.iloc[i].values)); ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=2))
    ax.set_xticks(range(12), [f'{m}월' for m in range(1, 13)], fontsize=12); ax.set_yticks(range(len(sel)), sel, fontsize=12)
    ax.grid(False); ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    best = prof.min(1).sort_values().index[0]
    ax.set_title(f'메뉴마다 재료비가 싼 달이 다르다 — {best}는 {int(prof.loc[best].idxmin())}월에 {prof.loc[best].min():.0f}%', pad=12)
    note(ax, '칸 = 그 달 1인분 재료비가 그해 평균보다 몇 % 비싼지 (몇 년 평균, 해마다 오르는 물가는 뺌) · 파랑 = 쌈 · 주황 = 비쌈 · 테두리 = 가장 싼 달')
    fig.tight_layout()
    save(fig, '2d_싼_달.png', '2-4', '메뉴별 싼 달', f'{best} {int(prof.loc[best].idxmin())}월 {prof.loc[best].min():.0f}%')
    return prof.round(1)


# ── 2e: 재료비가 가장 출렁이는 메뉴 ──
def chart2_risk(months=36, label=6):
    D = load()
    if D is None or D['cost'].shape[0] < 12: return empty('2e_변동성.png', '2-5', '변동성', '데이터 부족')
    c = D['cost'].tail(months); menus = D['menus']
    st = pd.DataFrame({'mean': c.mean(), 'cv': c.std() / c.mean() * 100, 'swing': (c.max() / c.min() - 1) * 100,
                       'views': menus.views.reindex(c.columns)}).dropna()
    fig, ax = plt.subplots(figsize=(14, 7))
    sz = 40 + st.views / st.views.max() * 500
    hot = st.cv >= st.cv.quantile(0.75)
    ax.scatter(st['mean'], st.cv, s=sz, color=np.where(hot, ORANGE, BLUE), alpha=0.6, edgecolor='white', linewidth=1.5)
    for k, (m, r) in enumerate(st.sort_values('cv', ascending=False).head(label).iterrows()):   # 이름표가 겹치지 않게 위 · 아래 번갈아
        ax.annotate(f'{m} ({r.swing:.0f}%)', (r['mean'], r.cv), xytext=(10, 10 if k % 2 == 0 else -14), textcoords='offset points', fontsize=12,
                    color=INK, weight='bold', path_effects=[pe.withStroke(linewidth=4, foreground='white')])
    ax.set_xscale('log'); logticks(ax.xaxis, None, won)
    ax.set_xlabel(f'최근 {months}개월 평균 1인분 재료비'); ax.set_ylabel('월별 재료비 변동 (변동계수 %)')
    top = st.cv.idxmax()
    ax.set_title(f'재료비가 가장 출렁이는 메뉴는 {top} (월 변동 ±{st.cv.max():.0f}%, 최저↔최고 {st.swing[top]:.0f}%)', pad=12)
    note(ax, f'변동계수 = 월별 재료비 표준편차 ÷ 평균 · 괄호 = 최저 달 ↔ 최고 달 차이 · 점 크기 = 조회수 · 주황 = 변동 상위 25% (밀키트 · 급식 가격을 정할 때 위험한 메뉴)')
    fig.tight_layout()
    save(fig, '2e_변동성.png', '2-5', '재료비 변동성', f'최고 {top} ±{st.cv.max():.0f}%')
    return st.sort_values('cv', ascending=False).round(1)

if __name__ == '__main__':
    chart2()
