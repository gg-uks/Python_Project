"""⑥ 영양 효율 — 재료비 대비 영양 효율 (공공데이터: KAMIS 소매가 · 식약처 음식 영양)
담당: 3팀 (⑤⑥) · 이 파일만 고치면 돼요.
  - 노트북 notebooks/3팀_⑤⑥.ipynb 에서 고치고 바로 실행해 볼 수 있어요.
  - 서버는 매일 18:30 charts_v4.py 가 이 파일의 chart6() 을 불러 그림을 다시 그려요.
  - 관리자 화면 › 데이터 분석 탭의 '차트 그리기' 코드 칸에 이 파일 내용이 그대로 보여요.

방법 (11-27 3팀 기준으로 바꿈) — '완성 음식 100g' 으로 기준을 통일
  - 예전: 식약처 메뉴 1인분 영양(메뉴마다 60~600g) ÷ 레시피 1인분 재료비(가격 붙은 재료만) → 치킨 98g/1,000원처럼 몇 배 부풀려짐
  - 영양 = 식약처 메뉴 영양 ÷ 1인분 g × 100  (재료별 영양 데이터 omm_nutrition_foods 가 비어 있어 메뉴 단위만 가능)
  - 재료비 = 레시피 재료비(KAMIS 소매 최근 3개월 중 최신, 양념 · 물 제외) ÷ 완성 무게 × 100
      완성 무게 = 재료 총무게 (국 · 찌개 · 죽 · 국수 같은 국물 음식만 물 포함)
      가격 빠진 주재료는 '가격 붙은 무게 비율' 로 보정 · 비율 80% 미만이거나 양이 빈 주재료가 있으면 뺌
  - 메뉴 값 = 레시피 10개 이상 메뉴의 중앙값 · 레시피마다 재료비 차이가 큰 메뉴(위 25% ÷ 아래 25% ≥ 3)는 따로 표시
  그림 (번호 6 · 6-1 ~ 6-5): 6_영양효율.png 단백질 20g 재료비 · 6b_메뉴지도 · 6c_요리종류 (표)
      · 6d_가성비_건강 (단백질 20g 재료비 × 100kcal당 단백질) · 6e_순위범위 (상위 20개의 레시피별 범위 = 레시피에 따라 순위가 얼마나 달라지나)
      · 6f_하루단백질 (하루 단백질 60g 을 한 메뉴로 채울 때 재료비)  — 11-29 추가
  재료비 1년 변화 · 계절 지수는 ② 집밥 물가 지수(a2)로 모음 (11-27 3팀 결정 · 같은 방법이라 겹쳐서)
  디저트·음료는 뺌 (11-29 3팀 결정): 사이트 재료비는 양념값을 빼는 게 대전제인데, 빵 · 과자는 버터 · 설탕 · 밀가루(재료 사전에서 '양념')가
      주재료라 재료비가 몇 배 낮게 잡힘 (예: 쿠키 단백질 20g 636원 → 양념 포함하면 3,498원)
  claude.ai 분석 보고서와 같은 계산: back1 /home/adminc/omm-analysis/value/analyze_value.py
"""
from common import *

