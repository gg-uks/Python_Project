"""⑤ 트렌드 키워드 — YouTube Data API 로 본 최근 레시피 트렌드 (최근 30일에 늘어난 메뉴)
담당: 3팀 (⑤⑥) · 이 파일만 고치면 돼요.
  - 노트북 notebooks/3팀_⑤⑥.ipynb 에서 고치고 바로 실행해 볼 수 있어요.
  - 서버는 매일 18:30 charts_v4.py 가 이 파일의 chart5() 을 불러 그림을 다시 그려요.
  - 관리자 화면 › 데이터 분석 탭의 '차트 그리기' 코드 칸에 이 파일 내용이 그대로 보여요.

방법 (11-27 3팀 기준으로 바꿈)
  - 표본: 가장 최근 수집일에 본 영상 = 검색어 24개 × 기간 2개(최근 30일 / 그 전 150일) × 조회수 상위 100개
  - 메뉴: 제목에서 찾은 메뉴만 (MATCH_TITLE) · 검색어로 걸린 것(MATCH_SEARCH)은 뺌
  - 비교: 두 기간 모두 상위 100개씩이라 영상 '개수'를 ÷5 하면 부풀려짐 → '표본 안 비중' 으로 비교
      비중 배수 = (최근 비중) / (이전 비중) (+0.5 보정)
      상승도 z = 로그 오즈비 / 표준오차 (사전값 0.5) → 작은 숫자 우연을 거름. 최근 영상 5개 이상만
  - 트렌드 묶음: 같은 유행을 이름만 다르게 부르는 메뉴는 하나로 셈 (메뉴 사전은 그대로)
  - 그림 7장 (번호 5 · 5-1 ~ 5-6 · claude.ai ⑤ 보고서 순서):
      5_트렌드 늘어난 메뉴 · 5b_줄어든메뉴 · 5c_요리종류 · 5d_주별 (계절 · 기념일)
      · 5e_레시피추이 (만개 월별 새 레시피) · 5f_영상종류 (만들기 · 먹방 · 신메뉴) · 5g_새말 (표)
    (첫 파일 이름은 웹 '데이터 분석' 화면이 이 이름으로 찾아서 그대로 둠)
  - 11-29 3팀: '찹쌀떡·모찌 안을 보면'(5_트렌드_순위, 맛 · 이름) 그림은 끔 — 11-28 수집분에서 찹쌀떡·모찌가 늘어난 메뉴 상위에서 빠짐.
      코드는 남겨 둠 (SHOW_FOCUS = True 로 다시 켬). 모찌는 5d_주별 그림에 '짧게 지나간 유행' 으로 남김
  - 보고서에서 뺀 것: 요약 숫자 칸 · '수집기 증가 배수가 부풀려짐' (수집기가 고쳐져서 지금은 차이가 작음)
  - 한계: DB 에 채널 정보가 비어 있어 '채널 3곳 이상' 조건은 못 걸었음 (수집 CSV 기준 결과와 상위 15개 중 14개 같음)
"""
from common import *
import re

# 트렌드 묶음 · 맛 나누기 (여기만 고치면 묶음이 바뀌어요)
GROUPS = {'찹쌀떡·모찌': ['찹쌀떡', '모찌', '과일찹쌀떡', '모찌케이크', '찹쌀초콜릿'],
          '김장김치·김치': ['김장김치', '배추김치', '총각김치', '동치미', '깍두기', '석박지', '갓김치', '파김치', '백김치']}   # 김장 때 담그는 김치 (김치찌개 · 김치찜 같은 요리는 뺌)
# API 와 같은 규칙: /opt/pipeline/api/app/routers/trends.py 의 YT_GROUPS · 바꿀 때는 두 곳 같이
FLAVORS = {'초코': r'초코|초콜|고디바|쇼콜라|두바이|카카오',
           '과일': r'과일|딸기|샤인|머스캣|귤|망고|포도|복숭아|블루베리|키위|무화과|홍시|곶감|밤찹쌀'}
