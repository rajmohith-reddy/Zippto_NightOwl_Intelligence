"""Validate all 12 mandatory metrics, financial consistency, experiment, scenarios, and AI tools."""

from src.ai.analyst import ask_nightowl
from src.ai.grounding import verify_numeric_grounding
from src.ai.tools import execute_tool
from src.analytics.customers import get_customer_intelligence
from src.analytics.experiment import analyze_experiment
from src.analytics.operations import (
    get_hour_band_city_margin,
    get_night_mov_curve,
    get_promo_performance,
    get_rider_utilization,
)
from src.analytics.queries import (
    compute_mandatory_answers,
    get_city_performance,
    get_dq_before_after_table,
    get_executive_summary,
    get_hourly_distribution,
    get_refund_analysis,
    get_store_night_performance,
    get_weekly_trends,
)
from src.analytics.scenarios import (
    ScenarioInputs,
    simulate_mov_threshold,
    simulate_night_scenario,
    simulate_store_closures,
)


def test_all_12_mandatory_answers():
    answers = {a["id"]: a for a in compute_mandatory_answers(persist=False)}
    assert len(answers) == 12
    assert answers[1]["value"] == 316981

    # Q2 ranked cities
    q2_cities = [r["city"] for r in answers[2]["value"]]
    assert q2_cities == ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

    # Q3 night share
    assert abs(answers[3]["value"] - 16.89) < 0.05

    # Q4 AOV
    assert abs(answers[4]["value"]["night"] - 475.08) < 0.1
    assert abs(answers[4]["value"]["day"] - 575.30) < 0.1

    # Q5 On-time %
    assert abs(answers[5]["value"]["night"] - 80.31) < 0.1
    assert abs(answers[5]["value"]["day"] - 66.58) < 0.1

    # Q6 Contribution margin / order
    assert abs(answers[6]["value"]["night"] - (-21.52)) < 0.1
    assert abs(answers[6]["value"]["day"] - 97.17) < 0.1

    # Q7 Worst city
    assert "Hyderabad" in answers[7]["answer"]

    # Q8 Night repeat rate
    assert abs(answers[8]["value"] - 85.72) < 0.1

    # Q9 Refund rate
    assert abs(answers[9]["value"]["night"] - 2.72) < 0.05
    assert abs(answers[9]["value"]["day"] - 1.81) < 0.05

    # Q10 Duplicates removed & Q11 UTC raw rows
    assert answers[10]["value"] == 3702
    assert answers[11]["value"] == 102224

    # Q12 Experiment lift
    assert abs(answers[12]["value"]["control_orders_per_user"] - 0.650129) < 0.001
    assert abs(answers[12]["value"]["free_delivery_orders_per_user"] - 0.746706) < 0.001
    assert abs(answers[12]["value"]["lift_pct"] - 14.86) < 0.1


def test_financial_consistency_city_sum_equals_total():
    exec_sum = get_executive_summary(since_launch_only=True)
    city_all = get_city_performance(period="All", since_launch_only=True)
    city_night = get_city_performance(period="Night", since_launch_only=True)

    assert int(city_all["orders"].sum()) == exec_sum["orders"]
    assert abs(float(city_all["net_gmv"].sum()) - exec_sum["net_gmv"]) < 0.05
    assert abs(float(city_all["cm_total"].sum()) - exec_sum["cm_total"]) < 0.05
    assert abs(float(city_night["night_store_cost"].sum()) - exec_sum["night_store_cost"]) < 0.05
    assert abs(
        float(city_night["cm_total"].sum()) - exec_sum["by_period"]["Night"]["cm_total"]
    ) < 0.05


def test_experiment_denominator_includes_zero_order_users():
    ex = analyze_experiment()
    assert ex["total_assigned_users"] == 42000
    srm = ex["srm_check"]
    assert srm["n_treatment"] + srm["n_control"] == 42000
    assert srm["n_treatment"] == 21098
    assert srm["n_control"] == 20902
    assert ex["primary_orders_per_user"]["lift_pct"] > 14.0
    # Free delivery has lower variable CM/user despite higher orders/user
    assert ex["variable_cm_per_user"]["abs_diff"] < 0