WATER = {'물', '얼음', '찬물', '뜨거운물', '끓는물', '미지근한물', '생수', '따뜻한물', '쌀뜨물'}
SOUPY = ('죽', '국밥', '국수', '냉면', '칼국수', '라면', '우동', '짬뽕', '수제비', '떡국', '만둣국', '국', '탕', '찌개', '전골')
MIN_COVER, MIN_RECIPES, MIN_DISH_G = 0.8, 10, 150
COMPARE = ['계란말이', '닭가슴살샐러드', '두부조림', '제육볶음', '불고기', '삼겹살']     # 그림 1 회색 비교 메뉴
EXCLUDE_TYPES = ['디저트·음료']             # 양념(버터 · 설탕 · 밀가루)이 주재료라 '양념 뺀 재료비' 기준에 안 맞음 → ⑥ 모든 그림에서 뺌
SUSPECT = ['무생채', '닭개장']               # 식약처 메뉴 영양값이 레시피와 안 맞아 보임 (무생채 단백질 많음, 닭개장 100g 20kcal) → 그림 4 주황 표시, 그림 5 · 6 에서 뺌
DAY = ['치킨', '닭볶음탕', '스테이크', '닭갈비', '고등어구이', '수육', '계란찜', '두부조림', '삼겹살']   # 그림 6 하루 단백질 60g 비교 메뉴
LABEL4 = {'치킨': (6, 4), '돈가스': (-6, -4), '스테이크': (6, 4), '수육': (6, -12), '닭볶음탕': (6, 4), '삼계탕': (6, -12),
          '고등어구이': (-6, 4), '삼겹살': (6, 4), '멸치볶음': (-6, 6), '쿠키': (6, 4), '무생채': (6, -12), '닭개장': (6, 4)}


def price_at(pr, month, window=3):
    p = pr[(pr.ym <= month) & (pr.ym > month - pd.DateOffset(months=window))]
    return p.sort_values('ym').groupby('ingredient_id').price_per_100g.last()


