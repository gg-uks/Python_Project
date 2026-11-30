"""트렌드 · 분석."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Query

from ..common import code_suffix, ym_text
from ..db import Conn
from ..cache import cache_response

router = APIRouter(prefix="/api", tags=["Trend · Analysis"])

YM_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


def month_of(conn, table: str, ym: str | None) -> date | None:
    """'2026-11' → date(2026-11-01). 안 주면 그 테이블의 가장 최근 달 (table 은 코드에 적힌 이름만)"""
    if ym:
        return date(int(ym[:4]), int(ym[5:7]), 1)
    return conn.execute(f"SELECT max(ym) AS ym FROM {table}").fetchone()["ym"]


def trending_menu_rows(conn, ym: date | None, limit: int, min_cnt: int,
                       where: list[str] | None = None, params: list | None = None, fall: bool = False) -> list[dict]:
    """작년 같은 달 대비 관심도가 많이 오른 메뉴. where 는 대표 레시피(r · m) 기준 조건 (메인 취향 반영용)"""
    if ym is None:
        return []
    extra = "".join(f" AND {w}" for w in (where or []))
    return conn.execute(f"""
        SELECT mn.menu_id AS "menuId", mn.name, mn.dish_type AS "dishType", mn.rep_recipe_id AS "repRecipeId",
               mi.interest_index AS "interestIndex", mi.interest_cnt AS "interestCnt", mi.yoy_pct AS "yoyPct",
               mi.yt_video_cnt AS "ytVideoCnt", mi.yt_yoy_pct AS "ytYoyPct",
               mn.recipe_count AS "recipeCount", r.image_url AS "imageUrl", nu.kcal_serving AS kcal
        FROM omm_menu_interest_monthly mi
        JOIN omm_menus mn USING (menu_id)
        LEFT JOIN omm_recipes r ON r.recipe_id = mn.rep_recipe_id
        LEFT JOIN omm_recipe_metrics m ON m.recipe_id = mn.rep_recipe_id
        LEFT JOIN omm_menu_nutrition nu ON nu.menu_id = mn.menu_id
        WHERE mi.ym = %s AND mi.yoy_pct IS NOT NULL AND mi.interest_cnt >= %s {extra}
        ORDER BY mi.yoy_pct {"ASC" if fall else "DESC"}, mi.interest_cnt DESC
        LIMIT %s
    """, [ym, min_cnt, *(params or []), limit]).fetchall()


@router.get("/trends/menus", summary="뜨는 메뉴")
@cache_response("trend-menus")
def trending_menus(conn: Conn, ym: str | None = Query(None, pattern=YM_PATTERN), limit: int = Query(10, ge=1, le=50),
                   min_cnt: int = Query(5, alias="minCnt", ge=0, description="그 달 관심도(신규 레시피 + 후기) 최소. 작은 수의 % 급등 빼기"),
                   order: Literal["rise", "fall"] = Query("rise", description="rise = 뜨는 메뉴, fall = 지는 메뉴 (작년 같은 달 대비)")):
    month = month_of(conn, "omm_menu_interest_monthly", ym)
    return {"ym": ym_text(month), "items": trending_menu_rows(conn, month, limit, min_cnt, fall=order == "fall")}


@router.get("/trends/keywords", summary="뜨는 키워드")
@cache_response("trend-keywords")
def trending_keywords(conn: Conn, ym: str | None = Query(None, pattern=YM_PATTERN), limit: int = Query(10, ge=1, le=50)):
    month = month_of(conn, "omm_keyword_trend_monthly", ym)
    items = conn.execute("""
        SELECT k.keyword_id AS "keywordId", k.keyword, k.kind, k.menu_id AS "menuId", k.ingredient_id AS "ingredientId",
               t.yt_video_cnt AS "ytVideoCnt", t.yt_view_sum AS "ytViewSum", t.recipe_cnt AS "recipeCnt", t.yoy_pct AS "yoyPct"
        FROM omm_keyword_trend_monthly t JOIN omm_trend_keywords k USING (keyword_id)
        WHERE t.ym = %s AND t.yt_video_cnt > 0
        ORDER BY t.yoy_pct DESC NULLS LAST, t.yt_view_sum DESC
        LIMIT %s
    """, (month, limit)).fetchall()
    for row in items:
        row["kind"] = code_suffix(row["kind"])
    # 그 달에 올라온 영상 중 조회수 많은 10개 (없으면 최근 영상 기준)
        # 그 달에 올라온 영상 중 최신순 10개 (없으면 전체 최근 영상 기준)
    videos = conn.execute("""
        SELECT video_id AS id, title, published_at AS "publishedAt", view_count AS views, like_count AS likes
        FROM omm_youtube_videos
        WHERE %s::date IS NULL OR (published_at >= %s::date AND published_at < %s::date + interval '1 month')
        ORDER BY published_at DESC NULLS LAST, view_count DESC NULLS LAST LIMIT 10
    """, (month, month, month)).fetchall()
    if not videos:
        videos = conn.execute("""
            SELECT video_id AS id, title, published_at AS "publishedAt", view_count AS views, like_count AS likes
            FROM omm_youtube_videos ORDER BY published_at DESC NULLS LAST, view_count DESC NULLS LAST LIMIT 10
        """).fetchall()

    return {"ym": ym_text(month), "items": items, "videos": videos}


# ── 분석 차트 (queries_v4.sql 의 분석 쿼리를 API 용으로) ───────────────────────────

def _clusters(conn):   # 분석 1: 조리시간 × 1인분 재료비 군집
    items = conn.execute("""
        SELECT cluster_id AS "clusterId", name, description, center_cook_min AS "centerCookMin",
               center_cost_won AS "centerCostWon", recipe_count AS "recipeCount"
        FROM omm_menu_clusters ORDER BY cluster_id""").fetchall()
    # 산점도용 표본 1,500개 (가격을 60% 이상 찾은 레시피, md5 순서라 매번 같은 표본)
    points = conn.execute("""
        SELECT r.recipe_id AS "recipeId", r.cook_time_min AS "cookMin", rm.cost_per_serving AS "costPerServing",
               rm.cluster_id AS "clusterId"
        FROM omm_recipes r JOIN omm_recipe_metrics rm USING (recipe_id)
        WHERE rm.priced_ratio >= 0.6 AND rm.cluster_id IS NOT NULL AND r.cook_time_min IS NOT NULL
        ORDER BY md5(r.recipe_id::text) LIMIT 1500""").fetchall()
    return {"items": items, "points": points}


def _value(conn):   # 분석 6: 재료 1,000원당 단백질 · 열량 (최근 달 소매가)
    month = month_of(conn, "omm_price_monthly", None)
    items = conn.execute("""
        SELECT i.ingredient_id AS "ingredientId", i.name, pm.price_per_100g AS "pricePer100g",
               nf.protein_g AS "proteinPer100g", nf.energy_kcal AS "kcalPer100g",
               round(nf.protein_g / pm.price_per_100g * 1000, 1) AS "proteinPer1000won",
               round(nf.energy_kcal / pm.price_per_100g * 1000) AS "kcalPer1000won"
        FROM omm_ingredients i
        JOIN omm_nutrition_foods nf ON nf.food_cd = i.nutr_food_cd
        JOIN omm_price_monthly pm ON pm.ingredient_id = i.ingredient_id AND pm.market_type = 'MARKET_RETAIL' AND pm.ym = %s
        WHERE pm.price_per_100g > 0 AND nf.protein_g IS NOT NULL
        ORDER BY 6 DESC NULLS LAST LIMIT 30""", (month,)).fetchall()
    # 레시피 기준 가성비 (천 원당 단백질). 재료 영양 코드(nutr_food_cd)가 비어 있어도 화면이 비지 않게 같이 보냄
    recipes = conn.execute("""
        SELECT r.recipe_id AS "recipeId", r.title, m.cost_per_serving AS "costPerServing",
               m.protein_per_1000won AS "proteinPer1000won", m.priced_ratio AS "pricedRatio"
        FROM omm_recipe_metrics m JOIN omm_recipes r USING (recipe_id)
        WHERE m.priced_ratio >= 0.6 AND m.cost_per_serving >= 1000 AND m.protein_per_1000won IS NOT NULL
        ORDER BY m.protein_per_1000won DESC LIMIT 15""").fetchall()
    # items · recipes: 예전 화면용 (재료 영양 데이터가 비어 items 는 빈 값, recipes 는 예전 지표) · 아래가 11-27 새 기준 (보고서 ⑥ 그림과 같은 계산)
    return {"ym": ym_text(month), "items": items, "recipes": recipes, **_value_lift(conn)}


# ── 분석 6 새 기준: 완성 음식 100g 당 재료비 · 영양 (11-27 3팀) ──
# report/analyses/a6_value.py (보고서 ⑥ 그림)와 같은 규칙 · 바꿀 때는 두 곳 같이
VL_WATER = ["물", "얼음", "찬물", "뜨거운물", "끓는물", "미지근한물", "생수", "따뜻한물", "쌀뜨물"]
VL_SOUPY = "(죽|국밥|국수|냉면|칼국수|라면|우동|짬뽕|수제비|떡국|만둣국|국|탕|찌개|전골)$"   # 물 무게를 넣는 국물 음식 (이름 끝)
VL_COVER, VL_MIN_G, VL_MIN_N, VL_TOP, VL_CHANGE = 0.8, 150, 10, 12, 8
VL_EXCLUDE = ["디저트·음료"]   # 11-29 3팀: 버터 · 설탕 · 밀가루가 재료 사전에서 '양념' 이라 재료비가 몇 배 낮게 잡힘 (사이트 재료비는 양념 미포함이 대전제) → 보고서 a6 EXCLUDE_TYPES 와 같이
VL_SQL = """
WITH base AS (SELECT max(ym) AS bym FROM omm_price_monthly WHERE market_type = 'MARKET_RETAIL'),
p_now AS (SELECT DISTINCT ON (ingredient_id) ingredient_id, price_per_100g AS p FROM omm_price_monthly, base
          WHERE market_type = 'MARKET_RETAIL' AND price_per_100g > 0 AND ym > base.bym - interval '3 months' AND ym <= base.bym
          ORDER BY ingredient_id, ym DESC),