FOCUS = '찹쌀떡·모찌'          # '안을 보면' 그림에서 나눠 볼 묶음
SHOW_FOCUS = False            # 11-29: 찹쌀떡·모찌가 늘어난 메뉴 상위에서 빠져 끔 (True 로 두면 다시 그림, 번호는 아래 save 에서 맞출 것)
TOP = 12                      # 첫 번째 그림 메뉴 수
WEEKLY = ['김장김치·김치', '찹쌀떡·모찌', '빼빼로', '마라탕', '보쌈']               # 그림 5 주별 영상 수
RECIPE = ['김장김치·김치', '보쌈', '빼빼로', '마라탕', '츄러스', '찹쌀떡·모찌']      # 그림 6 월별 새 레시피 수
INTENT = {'레시피': '만들기', '요즘 유행 레시피': '만들기', '유행 음식 만들기': '만들기', 'SNS 유행 레시피': '만들기', '요즘 인기 반찬': '만들기',
          '저녁 메뉴 추천': '만들기', '버거 신메뉴': '신메뉴', '치킨 신메뉴': '신메뉴', '카페 신메뉴': '신메뉴', '프랜차이즈 신메뉴': '신메뉴', '신메뉴 먹방': '신메뉴'}
INTENTS = ['만들기', '먹방', '신메뉴']                                           # 그림 7 (검색어 → 영상 종류)
intent = lambda kw: INTENT.get(kw, '먹방' if '먹방' in kw else '일반')
NEW_SKIP = {'길거리음식', '분식', '오늘뭐먹지', '남대문시장', '협찬', '스카프아저씨'}   # 그림 8 새 말에서 뺄 말 (장소 · 인물 · 일반어) — 보고 더하면 돼요


def lift(cnt, N):
    """메뉴별 (최근, 이전) 영상 수 → 비중 배수 · 상승도 z"""
    a, A = 0.5, 0.5 * len(cnt)
    lo = lambda y, n: math.log((y + a) / (n + A - y - a))
    t = cnt.copy()
    t['share_x'] = ((t['최근'] + .5) / N['최근']) / ((t['이전'] + .5) / N['이전'])
    t['z'] = [(lo(r, N['최근']) - lo(b, N['이전'])) / math.sqrt(1 / (r + a) + 1 / (b + a)) for r, b in zip(t['최근'], t['이전'])]
    return t


def dumbbell(ax, t, left, right, fmt_r, xlabel):
    """아령: 이전(회색) → 최근(파랑), 오른쪽 끝에 배수"""
    t = t.iloc[::-1]
    y = np.arange(len(t))
    ax.hlines(y, t[[left, right]].min(axis=1), t[[left, right]].max(axis=1), color=GRID, lw=3, zorder=1)
    ax.scatter(t[left], y, s=70, color=MUTED, zorder=2, label='이전 150일', edgecolor=SURF, linewidth=1.5)
    ax.scatter(t[right], y, s=70, color=S[0], zorder=3, label='최근 30일', edgecolor=SURF, linewidth=1.5)
    ax.set_yticks(y, t.index); ax.grid(axis='y', visible=False); ax.set_xlabel(xlabel)
    xmax = float(t[[left, right]].max().max()); ax.set_xlim(0, xmax * 1.22)
    for yy, (_, r) in zip(y, t.iterrows()):
        ax.text(xmax * 1.04, yy, fmt_r(r), va='center', color=INK2, fontsize=11)


def legend(ax):
    """범례는 제목 아래 · 그림 위 (점과 안 겹치게)"""
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2, handletextpad=0.3, columnspacing=1.2)