def chart6():
    # [1단계] DB에서 데이터 불러오기
    ri = q("""SELECT ri.recipe_id, ri.ingredient_id, ri.grams, coalesce(i.name, ri.raw_name) AS name, coalesce(i.is_seasoning, false) AS seasoning
              FROM omm_recipe_ingredients ri LEFT JOIN omm_ingredients i USING (ingredient_id)""")
    rc = q("SELECT recipe_id, menu_id, servings FROM omm_recipes")
    mn = q("""SELECT m.menu_id, m.name, m.dish_type, n.serving_g, n.protein_g_serving, n.kcal_serving, n.value_kind
              FROM omm_menus m JOIN omm_menu_nutrition n USING (menu_id) WHERE n.serving_g > 0""")
    pr = q("SELECT ingredient_id, ym, price_per_100g FROM omm_price_monthly WHERE market_type = 'MARKET_RETAIL' AND price_per_100g > 0")
    if ri.empty or mn.empty or pr.empty: return empty('6_영양효율.png', 6, '재료비 대비 영양 효율', '레시피 · 영양 · 가격 데이터가 없음')

    # [2단계] pandas 로 가공 — 레시피 재료비
    pr['ym'] = pd.to_datetime(pr.ym); base = pr.ym.max(); p_now = price_at(pr, base)
    ri['water'] = ri.name.isin(WATER); ri['main'] = ~ri.seasoning & ~ri.water
    has_g = ri.grams.notna() & (ri.grams > 0)
    d = ri[has_g].copy(); d['p100'] = d.ingredient_id.map(p_now); d['won'] = d.grams / 100 * d.p100
    pm_ = d.main & d.p100.notna()
    r = pd.DataFrame({'total_g': d.groupby('recipe_id').grams.sum(),
                      'water_g': d[d.water].groupby('recipe_id').grams.sum(),
                      'main_g': d[d.main].groupby('recipe_id').grams.sum(),
                      'priced_g': d[pm_].groupby('recipe_id').grams.sum(),
                      'priced_won': d[pm_].groupby('recipe_id').won.sum()}).fillna({'water_g': 0, 'priced_g': 0, 'priced_won': 0})
    r['main_missing'] = ri[ri.main & ~has_g].groupby('recipe_id').size().reindex(r.index).fillna(0)
    r = r.join(rc.set_index('recipe_id'), how='inner')
    r['cover'] = r.priced_g / r.main_g
    r['cost'] = r.priced_won / r.cover
    liquid = set(mn[mn.value_kind.fillna('').str.startswith('mL') | (mn.dish_type == '국·찌개') | mn.name.str.endswith(SOUPY)].menu_id)
    r['dish_g'] = np.where(r.menu_id.isin(liquid), r.total_g, r.total_g - r.water_g)
    r['won_100g'] = r.cost / r.dish_g * 100
    ok = r[(r.main_missing == 0) & (r.cover >= MIN_COVER) & (r.dish_g >= MIN_DISH_G) & r.won_100g.between(20, 5000)]

    # 메뉴 값 (중앙값)
    g = ok.groupby('menu_id').won_100g
    v = mn.set_index('menu_id').join(pd.DataFrame({'n': g.size(), 'won_100g': g.median(), 'q1': g.quantile(.25), 'q3': g.quantile(.75)}), how='inner')
    v = v[(v.n >= MIN_RECIPES) & ~v.dish_type.isin(EXCLUDE_TYPES)].copy()
    v['prot_100g'] = v.protein_g_serving / v.serving_g * 100
    v['prot_per_1000'] = v.prot_100g / v.won_100g * 1000
    v['won_20g'] = v.won_100g / v.prot_100g * 20
    v['mixed'] = v.q3 / v.q1 >= 3


    # [3단계] 그림 — ⑥ 보고서(claude.ai)와 같은 순서로 한 장에 하나씩 (모두 분석 번호 6)
    # 그림 1 · 단백질 20g 을 만드는 재료비  (파일 이름은 그대로: 관리자 › 데이터 분석 탭이 이 이름으로 찾음)
    good = v[(v.prot_100g >= 8) & ~v.mixed].sort_values('won_20g')
    top = good.head(12); ref = v[v.name.isin(COMPARE) & ~v.index.isin(top.index)].sort_values('won_20g')
    t = pd.concat([top, ref]).iloc[::-1]
    fig, a1 = plt.subplots(figsize=(11, 7.6))
    a1.barh(t.name, t.won_20g, color=[S[0] if i in top.index else MUTED for i in t.index], height=0.62)
    for yy, val in enumerate(t.won_20g): a1.text(val, yy, f'  {val:,.0f}원', va='center', fontsize=11, color=INK2)
    a1.set_xlim(0, t.won_20g.max() * 1.2); a1.grid(axis='y', visible=False)
    a1.set_title('⑥ 단백질 20g 을 만드는 재료비 — 닭 요리가 가장 싸요', pad=12); a1.set_xlabel('원 (완성 음식 기준)')
    note(a1, '파랑: 100g 당 단백질 8g↑ · 레시피마다 재료비 차이가 크지 않은 메뉴 중 싼 12개 · 회색: 자주 먹는 메뉴 비교')
    save(fig, '6_영양효율.png', 6, '단백질 20g 을 만드는 재료비',
         f'1위 {top.iloc[0]["name"]} {top.iloc[0].won_20g:,.0f}원 · 메뉴 {len(v)}개 중앙값 {v.won_20g.median():,.0f}원 · 완성 100g 기준 (식약처 · KAMIS {base:%Y-%m})')

    # 그림 2 · 재료비와 단백질로 본 메뉴 지도
    fig, a2 = plt.subplots(figsize=(12, 7.6))
    a2.set_xscale('log')
    a2.scatter(v[~v.mixed].won_100g, v[~v.mixed].prot_100g, s=34, color=S[0], alpha=0.75, edgecolor=SURF, linewidth=0.8, label='메뉴')
    a2.scatter(v[v.mixed].won_100g, v[v.mixed].prot_100g, s=34, facecolor='none', edgecolor=MUTED, linewidth=1.2, label='레시피마다 재료비 차이 큼')
    xs = np.geomspace(100, 3000, 60)
    for k in (5, 20, 50):
        ys = k * xs / 1000; keep = ys <= v.prot_100g.max() * 1.05
        a2.plot(xs[keep], ys[keep], ls=':', color=MUTED, lw=1)
        a2.text(xs[keep][-1], ys[keep][-1], f'1,000원당 {k}g ', ha='right', va='bottom', color=INK2, fontsize=10)
    for _, rr in v[v.name.isin(['닭꼬치', '치킨', '고등어구이', '멸치볶음', '수육', '계란말이', '제육볶음', '삼겹살', '불고기', '라면'])].iterrows():
        a2.annotate(rr['name'], (rr.won_100g, rr.prot_100g), xytext=(5, -13) if rr['name'] == '수육' else (5, 4), textcoords='offset points', fontsize=10, color=INK)
    a2.set_xlim(100, 3000); a2.set_xticks([100, 200, 500, 1000, 2000, 3000], ['100', '200', '500', '1,000', '2,000', '3,000'])
    a2.minorticks_off(); a2.set_xlabel('완성 100g 당 재료비 (원, 로그 눈금)'); a2.set_ylabel('100g 당 단백질 (g)')
    a2.set_title('재료비와 단백질로 본 메뉴 지도 (왼쪽 위일수록 가성비 ↑)', pad=12); a2.legend(loc='upper left')
    note(a2, '메뉴 하나 = 점 하나 · 점선: 1,000원으로 얻는 단백질이 같은 선 · 속이 빈 점: 레시피마다 재료비가 3배 이상 차이')
    save(fig, '6b_메뉴지도.png', '6-1', '재료비와 단백질로 본 메뉴 지도',
         f'메뉴 {len(v)}개 · 레시피마다 차이가 큰 메뉴 {int(v.mixed.sum())}개 (속 빈 점)')

    # 그림 3 · 요리 종류로 보면 (표)
    sv = ok[ok.servings.between(1, 10)]
    v['won_serving'] = (sv.cost / sv.servings).groupby(sv.menu_id).median()
    dt = v.groupby('dish_type').agg(menus=('name', 'size'), won_100g=('won_100g', 'median'), prot_100g=('prot_100g', 'median'),
                                    won_20g=('won_20g', 'median'), won_serving=('won_serving', 'median')).sort_values('won_20g')
    head = ['종류', '메뉴', '100g 재료비', '100g 단백질', '단백질 20g 재료비', '1인분 재료비']
    cells = [[k, f'{r.menus:.0f}개', f'{r.won_100g:,.0f}원', f'{r.prot_100g:.1f}g', f'{r.won_20g:,.0f}원',
              f'{r.won_serving:,.0f}원' if pd.notna(r.won_serving) else '-'] for k, r in dt.iterrows()]
    fig, a3 = plt.subplots(figsize=(12, 0.9 + 0.46 * (len(cells) + 1))); a3.axis('off')
    tb = a3.table(cellText=cells, colLabels=head, loc='upper center', cellLoc='right', colLoc='right', bbox=[0, 0, 1, 1])
    tb.auto_set_font_size(False); tb.set_fontsize(11.5)
    for (rr, cc), cell in tb.get_celld().items():
        cell.set_edgecolor(GRID); cell.set_linewidth(0.8)
        if cc == 0: cell.set_text_props(ha='left'); cell._loc = 'left'
        if rr == 0: cell.set_text_props(weight='bold', color=INK2); cell.set_facecolor(SURF)
        elif cc == 4: cell.set_text_props(weight='bold', color=INK)
    a3.set_title('요리 종류로 보면 — 단백질 20g 재료비 싼 순 (메뉴 값의 중앙값 · 디저트·음료 뺌)', pad=12, loc='left')
    cheap, dear = dt.index[0], dt.index[-1]
    save(fig, '6c_요리종류.png', '6-2', '요리 종류별 재료비 · 단백질',
         f'단백질 20g 재료비 가장 싼 종류: {cheap} {dt.won_20g.iloc[0]:,.0f}원 · 가장 비싼 종류: {dear} {dt.won_20g.iloc[-1]:,.0f}원 · 디저트·음료는 버터 · 설탕이 양념으로 빠져 뺌')

    # 그림 4 · 가성비 × 건강 — 단백질이 싼 메뉴가 칼로리 대비 단백질도 많은가
    v['kcal_100g'] = v.kcal_serving / v.serving_g * 100
    v['p_kcal'] = v.prot_100g / v.kcal_100g * 100                     # 100kcal 당 단백질 g (단백질 밀도)
    w = v[np.isfinite(v.p_kcal) & (v.kcal_100g > 0)].copy()
    mc, mp = w.won_20g.median(), w.p_kcal.median()
    sus = w.name.isin(SUSPECT); best = (w.won_20g <= mc) & (w.p_kcal >= mp) & ~sus; rest = ~best & ~sus
    rho = w.won_20g.rank().corr(w.p_kcal.rank())                       # 순위 상관 (Spearman)
    fig, a4 = plt.subplots(figsize=(12, 7.6)); a4.set_xscale('log')
    a4.scatter(w[rest].won_20g, w[rest].p_kcal, s=34, color=MUTED, alpha=0.8, edgecolor=SURF, linewidth=0.8, label='나머지')
    a4.scatter(w[best].won_20g, w[best].p_kcal, s=38, color=S[0], edgecolor=SURF, linewidth=0.8, label=f'싸고 단백질 밀도도 높음 ({int(best.sum())}개)')
    a4.scatter(w[sus].won_20g, w[sus].p_kcal, s=46, color=S[1], edgecolor=SURF, linewidth=0.8, label='영양값 확인 필요')
    a4.axvline(mc, ls='--', color=INK2, lw=0.9); a4.axhline(mp, ls='--', color=INK2, lw=0.9)
    a4.text(mc, w.p_kcal.max() * 1.06, f' 중앙값 {mc:,.0f}원', color=INK2, fontsize=10, va='top')
    a4.text(w.won_20g.max() * 1.1, mp, f'중앙값 {mp:.1f}g ', color=INK2, fontsize=10, ha='right', va='bottom')
    for _, rr in w[w.name.isin(LABEL4)].iterrows():
        dx, dy = LABEL4[rr['name']]
        a4.annotate(rr['name'], (rr.won_20g, rr.p_kcal), xytext=(dx, dy), textcoords='offset points', fontsize=10, color=INK, ha='left' if dx > 0 else 'right')
    a4.set_xlim(300, w.won_20g.max() * 1.1); a4.set_ylim(0, w.p_kcal.max() * 1.08)
    a4.set_xticks([500, 1000, 2000, 5000, 10000], ['500', '1,000', '2,000', '5,000', '10,000']); a4.minorticks_off()
    a4.set_xlabel('단백질 20g 재료비 (원, 로그 눈금 · 왼쪽일수록 쌈)'); a4.set_ylabel('100kcal 당 단백질 (g)')
    a4.set_title('가성비 × 건강 — 단백질이 싼 메뉴는 칼로리 대비 단백질도 많은 편이에요', pad=12); a4.legend(loc='upper right')
    note(a4, f'점선: 두 값의 중앙값 · 왼쪽 위 = 싸면서 담백한 단백질 · 순위 상관 {rho:.2f} · 주황: 식약처 메뉴 영양값이 레시피와 안 맞아 보이는 메뉴')
    save(fig, '6d_가성비_건강.png', '6-3', '가성비 × 건강 (단백질 밀도)',
         f'싸고 단백질 밀도도 높은 메뉴 {int(best.sum())}개 · 단백질 20g 재료비와 100kcal 당 단백질의 순위 상관 {rho:.2f}')

    # 그림 5 · 레시피에 따라 달라지는 단백질 20g 재료비 — 상위 20개 메뉴의 레시피별 범위 (하위 25% ~ 상위 25%)
    u = v[~v.name.isin(SUSPECT)].copy()
    u['lo'] = u.q1 / u.prot_100g * 20; u['hi'] = u.q3 / u.prot_100g * 20
    t5 = u.sort_values('won_20g').head(20).iloc[::-1]
    same = len(set(u.nsmallest(10, 'lo').name) & set(u.nsmallest(10, 'hi').name))
    fig, a5 = plt.subplots(figsize=(11, 8.4)); a5.set_xscale('log')
    for yy, (_, rr) in enumerate(t5.iterrows()):
        col = S[1] if rr.mixed else S[0]
        a5.plot([rr.lo, rr.hi], [yy, yy], color=col, lw=5, alpha=0.4, solid_capstyle='round')
        a5.scatter(rr.won_20g, yy, s=44, color=col, edgecolor=SURF, linewidth=1, zorder=3)
        a5.text(rr.hi * 1.06, yy, f'{rr.won_20g:,.0f}원', va='center', fontsize=10, color=INK2)
    a5.set_yticks(range(len(t5)), t5.name); a5.grid(axis='y', visible=False)
    a5.set_xlim(t5.lo.min() * 0.85, t5.hi.max() * 1.6)
    a5.set_xticks([200, 500, 1000, 2000], ['200', '500', '1,000', '2,000']); a5.minorticks_off()
    a5.set_xlabel('단백질 20g 재료비 (원, 로그 눈금)')
    a5.scatter([], [], color=S[0], label='메뉴 값 (레시피 중앙값)'); a5.scatter([], [], color=S[1], label='레시피마다 차이 큼 (위 25% ÷ 아래 25% ≥ 3)')
    a5.legend(loc='upper right')
    a5.set_title('레시피에 따라 달라지는 단백질 20g 재료비 — 상위 20개', pad=12)
    note(a5, f'점: 메뉴 값 · 막대: 레시피 하위 25% ~ 상위 25% · 싼 레시피 기준 상위 10개와 비싼 레시피 기준 상위 10개 중 {same}개가 같음 · 영양값 확인 필요 메뉴({", ".join(SUSPECT)}) 뺌')
    save(fig, '6e_순위범위.png', '6-4', '레시피에 따라 달라지는 단백질 20g 재료비',
         f'상위 10개가 레시피 기준을 바꿔도 {same}개 유지 → 순위는 "대략 이 무리가 싸다" 로 읽기')

    # 그림 6 · 하루 단백질 60g 을 한 메뉴로 채우면 재료비는?
    d6 = u[u.name.isin(DAY)].set_index('name').won_20g * 3
    d6.loc['전체 중앙값 메뉴'] = v.won_20g.median() * 3
    d6 = d6.sort_values(ascending=False)
    fig, a6 = plt.subplots(figsize=(11, 6.4))
    a6.barh(d6.index, d6.values, color=[MUTED if k == '전체 중앙값 메뉴' else S[0] for k in d6.index], height=0.62)
    for yy, val in enumerate(d6.values): a6.text(val, yy, f'  {val:,.0f}원', va='center', fontsize=11, color=INK2)
    a6.set_xlim(0, d6.max() * 1.18); a6.grid(axis='y', visible=False)
    a6.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:,.0f}'))
    a6.set_xlabel('하루 단백질 60g 재료비 (원 = 단백질 20g 재료비 × 3)')
    a6.set_title('하루 단백질 60g 을 한 메뉴로 채우면 재료비는?', pad=12)
    note(a6, f'성인 하루 단백질을 60g 정도로 잡음 · 회색: 메뉴 {len(v)}개 중앙값 · 닭 100g 재료비가 돼지의 약 1/3, 소의 약 1/9')
    top6 = d6.idxmin()
    save(fig, '6f_하루단백질.png', '6-5', '하루 단백질 60g 재료비',
         f'{top6} {d6.min():,.0f}원 · 중앙값 메뉴 {d6["전체 중앙값 메뉴"]:,.0f}원 · 삼겹살 {d6.get("삼겹살", float("nan")):,.0f}원')


if __name__ == '__main__':
    chart6()