p_1y AS (SELECT DISTINCT ON (ingredient_id) ingredient_id, price_per_100g AS p FROM omm_price_monthly, base
         WHERE market_type = 'MARKET_RETAIL' AND price_per_100g > 0 AND ym > base.bym - interval '15 months' AND ym <= base.bym - interval '12 months'
         ORDER BY ingredient_id, ym DESC),
li AS (SELECT ri.recipe_id, ri.ingredient_id, ri.grams, (ri.grams > 0) IS TRUE AS has_g,
              coalesce(i.name, ri.raw_name) = ANY(%(water)s) AS water,
              NOT coalesce(i.is_seasoning, false) AND NOT coalesce(i.name, ri.raw_name) = ANY(%(water)s) AS main,
              pn.p AS p_now, py.p AS p_1y
       FROM omm_recipe_ingredients ri LEFT JOIN omm_ingredients i USING (ingredient_id)
       LEFT JOIN p_now pn USING (ingredient_id) LEFT JOIN p_1y py USING (ingredient_id)),
rec AS (SELECT recipe_id,
               sum(grams) FILTER (WHERE has_g) AS total_g, coalesce(sum(grams) FILTER (WHERE has_g AND water), 0) AS water_g,
               sum(grams) FILTER (WHERE has_g AND main) AS main_g,
               coalesce(sum(grams) FILTER (WHERE has_g AND main AND p_now IS NOT NULL), 0) AS priced_g,
               coalesce(sum(grams * p_now / 100) FILTER (WHERE has_g AND main AND p_now IS NOT NULL), 0) AS priced_won,
               count(*) FILTER (WHERE main AND NOT has_g) AS main_missing,
               sum(grams * p_now / 100) FILTER (WHERE has_g AND p_now IS NOT NULL AND p_1y IS NOT NULL) AS c_now,
               sum(grams * p_1y / 100) FILTER (WHERE has_g AND p_now IS NOT NULL AND p_1y IS NOT NULL) AS c_1y
        FROM li GROUP BY recipe_id),