def chart5():
    # [1단계] DB에서 데이터 불러오기 — 가장 최근 수집일에 본 영상 + 제목에서 찾은 메뉴
    v = q("""WITH last AS (SELECT max(date(collected_at AT TIME ZONE 'Asia/Seoul')) d FROM omm_youtube_videos)
             SELECT v.video_id, v.title, v.published_at, v.view_count, v.collected_at
             FROM omm_youtube_videos v, last WHERE date(v.collected_at AT TIME ZONE 'Asia/Seoul') = last.d""")
    if v.empty: return empty('5_트렌드.png', 5, '최근 30일에 늘어난 메뉴', 'YouTube 수집 후 다시 실행')
    k = q("""SELECT vk.video_id, m.name AS menu, m.dish_type, m.recipe_count
             FROM omm_youtube_video_keywords vk JOIN omm_trend_keywords k USING (keyword_id) JOIN omm_menus m ON m.menu_id = k.menu_id
             WHERE vk.matched_by = 'MATCH_TITLE' AND k.kind = 'KWKIND_MENU'""")

    # [2단계] pandas 로 가공
    run = pd.Timestamp(v.collected_at.max()).tz_convert('Asia/Seoul').normalize()
    ref = run + pd.Timedelta(hours=9)                                   # 수집 날 09시 기준 (CSV 기간과 맞춤)
    v['period'] = np.where((ref - v.published_at).dt.total_seconds() / 86400 <= 30, '최근', '이전')
    N = v.period.value_counts().to_dict()
    of = {m: g for g, ms in GROUPS.items() for m in ms}
    rec = k.drop_duplicates('menu').set_index('menu').recipe_count
    dish = k.drop_duplicates('menu').set_index('menu').dish_type
    for g, ms in GROUPS.items():
        rec[g] = int(sum(rec.get(m, 0) or 0 for m in ms)); dish[g] = dish.get(ms[0])
    k_raw = k.copy()                                                    # 묶기 전 이름 (그림 2 이름별)
    k['menu'] = k.menu.map(lambda m: of.get(m, m))
    x = v.merge(k[['video_id', 'menu']], on='video_id').drop_duplicates(['video_id', 'menu'])   # 영상 1개는 메뉴마다 1번
    cnt = x.groupby(['menu', 'period']).video_id.nunique().unstack(fill_value=0).reindex(columns=['최근', '이전'], fill_value=0)
    t = lift(cnt, N)
    up = t[t['최근'] >= 5].sort_values('z', ascending=False).head(TOP)
    day = f'{run:%Y-%m-%d}'

    # [3단계] 그림 1 — 최근 30일에 늘어난 메뉴
    fig, ax = plt.subplots(figsize=(11, 0.9 + len(up) * 0.5))
    dumbbell(ax, up, '이전', '최근', lambda r: f"×{r.share_x:.1f}   레시피 {int(rec.get(r.name, 0) or 0)}", '영상 수 (두 기간 표본 크기가 같아 그대로 비교)')
    ax.set_title(f'⑤ 최근 30일에 늘어난 메뉴 — 유튜브 인기 영상 {len(v):,}개 ({day} 수집)', pad=30); legend(ax)
    note(ax, '상승도 z 순 · 최근 영상 5개 이상 · 오른쪽: 비중 배수 · 우리 레시피 수 · 묶음: ' + ' / '.join(f'{g} = {len(ms)}개 메뉴' for g, ms in GROUPS.items()))
    save(fig, '5_트렌드.png', 5, '최근 30일에 늘어난 메뉴',
         f"1위 {up.index[0]} (최근 {int(up.iloc[0]['최근'])}개 · 이전 {int(up.iloc[0]['이전'])}개 · 비중 ×{up.iloc[0].share_x:.1f}) · 표본 안 비중으로 비교")

    # (꺼 둠) 찹쌀떡·모찌 안: 맛으로 · 이름으로 — SHOW_FOCUS
    gv = x[x.menu == FOCUS].drop_duplicates('video_id').copy()
    if SHOW_FOCUS and len(gv):
        gv['fl'] = gv.title.map(lambda s: [f for f, p in FLAVORS.items() if re.search(p, s)] or ['기본·기타'])
        fl = gv.explode('fl').groupby(['fl', 'period']).video_id.nunique().unstack(fill_value=0).reindex(columns=['최근', '이전'], fill_value=0)
        fl = lift(fl, N).sort_values('최근', ascending=False)
        xr = v.merge(k_raw[k_raw.menu.isin(GROUPS[FOCUS])][['video_id', 'menu']], on='video_id').drop_duplicates(['video_id', 'menu'])
        nm = xr.groupby(['menu', 'period']).video_id.nunique().unstack(fill_value=0).reindex(columns=['최근', '이전'], fill_value=0)
        nm = lift(nm, N).sort_values('최근', ascending=False)
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 1.6 + max(len(fl), len(nm)) * 0.55))
        fig.suptitle(f'{FOCUS} 안을 보면', x=0.01, y=1.16, ha='left', fontsize=17, fontweight='bold', color=INK)
        dumbbell(a1, fl, '이전', '최근', lambda r: f'×{r.share_x:.1f}', '영상 수')
        a1.set_title('맛으로 나누면', pad=30); legend(a1)
        note(a1, '제목 단어로 나눔 · 초코와 과일이 둘 다 있으면 양쪽에')
        dumbbell(a2, nm, '이전', '최근', lambda r: f'×{r.share_x:.1f}', '영상 수')
        a2.set_title('이름으로 나누면', pad=30); legend(a2)
        note(a2, '한 영상에 이름이 여러 개면 각 이름에 한 번씩')
        top_f = fl.share_x.idxmax()
        save(fig, '5_트렌드_순위.png', '5-1', f'{FOCUS} 안을 보면',
             f'{" · ".join(GROUPS[FOCUS])} → 한 유행으로 묶음 · 가장 많이 늘어난 맛: {top_f} (×{fl.share_x.max():.1f}) · 가장 많이 쓴 이름: {nm.index[0]} (최근 {int(nm.iloc[0]["최근"])}개)')

    # 그림 3 — 줄어든 메뉴 (이전엔 많았는데 최근 비중이 준 메뉴)
    cool = t[t['이전'] >= 8].sort_values('z').head(8)
    if len(cool):
        fig, ax = plt.subplots(figsize=(11, 0.9 + len(cool) * 0.5))
        dumbbell(ax, cool, '이전', '최근', lambda r: f'×{r.share_x:.1f}', '영상 수 (두 기간 표본 크기가 같아 그대로 비교)')
        ax.set_title('줄어든 메뉴 — 이전 150일엔 많았는데 최근 30일에 비중이 준 메뉴', pad=30); legend(ax)
        note(ax, '이전 영상 8개 이상 · 상승도 z 낮은 순 · 오른쪽: 비중 배수 (1보다 작으면 줄어듦)')
        c0 = cool.iloc[0]
        save(fig, '5b_줄어든메뉴.png', '5-1', '줄어든 메뉴',
             f'가장 많이 준 메뉴: {cool.index[0]} (이전 {int(c0["이전"])}개 → 최근 {int(c0["최근"])}개 · 비중 ×{c0.share_x:.1f})')

    # 그림 4 — 요리 종류별 영상 비중
    x['dish'] = x.menu.map(dish)
    dt = x.dropna(subset=['dish']).drop_duplicates(['video_id', 'dish']).groupby(['dish', 'period']).video_id.nunique().unstack(fill_value=0)
    dt = dt.reindex(columns=['최근', '이전'], fill_value=0)
    dt['최근%'] = dt['최근'] / N['최근'] * 100; dt['이전%'] = dt['이전'] / N['이전'] * 100
    dt['배수'] = dt['최근%'] / dt['이전%'].replace(0, np.nan)
    dt = dt.sort_values('배수', ascending=False)
    fig, ax = plt.subplots(figsize=(11, 0.9 + len(dt) * 0.5))
    dumbbell(ax, dt, '이전%', '최근%', lambda r: f'×{r["배수"]:.1f}', '그 종류 메뉴가 나온 영상 비중 (%)')
    ax.set_title(f'요리 종류로 보면 — {dt.index[0]}{"이" if (ord(dt.index[0][-1]) - 0xAC00) % 28 else "가"} 가장 크게 늘었어요', pad=30); legend(ax)
    note(ax, '기간 전체 영상 중 비중 · 한 영상에 같은 종류가 여러 번 나와도 1번 · 위에서부터 많이 늘어난 순')
    save(fig, '5c_요리종류.png', '5-2', '요리 종류별 영상 비중',
         f'가장 많이 늘어난 종류: {dt.index[0]} (×{dt["배수"].iloc[0]:.1f}) · 가장 많이 준 종류: {dt.index[-1]} (×{dt["배수"].iloc[-1]:.1f})')

    # 그림 5 — 계절 · 기념일: 최근 8주 올린 주별 영상 수
    x['week'] = x.published_at.dt.tz_convert('Asia/Seoul').dt.tz_localize(None).dt.to_period('W-SUN').dt.start_time
    weeks = pd.date_range(end=(ref.tz_localize(None) - pd.Timedelta(days=ref.weekday())).normalize(), periods=8, freq='7D')
    wk = x[x.menu.isin(WEEKLY)].drop_duplicates(['video_id', 'menu']).groupby(['menu', 'week']).video_id.nunique()
    fig, axs = plt.subplots(1, len(WEEKLY), figsize=(16, 4.0), sharey=True)
    peaks = []
    for ax, m in zip(np.atleast_1d(axs), WEEKLY):
        s = [int(wk.get((m, w), 0)) for w in weeks]; hi = int(np.argmax(s))
        ax.bar(range(len(weeks)), s, color=[S[0] if (i == hi and s[hi]) else MUTED for i in range(len(weeks))], width=0.65)
        for i, n in enumerate(s):
            if n: ax.text(i, n, f'{n}', ha='center', va='bottom', color=INK2, fontsize=10)
        ax.set_xticks(range(0, len(weeks), 2), [f'{d.month}/{d.day}' for d in weeks][::2]); ax.grid(axis='x', visible=False)
        ax.set_title(m, fontsize=13, loc='left')
        if s[hi]: peaks.append(f'{m} {weeks[hi].month}/{weeks[hi].day} 주')
    fig.suptitle('계절과 기념일이 트렌드를 만들어요 — 최근 8주, 올린 주별 영상 수 (주 시작일)', x=0.01, ha='left', fontsize=15, fontweight='bold', color=INK)
    fig.tight_layout()
    save(fig, '5d_주별.png', '5-3', '주별 영상 수 (계절 · 기념일)', '가장 많은 주: ' + ' · '.join(peaks) + ' · 마지막 주는 수집일까지만')

    # 그림 6 — 유튜브 트렌드가 집밥 레시피로도 이어질까 (만개의레시피 월별 새 레시피 수)
    mm = q("""SELECT m.name, i.ym, i.new_recipe_cnt FROM omm_menu_interest_monthly i JOIN omm_menus m USING (menu_id)
              WHERE i.ym >= (SELECT max(ym) FROM omm_menu_interest_monthly) - interval '5 months'""")
    if not mm.empty:
        mm['name'] = mm.name.map(lambda m: of.get(m, m)); mm['ym'] = pd.to_datetime(mm.ym)
        p = mm[mm.name.isin(RECIPE)].groupby(['name', 'ym']).new_recipe_cnt.sum()
        yms = sorted(mm.ym.unique())
        nc = 3; nr = math.ceil(len(RECIPE) / nc)
        fig, axs = plt.subplots(nr, nc, figsize=(15, 3.4 * nr), squeeze=False)
        for kk, ax in enumerate(axs.flat):
            if kk >= len(RECIPE): ax.axis('off'); continue
            m = RECIPE[kk]; s = [int(p.get((m, y), 0)) for y in yms]
            ax.bar(range(len(yms)), s, color=[S[0] if i == len(yms) - 1 else MUTED for i in range(len(yms))], width=0.65)
            for i, n in enumerate(s): ax.text(i, n, f'{n}', ha='center', va='bottom', color=INK2, fontsize=10)
            ax.set_xticks(range(len(yms)), [f'{pd.Timestamp(y).month}월' for y in yms]); ax.grid(axis='x', visible=False)
            ax.set_ylim(0, max(max(s), 1) * 1.25); ax.set_title(m, fontsize=13, loc='left')
            ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        last = pd.Timestamp(yms[-1])
        fig.suptitle(f'유튜브 트렌드가 집밥 레시피로도 이어질까 — 만개의레시피 월별 새 레시피 수 ({last:%Y-%m} 은 수집일까지)', x=0.01, ha='left', fontsize=15, fontweight='bold', color=INK)
        fig.tight_layout()
        save(fig, '5e_레시피추이.png', '5-4', '월별 새 레시피 수',
             f'{last.month}월 새 레시피: ' + ' · '.join(f'{m} {int(p.get((m, yms[-1]), 0))}개' for m in RECIPE) + ' · 묶음 메뉴는 합계')

    # 그림 7 — 만들기 · 먹방 · 신메뉴 영상은 다른 메뉴를 봐요 (검색어로 영상 종류를 나눔)
    qk = q("""SELECT vk.video_id, k.keyword FROM omm_youtube_video_keywords vk JOIN omm_trend_keywords k USING (keyword_id)
              WHERE vk.matched_by = 'MATCH_SEARCH' AND k.kind = 'KWKIND_QUERY'""")
    if not qk.empty:
        qk['intent'] = qk.keyword.map(intent)
        xi = x[x.period == '최근'].merge(qk[['video_id', 'intent']].drop_duplicates(), on='video_id')
        fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
        tops = []
        for ax, it in zip(axs, INTENTS):
            d = xi[xi.intent == it]; s = d.groupby('menu').video_id.nunique().sort_values(ascending=False).head(6)
            if s.empty: ax.axis('off'); continue
            tops.append(f'{it} 1위 {s.index[0]}'); s = s.iloc[::-1]
            ax.barh(s.index, s.values, color=S[0], height=0.6)
            for yy, n in enumerate(s.values): ax.text(n, yy, f' {n}', va='center', color=INK2, fontsize=11)
            ax.set_xlim(0, s.max() * 1.25); ax.grid(axis='y', visible=False); ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
            ax.set_title(f'{it} 영상 ({d.video_id.nunique()}개)', fontsize=13, loc='left')
        fig.suptitle('만들기 · 먹방 · 신메뉴 영상은 다른 메뉴를 봐요 — 최근 30일 영상 수', x=0.01, ha='left', fontsize=15, fontweight='bold', color=INK)
        fig.tight_layout()
        save(fig, '5f_영상종류.png', '5-5', '만들기 · 먹방 · 신메뉴 영상의 메뉴', ' · '.join(tops) + ' · 영상 종류는 수집 검색어로 나눔')

    # 그림 8 — 메뉴 사전에 없는 새 말 (표 · 수집기 후보에서 장소 · 인물 · 일반어를 뺀 것 · 사람이 확인)
    nt = q("""SELECT food, recent_videos, before_videos, recent_channels, growth, example_title FROM omm_youtube_trend_foods
              WHERE run_date = (SELECT max(run_date) FROM omm_youtube_trend_foods) AND menu_id IS NULL
                AND recent_videos >= 4 AND recent_channels >= 3 ORDER BY growth DESC, recent_videos DESC""")
    nt = nt[~nt.food.isin(NEW_SKIP)].head(10)
    if len(nt):
        clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'[^ -~ -ɏᄀ-ᇿ　-〿㄰-㆏가-힣]', ' ', str(s or ''))).strip()
        cells = [[r.food, f'{r.recent_videos}', f'{r.before_videos}', f'{r.recent_channels}', (lambda e: e if len(e) <= 40 else e[:39] + '…')(clean(r.example_title))] for r in nt.itertuples()]
        fig, ax = plt.subplots(figsize=(14, 0.9 + 0.46 * (len(cells) + 1))); ax.axis('off')
        tb = ax.table(cellText=cells, colLabels=['새 말', '최근 30일', '이전 150일', '채널', '예시 제목'], loc='upper center',
                      cellLoc='left', colLoc='left', bbox=[0, 0, 1, 1], colWidths=[0.14, 0.09, 0.09, 0.07, 0.61])
        tb.auto_set_font_size(False); tb.set_fontsize(11.5)
        for (rr, cc), cell in tb.get_celld().items():
            cell.set_edgecolor(GRID); cell.set_linewidth(0.8)
            if cc in (1, 2, 3): cell.set_text_props(ha='right'); cell._loc = 'right'
            if rr == 0: cell.set_text_props(weight='bold', color=INK2); cell.set_facecolor(SURF)
            elif cc == 0: cell.set_text_props(weight='bold', color=INK)
        ax.set_title('메뉴 사전에 없는 새 말 — 늘어난 순 (사전에 넣을지 사람이 확인)', pad=12, loc='left')
        save(fig, '5g_새말.png', '5-6', '메뉴 사전에 없는 새 말',
             f'{" · ".join(nt.food.head(5))} · 수집기 후보 중 최근 4개 · 채널 3곳 이상 · 장소 · 인물 · 일반어는 NEW_SKIP 으로 뺌')


if __name__ == '__main__':
    chart5()
