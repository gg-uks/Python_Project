from common import *
import pandas as pd
import matplotlib.pyplot as plt
import math


def chart4():

    # 1. DB에서 맛 종류, 재료 이름, 레시피 개수 가져오기
    # g   : 맛 종류
    # ing : 재료 이름
    # n   : 해당 맛 레시피 중 이 재료가 들어간 레시피 개수
    # tot : 해당 맛의 전체 레시피 개수

    d = q("""
        SELECT
            t.taste_group AS g,
            i.name AS ing,
            COUNT(DISTINCT rt.recipe_id) AS n,
            (
                SELECT COUNT(DISTINCT rt2.recipe_id)
                FROM omm_recipe_tastes rt2
                JOIN omm_taste_words t2 USING (taste_id)
                WHERE t2.taste_group = t.taste_group
            ) AS tot
        FROM omm_recipe_tastes rt
        JOIN omm_taste_words t USING (taste_id)
        JOIN omm_recipe_ingredients ri USING (recipe_id)
        JOIN omm_ingredients i
            ON i.ingredient_id = ri.ingredient_id
            AND NOT i.is_seasoning
        GROUP BY t.taste_group, i.name
    """)

    # 분석할 데이터가 없으면 종료
    if d.empty:
        return empty(
            '4_맛표현_재료.png', 4,
            '맛 표현별 주요 재료',
            '분석 데이터 부족'
        )

    # 2. 전체 기준 값 가져오기 
    # 한 레시피가 여러 맛에 겹쳐 있어서 d를 합치면 중복으로 세어짐
    # → 원본 테이블에서 레시피를 중복 없이 다시 센다
    # 맛 태그가 있는 레시피만 대상으로 해야 분자와 분모의 기준이 같아짐

    # n_ing : 맛 태그가 있는 전체 레시피 중 이 재료가 들어간 레시피 개수
    ing_all = q("""
        SELECT
            i.name AS ing,
            COUNT(DISTINCT ri.recipe_id) AS n_ing
        FROM omm_recipe_ingredients ri
        JOIN omm_ingredients i
            ON i.ingredient_id = ri.ingredient_id
            AND NOT i.is_seasoning
        WHERE ri.recipe_id IN (SELECT recipe_id FROM omm_recipe_tastes)
        GROUP BY i.name
    """)

    # N : 맛 태그가 있는 전체 레시피 개수
    N = q("""
        SELECT COUNT(DISTINCT recipe_id) AS n
        FROM omm_recipe_tastes
    """).iloc[0, 0]

    # 3. 숫자로 변환 후  계산
    d['n'] = pd.to_numeric(d['n'])
    d['tot'] = pd.to_numeric(d['tot'])
    ing_all['n_ing'] = pd.to_numeric(ing_all['n_ing'])
    N = float(N)

    d = d.merge(ing_all, on='ing')

    # 이 맛 안에서의 사용 비율 (예: 매운맛 100개 중 70개 → 70%)
    d['pct'] = d['n'] / d['tot'] * 100

    # 전체 레시피에서의 사용 비율
    d['pct_all'] = d['n_ing'] / N * 100

    # : 전체 평균보다 이 맛에서 몇 배 더 많이 쓰이는지
    # 1보다 크면 이 맛의 특징 재료, 1 근처면 어디에나 들어가는 재료
    # (다진마늘·양파처럼 모든 맛에 들어가는 재료는 1 근처로 내려감)
    d['lift'] = d['pct'] / d['pct_all']

    # 4. 너무 드문 재료 제외
    #  표본이 적은 재료를 과대평가하므로 최소 개수 기준을 둔다
    # 맛마다 레시피 수가 달라서(짠맛 약 1천 개, 매운맛 약 5천 개)
    # 고정값 대신 "그 맛 레시피의 2% 이상, 최소 20개"로 설정
    min_n = (d['tot'] * 0.02).clip(lower=20)
    d = d[d['n'] >= min_n]

    # DB에 있는 맛 종류 가져오기
    tastes = sorted(d['g'].unique())

    # 5. 맛 종류에 맞게 그래프 공간 생성
    # 가로로 2개씩 배치
    rows = math.ceil(len(tastes) / 2)

    fig, axs = plt.subplots(
        rows, 2,
        figsize=(12, rows * 4)
    )

    # 그래프를 순서대로 사용할 수 있도록 변경
    axs = axs.flatten()

    # 6. 맛 종류별로 그래프 그리기
    for idx, taste in enumerate(tastes):

        # 해당 맛의 데이터만 가져오기
        data = d[d['g'] == taste]

        # 주의: "재료 자체의 맛"이 아니라 "이 맛으로 묘사된 레시피에 자주 쓰이는 주재료"
        # (예: 떡볶이떡 자체는 안 맵지만 떡볶이가 매운 요리라서 매운맛에 나옴)
        # 맛을 직접 내는 양념(고추장, 식초 등)은 is_seasoning으로 제외된 상태
        top5 = data.sort_values(
            'lift', ascending=False
        ).head(5)

        # 가로 막대그래프 생성
        bars = axs[idx].barh(
            top5['ing'],
            top5['lift'],
            color=S[idx % len(S)]
        )

        # 가장 특징적인 재료를 위에 표시
        axs[idx].invert_yaxis()

        # 그래프 제목 설정
        axs[idx].set_title(f'{taste} 요리의 주재료 TOP 5')

        # 막대 옆에 "몇 배 (이 맛 안에서 사용 비율)" 표시
        labels = [
            f'{l:.1f}배 ({p:.1f}%)'
            for l, p in zip(top5['lift'], top5['pct'])
        ]
        axs[idx].bar_label(
            bars,
            labels=labels,
            padding=3
        )

        axs[idx].axvline(1, color='gray', linestyle='--', linewidth=1)

        # 가로축 범위와 이름 설정 (라벨이 잘리지 않도록 여유 확보)
        axs[idx].set_xlim(0, top5['lift'].max() * 1.45)
        axs[idx].set_xlabel('전체 평균 대비 사용 배수 (lift)')

    # 사용하지 않는 그래프 공간 숨기기
    for idx in range(len(tastes), len(axs)):
        axs[idx].axis('off')

    # 그래프 전체 제목 설정
    fig.suptitle(
        '맛 표현별 레시피에 자주 쓰이는 주재료 TOP 5 (전체 평균 대비 사용 배수)',
        fontsize=18
    )

    # 그래프 간격 정리
    plt.tight_layout()

    # 7. 완성된 그래프 저장
    save(
        fig,
        '4_맛표현_재료.png',
        4,
        '맛 표현별 주재료',
        '각 맛으로 묘사된 레시피에 전체 평균보다 많이 쓰이는 주재료 (양념 제외)'
    )


if __name__ == '__main__':
    chart4()
