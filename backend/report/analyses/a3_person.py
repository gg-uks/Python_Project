
from common import *
import pandas as pd
import matplotlib.pyplot as plt


def chart3():

    # 1. DB에서 사람 이름, 조회수, 별점, 후기 수 가져오기
    d = q("""
        SELECT
            rm.person_name AS nm,
            r.view_count AS v,
            r.avg_rating AS r,
            r.review_count AS rc
        FROM omm_recipes r
        JOIN omm_recipe_metrics rm USING (recipe_id)
        WHERE r.view_count > 0
    """)

    # 2. 계산할 수 있도록 데이터를 숫자로 변환
    d['v'] = pd.to_numeric(d['v'], errors='coerce')
    d['r'] = pd.to_numeric(d['r'], errors='coerce')
    d['rc'] = pd.to_numeric(d['rc'], errors='coerce')

    # 비어 있는 이름과 불필요한 공백 정리
    d['nm'] = d['nm'].astype('string').fillna('').str.strip()

    # 조회수가 0보다 큰 데이터만 사용
    d = d[d['v'] > 0].copy()

    # 이름이 있는 레시피와 없는 레시피로 분리
    yes = d[d['nm'] != '']
    no = d[d['nm'] == '']

    # 비교할 데이터가 없으면 종료
    if yes.empty or no.empty:
        return empty(
            '3_사람이름.png', 3,
            '사람 이름 vs 조회수 · 별점',
            '분석 데이터 부족'
        )

    # 3. 전체 레시피 중 이름이 들어간 비율 계산
    name_pct = len(yes) / len(d) * 100

    # 이름 있음/없음 그룹의 평균 조회수 계산
    views = [
        no['v'].mean(),
        yes['v'].mean()
    ]

    # 후기가 있고 별점이 1~5점인 데이터만 사용
    # 후기가 없는 데이터 때문에 평균이 낮아지는 것을 방지
    no_rated = no[(no['rc'] > 0) & no['r'].between(1, 5)]
    yes_rated = yes[(yes['rc'] > 0) & yes['r'].between(1, 5)]

    # 이름 있음/없음 그룹의 평균 별점 계산
    ratings = [
        no_rated['r'].mean(),
        yes_rated['r'].mean()
    ]

    # 이름 없는 레시피보다 조회수가 몇 % 높거나 낮은지 계산
    growth = (views[1] - views[0]) / views[0] * 100

    # 두 그룹의 평균 별점 차이 계산
    rating_diff = ratings[1] - ratings[0]

    # 4. 같은 사람 이름끼리 묶어서 계산
    # size : 레시피 개수
    # mean : 평균 조회수
    person = yes.groupby('nm').agg(
        count=('v', 'size'),
        views=('v', 'mean')
    )

    # 이름이 많이 등장한 사람 TOP 5
    top_count = person.sort_values(
        'count', ascending=False
    ).head(5)

    # 레시피가 10개 이상인 사람만 조회수 비교
    # 레시피가 너무 적은 사람은 비교에서 제외
    top_views = person[person['count'] >= 10]

    # 평균 조회수가 높은 사람 TOP 5
    top_views = top_views.sort_values(
        'views', ascending=False
    ).head(5)

    # 5. 그래프를 가로 2개, 세로 2개로 생성
    fig, axs = plt.subplots(2, 2, figsize=(14, 10))

    labels = ['이름 없음', '이름 있음']
    colors = [S[0], S[1]]

    # ========================================
    # 그래프 1. 이름 포함 여부별 조회수 비교
    # ========================================

    bars = axs[0, 0].bar(labels, views, color=colors)

    axs[0, 0].bar_label(bars, fmt='%.0f회')
    axs[0, 0].set_title('이름 포함 여부별 조회수 비교')
    axs[0, 0].set_ylabel('평균 조회수')
    axs[0, 0].margins(y=0.2)

    # ========================================
    # 그래프 2. 이름 포함 여부별 별점 비교
    # ========================================

    bars = axs[0, 1].bar(
        labels,
        [r if pd.notna(r) else 0 for r in ratings],
        color=colors
    )

    axs[0, 1].bar_label(
        bars,
        labels=[
            f'{r:.2f}점' if pd.notna(r) else '후기 없음'
            for r in ratings
        ]
    )

    axs[0, 1].set_title('이름 포함 여부별 별점 비교')
    axs[0, 1].set_ylabel('평균 별점')
    axs[0, 1].set_ylim(0, 5.5)

    # ========================================
    # 그래프 3. 이름 등장 횟수 TOP 5
    # ========================================

    bars = axs[1, 0].barh(
        top_count.index,
        top_count['count'],
        color=S[1]
    )

    # 가장 많이 등장한 사람을 위쪽에 표시
    axs[1, 0].invert_yaxis()

    # 막대 옆에 레시피 개수 표시
    axs[1, 0].bar_label(bars, fmt='%.0f개', padding=3)

    axs[1, 0].set_title('이름 등장 횟수 TOP 5')
    axs[1, 0].set_xlabel('레시피 개수')
    axs[1, 0].margins(x=0.25)

    # ========================================
    # 그래프 4. 이름별 조회수 TOP 5
    # ========================================

    bars = axs[1, 1].barh(
        top_views.index,
        top_views['views'],
        color=S[1]
    )

    # 조회수가 높은 사람을 위쪽에 표시
    axs[1, 1].invert_yaxis()

    # 막대 옆에 조회수 표시
    axs[1, 1].bar_label(bars, fmt='%.0f회', padding=3)

    axs[1, 1].set_title('이름별 조회수 TOP 5')
    axs[1, 1].set_xlabel('평균 조회수 (레시피 10개 이상)')
    axs[1, 1].margins(x=0.25)

    # 비교할 사람이 없으면 안내 문구 표시
    if top_views.empty:
        axs[1, 1].text(
            0.5, 0.5,
            '비교할 데이터 부족',
            transform=axs[1, 1].transAxes,
            ha='center'
        )

    # 6. 전체 그래프 제목 설정
    fig.suptitle(
        '사람 이름 포함 여부에 따른 레시피 인기도 분석',
        fontsize=20
    )

    # 별점 차이를 계산할 수 없는 경우 안내
    rating_text = (
        f'{rating_diff:+.2f}점'
        if pd.notna(rating_diff)
        else '비교 불가'
    )

    # 그래프 아래에 전체 분석 결과 표시
    fig.text(
        0.5, 0.04,
        f'전체 레시피: {len(d):,}개  |  '
        f'이름 포함: {len(yes):,}개 ({name_pct:.1f}%)\n'
        f'평균 조회수 차이: {growth:+.1f}%  |  '
        f'평균 별점 차이: {rating_text}',
        ha='center',
        fontsize=13
    )

    # 그래프와 글자가 겹치지 않도록 간격 정리
    plt.tight_layout(rect=[0, 0.10, 1, 0.94])

    # 7. 분석 결과 출력
    print('전체 레시피:', len(d))
    print('이름 포함 레시피:', len(yes))
    print(f'이름 포함 비율: {name_pct:.1f}%')
    print(f'평균 조회수 차이: {growth:+.1f}%')
    print(f'평균 별점 차이: {rating_text}')

    print('\n[이름 등장 횟수 TOP 5]')
    print(top_count)

    print('\n[이름별 조회수 TOP 5]')
    print(top_views)

    # 8. 완성된 그래프 저장
    save(
        fig,
        '3_사람이름.png',
        3,
        '사람 이름 vs 조회수 · 별점',
        '이름 포함 여부와 사람 이름별 인기도 분석'
    )


if __name__ == '__main__':
    chart3()