def test_customer_intelligence_totals():
    ci = get_customer_intelligence()
    assert ci["total_night_customers"] == 8968
    assert ci["repeat_night_customers"] == 7687
    assert int(ci["segments"]["customers"].sum()) == ci["total_night_customers"]
    assert int(ci["segments"]["orders"].sum()) == 29343


def test_scenario_simulation_baseline_matches_actual():
    base_res = simulate_night_scenario(ScenarioInputs())
    actual_night = get_executive_summary(since_launch_only=True)["by_period"]["Night"]
    assert abs(base_res["baseline"]["cm_total"] - actual_night["cm_total"]) < 5.0
    assert abs(base_res["delta"]["cm_total"]) < 1e-3

    # Increasing delivery fee strictly improves CM/order when volume is fixed
    up_fee = simulate_night_scenario(ScenarioInputs(delivery_fee_inr=30.0))
    assert up_fee["proposed"]["cm_per_order"] > up_fee["baseline"]["cm_per_order"]


def test_ai_tools_and_fallback_analyst():
    t_res = execute_tool("get_mandatory_answers", {"question_id": 7})
    assert t_res["data"][0]["id"] == 7
    resp = ask_nightowl("Which city has the worst night contribution margin?", api_key="")
    assert "Hyderabad" in resp.answer
    assert "Verified Result" in resp.answer
    assert "Data Limitations" in resp.answer
    assert len(resp.tool_calls) >= 1

    # Distinct intents produce distinct verified answers (never stuck on one template)
    sla = ask_nightowl("Why is night on-time % higher than day?", api_key="")
    assert "15 min" in sla.answer and "10 min" in sla.answer

    cmp_res = ask_nightowl("Compare Bengaluru and Mumbai at night", api_key="")
    assert "Bengaluru" in cmp_res.answer and "Mumbai" in cmp_res.answer

    sim = ask_nightowl("Simulate ₹30 delivery fee and 15% AOV uplift", api_key="")
    assert "30.0" in sim.answer and "15.0" in sim.answer

    q12 = ask_nightowl("Show Q12", api_key="")
    assert "0.7467" in q12.answer and "0.6501" in q12.answer

    hr = ask_nightowl("What are the peak night hours?", api_key="")
    assert "00:00 IST" in hr.answer
    assert hr.inline_chart == "hourly"
    assert hr.grounding["checked"] > 0

    rider_q = ask_nightowl("Compare rider utilization across cities", api_key="")
    assert rider_q.inline_chart == "rider" and "Bengaluru" in rider_q.answer

    promo_q = ask_nightowl("How does NIGHT15 promo perform?", api_key="")
    assert promo_q.inline_chart == "promo" and "NIGHT15" in promo_q.answer


def test_rider_promo_mov_and_cohorts():
    ru = get_rider_utilization()
    assert ru["total_roster"] == 240
    assert ru["workload_ratio_max_min"] > 1.8

    promos = get_promo_performance()
    assert set(promos["promo_code"].tolist()) == {"No Promo", "SAVE15", "NIGHT15"}
    night_org = promos.loc[(promos["period"] == "Night") & (promos["promo_code"] == "No Promo"), "avg_variable_cm"].iloc[0]
    night_p = promos.loc[(promos["period"] == "Night") & (promos["promo_code"] == "NIGHT15"), "avg_variable_cm"].iloc[0]
    assert night_p < night_org

    mov_df = get_night_mov_curve()
    assert list(mov_df["qualifying_orders_pct"]) == sorted(list(mov_df["qualifying_orders_pct"]), reverse=True)

    ci = get_customer_intelligence()
    assert not ci["cohort_matrix"].empty
    assert (ci["cohort_matrix"]["+0w"] == 100.0).all()