mn AS (SELECT m.menu_id, m.name, m.dish_type, n.serving_g, n.protein_g_serving, n.kcal_serving,
              (n.value_kind LIKE 'mL%%' OR m.dish_type = '국·찌개' OR m.name ~ %(soupy)s) AS liquid
       FROM omm_menus m JOIN omm_menu_nutrition n USING (menu_id) WHERE n.serving_g > 0 AND n.protein_g_serving IS NOT NULL AND NOT coalesce(m.dish_type, '') = ANY(%(excl)s)),
rr AS (SELECT r.menu_id, rec.*, rec.priced_won / (rec.priced_g / rec.main_g) AS cost,
              CASE WHEN mn.liquid THEN rec.total_g ELSE rec.total_g - rec.water_g END AS dish_g
       FROM rec JOIN omm_recipes r USING (recipe_id) JOIN mn USING (menu_id)
       WHERE rec.main_g > 0 AND rec.priced_g > 0),
ok AS (SELECT *, cost / dish_g * 100 AS won_100g FROM rr
       WHERE main_missing = 0 AND priced_g / main_g >= %(cover)s AND dish_g >= %(min_g)s
         AND cost / dish_g * 100 BETWEEN 20 AND 5000),
agg AS (SELECT menu_id, count(*) AS n,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY won_100g) AS won_100g,
               percentile_cont(0.25) WITHIN GROUP (ORDER BY won_100g) AS q1, percentile_cont(0.75) WITHIN GROUP (ORDER BY won_100g) AS q3,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY c_now / c_1y) FILTER (WHERE c_1y > 0) AS r_1y
        FROM ok GROUP BY menu_id HAVING count(*) >= %(min_n)s)