def test_mov_and_store_closure_simulators():
    mov_res = simulate_mov_threshold(mov_threshold_inr=599.0, fee_below_mov=25.0, retention_of_below_mov_pct=95.0)
    assert mov_res["proposed_cm_total"] > mov_res["base_cm_total"]

    stores = get_store_night_performance().sort_values("cm_per_order")
    bottom_2 = stores.head(2)["store_id"].tolist()
    close_res = simulate_store_closures(bottom_2, demand_recapture_pct=35.0)
    assert close_res["closed_count"] == 2
    assert abs(close_res["saved_store_cost"] - 2 * 56 * 2300.0) < 1e-2
    assert close_res["cm_delta"] > 0


def test_experiment_bootstrap_and_city_filter_consistency():
    ex_all = analyze_experiment()
    assert ex_all["bootstrap_primary_ci"]["n_bootstrap"] == 800
    assert ex_all["bootstrap_primary_ci"]["boot_lift_low_pct"] > 0
    assert "order_p_value" in ex_all["city_breakdown"].columns

    ex_hyd = analyze_experiment(city="Hyderabad")
    assert ex_hyd["filter_city"] == "Hyderabad"
    assert ex_hyd["total_assigned_users"] < ex_all["total_assigned_users"]
    assert abs(ex_hyd["primary_orders_per_user"]["lift_pct"] - ex_all["primary_orders_per_user"]["lift_pct"]) > 0.5


def test_ops_queries_and_grounding_verifier():
    hdf = get_hourly_distribution(since_launch_only=True)
    # Operations run 00:00-03:59 (Night) and 06:00-23:59 (Day); closed 04:00-05:59 IST
    assert set(hdf["hour"].astype(int).tolist()) == (set(range(24)) - {4, 5})
    wdf = get_weekly_trends()
    assert int(wdf["week_num"].max()) == 16
    ra = get_refund_analysis()
    assert len(ra["by_period"]) == 2

    tc = [{"tool": "test", "arguments": {}, "data": {"cm": -52.14, "lift_pct": 14.85, "orders": 29343}}]
    ok = verify_numeric_grounding("Night has 29,343 orders, +14.85% lift, CM -₹52.14.", tc)
    assert ok["matched"] == ok["checked"] and ok["ratio"] == 1.0
    bad = verify_numeric_grounding("Night has 99,999 fake orders and +88.5% lift.", tc)
    assert bad["matched"] < bad["checked"]


def test_novelty_decay_balance_counterfactual_and_hour_band():
    ex = analyze_experiment()
    wl = ex["weekly_lift"]
    assert len(wl) == 8
    assert wl.loc[wl["launch_week"] == 1, "lift_pct"].iloc[0] > 30.0
    assert abs(wl.loc[wl["launch_week"] == 8, "lift_pct"].iloc[0]) < 3.0
    assert ex["late_period_w78"]["p_value"] > 0.05

    # All 3 randomization balance checks pass (SRM, city mix, W1-W8 pre-launch day orders)
    assert (ex["balance_checks"]["status"] == "PASS").all()
    assert len(ex["readout_table"]) == 6

    # Daytime habit check (~3.44 each)
    dh = ex["daytime_habit"]
    assert abs(dh["with_night_avg_day_orders"] - dh["without_night_avg_day_orders"]) < 0.1

    # W5-W8 counterfactual: Bengaluru & Mumbai > 0, Gurugram & Hyderabad < 0
    cf = ex["counterfactual_w58"].set_index("city")
    assert cf.loc["Bengaluru", "est_cm_total"] > 0
    assert cf.loc["Mumbai", "est_cm_total"] > 0
    assert cf.loc["Gurugram", "est_cm_total"] < 0
    assert cf.loc["Hyderabad", "est_cm_total"] < 0

    # Hour-band x city table + single before/after DQ table
    hb = get_hour_band_city_margin(week_range=(9, 16))
    assert set(hb["hour_band"].unique()) == {"00–03 Night", "06–11 Morning", "12–17 Afternoon", "18–21 Evening", "22–23 Late Eve"}
    assert len(get_dq_before_after_table()) == 7