SELECT mn.menu_id AS "menuId", mn.name AS menu, mn.dish_type AS "dishType", agg.n AS recipes,
       round(agg.won_100g::numeric, 1) AS "won100g",
       round((mn.protein_g_serving / mn.serving_g * 100)::numeric, 2) AS "protein100g",
       round((mn.kcal_serving / mn.serving_g * 100)::numeric, 1) AS "kcal100g",
       round((mn.protein_g_serving / mn.serving_g * 100 / agg.won_100g * 1000)::numeric, 2) AS "proteinPer1000won",
       round((agg.won_100g / NULLIF(mn.protein_g_serving / mn.serving_g * 100, 0) * 20)::numeric) AS "wonPer20gProtein",
       (agg.q3 / agg.q1 >= 3) AS mixed,
       round(((agg.r_1y - 1) * 100)::numeric, 1) AS "costYoyPct",
       (SELECT to_char(bym, 'YYYY-MM') FROM base) AS "baseYm"
FROM agg JOIN mn USING (menu_id)
ORDER BY "wonPer20gProtein" NULLS LAST
"""


def _value_lift(conn):
    """메뉴별 완성 100g 당 재료비(KAMIS 소매) · 단백질(식약처 메뉴 영양) · 단백질 20g 재료비 · 재료비 1년 변화.
    재료비 = 레시피 재료비(양념 · 물 제외) ÷ 완성 무게 · 가격 빠진 주재료는 가격 붙은 무게 비율로 보정(80% 이상만) ·
    양이 빈 주재료가 있는 레시피는 뺌 · 메뉴 = 레시피 10개 이상 중앙값 · mixed = 위 25% ÷ 아래 25% ≥ 3 (레시피마다 차이 큼)"""
    menus = conn.execute(VL_SQL, {"water": VL_WATER, "soupy": VL_SOUPY, "cover": VL_COVER, "min_g": VL_MIN_G, "min_n": VL_MIN_N, "excl": VL_EXCLUDE}).fetchall()
    base = menus[0].pop("baseYm") if menus else None
    for m in menus[1:]:
        m.pop("baseYm", None)
    w20 = sorted(m["wonPer20gProtein"] for m in menus if m["wonPer20gProtein"] is not None)
    top = [m for m in menus if (m["protein100g"] or 0) >= 8 and not m["mixed"]][:VL_TOP]   # menus 는 단백질 20g 재료비 순
    chg = sorted((m for m in menus if m["costYoyPct"] is not None), key=lambda m: m["costYoyPct"])
    basis = {"baseYm": base, "menus": len(menus), "recipes": sum(m["recipes"] for m in menus),
             "medianWonPer20gProtein": w20[len(w20) // 2] if w20 else None, "minRecipes": VL_MIN_N, "minPricedWeight": VL_COVER, "excludedDishTypes": VL_EXCLUDE}
    return {"basis": basis, "menus": menus, "proteinTop": top,
            "costChange": {"down": chg[:VL_CHANGE], "up": chg[::-1][:VL_CHANGE]}}


def _network(conn):   # 분석 7: 재료 네트워크 (많이 쓰는 재료 150개와 그 사이 엣지)
    nodes = conn.execute("""
        SELECT n.ingredient_id AS id, i.name AS label, n.recipe_count AS "recipeCount", n.degree,
               n.betweenness, n.community_id AS "communityId", n.community_name AS "communityName"
        FROM omm_ingredient_network_nodes n JOIN omm_ingredients i USING (ingredient_id)
        ORDER BY n.recipe_count DESC LIMIT 150""").fetchall()
    ids = [n["id"] for n in nodes]
    edges = conn.execute("""
        SELECT ingredient_a AS source, ingredient_b AS target, co_count AS "coCount", lift
        FROM omm_ingredient_network_edges
        WHERE ingredient_a = ANY(%s) AND ingredient_b = ANY(%s) AND lift > 1
        ORDER BY co_count DESC LIMIT 600""", (ids, ids)).fetchall()
    return {"items": nodes, "edges": edges}


def _similar(conn):   # 비슷한 메뉴 쌍 (점수 높은 50쌍, A-B · B-A 중복 제거)
    items = conn.execute("""
        SELECT s.menu_id AS "menuId", a.name, s.similar_menu_id AS "similarMenuId", b.name AS "similarName", s.score
        FROM omm_menu_similarities s
        JOIN omm_menus a ON a.menu_id = s.menu_id JOIN omm_menus b ON b.menu_id = s.similar_menu_id
        WHERE s.menu_id < s.similar_menu_id
          -- 레시피가 적은 메뉴끼리는 재료 몇 개만 겹쳐도 1.0 이 나와서 (계란밥 → 쿠키) 20개 이상인 메뉴만
          AND a.recipe_count >= 20 AND b.recipe_count >= 20
        ORDER BY s.score DESC LIMIT 50""").fetchall()
    return {"items": items}


def _substitutes(conn):   # 대체 재료 쌍 (전체 기준 우선, 점수 높은 50쌍)
    items = conn.execute("""
        SELECT x.ingredient_id AS "ingredientId", a.name, x.substitute_id AS "substituteId", b.name AS "substituteName",
               x.score, x.evidence_cnt AS "evidenceCnt", c.code_nm AS "basisName"
        FROM (SELECT DISTINCT ON (ingredient_id, substitute_id) * FROM omm_ingredient_substitutes
              ORDER BY ingredient_id, substitute_id, (dish_type IS NULL) DESC, score DESC) x
        JOIN omm_ingredients a ON a.ingredient_id = x.ingredient_id
        JOIN omm_ingredients b ON b.ingredient_id = x.substitute_id
        LEFT JOIN omm_common_codes c ON c.code_id = x.basis
        -- 근거가 적은 쌍(돼지껍데기 → 동그랑땡 · 근거 4개)은 빼고, A→B · B→A 는 한 번만
        WHERE x.evidence_cnt >= 20 AND x.ingredient_id < x.substitute_id
        ORDER BY x.score DESC, x.evidence_cnt DESC LIMIT 50""").fetchall()
    return {"items": items}


def _price_interest(conn):   # 화면 4: 평년 대비 가격 vs 작년 대비 관심도 + 시차 상관
    month = conn.execute("""
        SELECT max(pm.ym) AS ym FROM omm_price_monthly pm
        JOIN omm_ingredient_interest_monthly ii USING (ingredient_id, ym)
        WHERE pm.market_type = 'MARKET_RETAIL'""").fetchone()["ym"]
    items = conn.execute("""
        SELECT i.ingredient_id AS "ingredientId", i.name, pm.vs_normal_pct AS "priceVsNormalPct",
               ii.yoy_pct AS "interestYoyPct", ii.interest_cnt AS "interestCnt"
        FROM omm_price_monthly pm JOIN omm_ingredients i USING (ingredient_id)
        JOIN omm_ingredient_interest_monthly ii ON ii.ingredient_id = pm.ingredient_id AND ii.ym = pm.ym
        WHERE pm.market_type = 'MARKET_RETAIL' AND pm.ym = %s
          AND pm.vs_normal_pct IS NOT NULL AND ii.yoy_pct IS NOT NULL
        ORDER BY pm.vs_normal_pct DESC""", (month,)).fetchall()
    r = conn.execute("""
        SELECT round(corr(pm.vs_normal_pct, ii.yoy_pct)::numeric, 2) AS r, count(*) AS n
        FROM omm_price_monthly pm JOIN omm_ingredient_interest_monthly ii USING (ingredient_id, ym)
        WHERE pm.market_type = 'MARKET_RETAIL' AND pm.ym = %s""", (month,)).fetchone()
    lags = conn.execute("""
        SELECT lag_month AS "lagMonth", corr, n_months AS "nMonths" FROM omm_price_interest_corr
        WHERE ingredient_id IS NULL ORDER BY lag_month""").fetchall()
    return {"ym": ym_text(month), "r": r["r"], "n": r["n"], "items": items, "lags": lags}


def _interest(conn):   # 분석 5: 키워드별 월별 YouTube 영상 수 vs 만개 레시피 수 (최근 12개월 영상 많은 10개)
    rows = conn.execute("""
        WITH last AS (SELECT max(ym) AS ym FROM omm_keyword_trend_monthly),
        top AS (
            SELECT keyword_id FROM omm_keyword_trend_monthly, last
            WHERE omm_keyword_trend_monthly.ym > last.ym - interval '12 month'
            GROUP BY keyword_id ORDER BY sum(yt_video_cnt) DESC LIMIT 10)
        SELECT k.keyword, t.ym, t.yt_video_cnt AS "ytVideoCnt", t.recipe_cnt AS "recipeCnt", t.yoy_pct AS "yoyPct"
        FROM omm_keyword_trend_monthly t JOIN top USING (keyword_id) JOIN omm_trend_keywords k USING (keyword_id), last
        WHERE t.ym > last.ym - interval '12 month'
        ORDER BY k.keyword, t.ym""").fetchall()
    series: dict[str, list] = {}
    for row in rows:
        kw = row.pop("keyword")
        row["ym"] = ym_text(row["ym"])
        series.setdefault(kw, []).append(row)
    # items: 예전 월별 키워드 (프론트가 바뀌기 전 화면용으로 그대로 둠) · 아래 3개가 11-27 새 기준 (보고서 ⑤ 그림과 같은 계산)
    return {"items": [{"keyword": k, "series": v} for k, v in series.items()], **_youtube_lift(conn)}


# ── 분석 5 새 기준: 최근 30일에 늘어난 메뉴 (11-27 3팀) ──
# report/analyses/a5_trend.py (보고서 ⑤ 그림)와 같은 규칙 · 바꿀 때는 두 곳 같이
YT_GROUPS = {"찹쌀떡·모찌": ["찹쌀떡", "모찌", "과일찹쌀떡", "모찌케이크", "찹쌀초콜릿"],   # 같은 유행을 이름만 다르게 부르는 메뉴
             "김장김치·김치": ["김장김치", "배추김치", "총각김치", "동치미", "깍두기", "석박지", "갓김치", "파김치", "백김치"]}   # 김장 때 담그는 김치 (김치찌개 · 김치찜 같은 요리는 뺌)
YT_FOCUS = "찹쌀떡·모찌"
YT_FLAVORS = {"초코": r"초코|초콜|고디바|쇼콜라|두바이|카카오",
              "과일": r"과일|딸기|샤인|머스캣|귤|망고|포도|복숭아|블루베리|키위|무화과|홍시|곶감|밤찹쌀"}
YT_RECENT_DAYS, YT_BEFORE_DAYS, YT_MIN_RECENT, YT_TOP = 30, 150, 5, 12


def _youtube_lift(conn):
    """가장 최근 수집일에 본 유튜브 영상(검색어 24개 × 최근 30일 / 그 전 150일 × 조회수 상위 100개)에서
    제목에 나온 메뉴의 두 기간 '표본 안 비중' 비교. 두 기간 표본 크기가 같아 개수를 ÷5 하지 않음.
    rising: 상승도 z(로그 오즈비, 사전값 0.5) 순 · focus: 묶음 메뉴의 맛별 · 올린 주별 · basis: 표본 정보"""
    import math, re
    from datetime import datetime, time, timedelta
    from zoneinfo import ZoneInfo
    kst = ZoneInfo("Asia/Seoul")
    run = conn.execute("SELECT max((collected_at AT TIME ZONE 'Asia/Seoul')::date) AS d FROM omm_youtube_videos").fetchone()["d"]
    if run is None:
        return {"basis": None, "rising": [], "focus": None}
    videos = conn.execute("""
        SELECT video_id, title, published_at FROM omm_youtube_videos
        WHERE (collected_at AT TIME ZONE 'Asia/Seoul')::date = %s""", (run,)).fetchall()
    menus = conn.execute("""
        SELECT vk.video_id, m.name, m.dish_type, m.recipe_count
        FROM omm_youtube_video_keywords vk JOIN omm_trend_keywords k USING (keyword_id) JOIN omm_menus m ON m.menu_id = k.menu_id
        JOIN omm_youtube_videos v USING (video_id)
        WHERE vk.matched_by = 'MATCH_TITLE' AND k.kind = 'KWKIND_MENU' AND (v.collected_at AT TIME ZONE 'Asia/Seoul')::date = %s""",
        (run,)).fetchall()
    ref = datetime.combine(run, time(9), kst)                       # 수집 날 09시 기준 (수집 CSV 기간과 맞춤)
    period = {v["video_id"]: "recent" if (ref - v["published_at"]).total_seconds() / 86400 <= YT_RECENT_DAYS else "before"
              for v in videos}
    n = {"recent": sum(p == "recent" for p in period.values()), "before": sum(p == "before" for p in period.values())}
    group_of = {m: g for g, ms in YT_GROUPS.items() for m in ms}
    info: dict[str, dict] = {}
    seen: dict[str, set] = {}
    for r in menus:
        name = group_of.get(r["name"], r["name"])
        i = info.setdefault(name, {"dishType": None, "recipes": 0, "names": set()})
        if r["name"] not in i["names"]:                             # 묶음은 레시피 수를 합침
            i["names"].add(r["name"]); i["recipes"] += r["recipe_count"] or 0
            i["dishType"] = i["dishType"] or r["dish_type"]
        seen.setdefault(name, set()).add(r["video_id"])             # 영상 1개는 메뉴마다 1번

    a, big_a = 0.5, 0.5 * len(seen)

    def lift(recent, before):
        lo = lambda y, t: math.log((y + a) / (t + big_a - y - a))
        return {"recent": recent, "before": before,
                "shareX": round(((recent + .5) / n["recent"]) / ((before + .5) / n["before"]), 2),
                "z": round((lo(recent, n["recent"]) - lo(before, n["before"])) / math.sqrt(1 / (recent + a) + 1 / (before + a)), 2)}

    rows = []
    for name, ids in seen.items():
        rc = sum(period.get(v) == "recent" for v in ids); bc = sum(period.get(v) == "before" for v in ids)
        if rc >= YT_MIN_RECENT:
            rows.append({"menu": name, "dishType": info[name]["dishType"], "recipes": info[name]["recipes"], **lift(rc, bc)})
    rows.sort(key=lambda r: (-r["z"], -r["recent"]))

    focus = None
    ids = seen.get(YT_FOCUS, set())
    if ids:
        titles = {v["video_id"]: v["title"] or "" for v in videos}
        fl: dict[str, list] = {}
        for v in ids:
            hit = [f for f, p in YT_FLAVORS.items() if re.search(p, titles[v])] or ["기본·기타"]
            for f in hit:
                fl.setdefault(f, []).append(v)
        flavors = [{"flavor": f, **lift(sum(period[v] == "recent" for v in vs), sum(period[v] == "before" for v in vs))}
                   for f, vs in fl.items()]
        flavors.sort(key=lambda r: -r["recent"])
        pub = {v["video_id"]: v["published_at"].astimezone(kst).date() for v in videos}
        this_monday = run - timedelta(days=run.weekday())
        weeks = [this_monday - timedelta(weeks=k) for k in range(8, -1, -1)]   # 최근 9주 (주 시작 월요일)
        cnt = {w: 0 for w in weeks}
        for v in ids:
            w = pub[v] - timedelta(days=pub[v].weekday())
            if w in cnt:
                cnt[w] += 1
        focus = {"name": YT_FOCUS, "members": YT_GROUPS.get(YT_FOCUS, [YT_FOCUS]), "flavors": flavors,
                 "weeks": [{"week": w.isoformat(), "videos": c} for w, c in cnt.items()]}
    basis = {"runDate": run.isoformat(), "totalVideos": len(videos), "recentVideos": n["recent"], "beforeVideos": n["before"],
             "recentDays": YT_RECENT_DAYS, "beforeDays": YT_BEFORE_DAYS, "minRecent": YT_MIN_RECENT,
             "groups": YT_GROUPS, "titleMatchedVideos": len({r["video_id"] for r in menus})}
    return {"basis": basis, "rising": rows[:YT_TOP], "focus": focus}


def _measure(conn):   # 분석 8: 수량 표기 신뢰도
    classes = conn.execute("""
        SELECT ri.amount_class AS "amountClass", c.code_nm AS name, count(*) AS cnt,
               round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
        FROM omm_recipe_ingredients ri LEFT JOIN omm_common_codes c ON c.code_id = ri.amount_class
        GROUP BY 1, 2 ORDER BY 3 DESC""").fetchall()
    grades = conn.execute("""
        SELECT rm.reliability_grade AS grade, count(*) AS cnt, round(avg(r.avg_rating), 2) AS "avgRating",
               round(avg(r.view_count)) AS "avgViews"
        FROM omm_recipe_metrics rm JOIN omm_recipes r USING (recipe_id)
        WHERE rm.reliability_grade IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchall()
    for g in grades:
        g["grade"] = code_suffix(g["grade"])
    vague = conn.execute("""
        SELECT unit AS expression, count(*) AS cnt FROM omm_recipe_ingredients
        WHERE amount_class = 'AMOUNT_VAGUE' AND unit IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15""").fetchall()
    return {"items": classes, "grades": grades, "vague": vague}


ANALYSES = {"value": _value, "clusters": _clusters, "network": _network, "similar": _similar,
            "substitutes": _substitutes, "price-interest": _price_interest, "interest": _interest, "measure": _measure}
AnalysisType = Literal["value", "clusters", "network", "similar", "substitutes", "price-interest", "interest", "measure"]


@router.get("/analysis/{type}", summary="분석 차트 데이터 (8가지)")
@cache_response("analysis")
def analysis(type: AnalysisType, conn: Conn):
    return {"type": type, **ANALYSES[type](conn)}
