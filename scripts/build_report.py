"""Build docs/report.pdf from the DuckDB tables. Run: python -m scripts.build_report"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src import config
from src.analytics.experiment import analyze_experiment
from src.analytics.operations import get_hour_band_city_margin
from src.analytics.queries import compute_mandatory_answers, get_connection, get_dq_before_after_table, load_dq_summary

# DejaVu has the rupee sign; the built-in PDF fonts do not.
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", FONT_DIR + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("SansB", FONT_DIR + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="SansB", italic="Sans", boldItalic="SansB")

styles = getSampleStyleSheet()
for name in ("Title", "Heading2", "Heading3", "BodyText"):
    styles[name].fontName = "Sans" if name == "BodyText" else "SansB"
styles["BodyText"].fontSize, styles["BodyText"].leading = 9, 12.5
cell = styles["BodyText"].clone("cell", fontSize=7.5, leading=9.5)

story = []
WIDTH = A4[0] - 80


def H(text, level="Heading2"):
    story.append(Paragraph(text, styles[level]))


def P(text):
    story.extend([Paragraph(text, styles["BodyText"]), Spacer(1, 5)])


def T(rows, widths=None):
    data = [[Paragraph(str(v).replace("&", "&amp;").replace("<", "&lt;"), cell) for v in r] for r in rows]
    widths = widths or [1 / len(rows[0])] * len(rows[0])
    table = Table(data, colWidths=[w * WIDTH for w in widths], repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fde7d3")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.extend([table, Spacer(1, 8)])


dq = load_dq_summary()
ex = analyze_experiment()
with get_connection() as con:
    period = con.execute("""
        SELECT period, COUNT(*) orders, AVG(gmv) gmv, AVG(discount) disc,
               AVG(net_revenue) rev, AVG(rider_cost_per_order) rider,
               AVG(packaging_cost) pack, AVG(night_store_cost_alloc) store,
               AVG(contribution_margin) cm, AVG(contribution_margin_after_refunds) cm_ref
        FROM delivered_orders WHERE since_launch GROUP BY period ORDER BY period DESC
    """).fetchall()

# 1. Memo: kept to one page
H("Zippto Night Owl: CFO memo", "Title")
P("To: CFO. Period: 28 Sep to 22 Nov 2026 (8 weeks after launch).")
H("Decision")
P("<b>Night delivery as run today loses money. End blanket free delivery, close or consolidate "
  "night operations in Gurugram and Hyderabad, and keep Bengaluru and Mumbai on a 30-day review.</b>")
H("Evidence")
P("<b>1. Night margin is negative.</b> Each night order loses ₹21.52 (day orders earn ₹97.17), "
  "about ₹6.32 lakh over 8 weeks. Before the fixed store cost a night order earns ₹48.71, so the "
  "problem is too few orders to cover ₹2,300 per store-night (break-even is about 47 orders).")
P("<b>2. The loss is concentrated.</b> Hyderabad (−₹52.14 per night order) and Gurugram (−₹50.65) "
  "run about 23 orders per store-night and account for about 84% of the loss. Bengaluru (−₹1.77) "
  "and Mumbai (−₹9.41) are close to break-even.")
P("<b>3. Free delivery buys volume that fades and costs margin.</b> Night orders per user rose "
  "14.85% over 8 weeks, but the lift was 36.6% in week 1 and 0% in week 8 (weeks 7–8: +3.7%, not "
  "significant). Variable margin per assigned user, day and night, fell ₹7.47 (95% CI ₹1.16 to "
  "₹13.77). Night users did not order more during the day.")
H("Risks and safeguards")
P("<b>Churn:</b> removing a perk can hurt more than never offering it. Test a ₹599 minimum basket "
  "for free delivery (about 23% of night baskets qualify) before a full rollout.")
P("<b>Cost may not be avoidable:</b> closures save money only if the ₹2,300 store-night cost really "
  "disappears. Finance should confirm this first; lost demand may also not move to other stores.")
P("<b>Short window:</b> 8 weeks may miss habit still forming (85.72% of night customers ordered at "
  "least twice). Track orders per store-night, weekly retention and margin for 30 days.")
story.append(PageBreak())

H("1. Data quality")
T(get_dq_before_after_table().astype(str).pipe(lambda d: [list(d.columns)] + d.values.tolist()))
P(f"Timestamps ending in Z (all from legacy_pos, {dq['utc_raw_row_count']:,} rows) are UTC and were "
  "moved to IST by adding 5:30 before any night flag was set. This matters because the night window "
  "starts at midnight. Duplicates were removed on order_id. Refunds (-R rows) are linked to the "
  "original order, so they take its date and night/day flag.")

H("2. Unit economics (since launch, ₹ per order)")
P("Margin = 22% × (GMV − discount) + delivery fee − rider cost − ₹7 packaging − night store cost. "
  "Store cost is ₹2,300 × 16 night stores × 56 nights, spread over each store-night's orders "
  "(there were no zero-order store-nights).")
T([["Period", "Orders", "GMV", "Discount", "Net revenue", "Rider", "Packaging", "Store", "Margin",
    "Margin if refunds deducted"]]
  + [[r[0], f"{r[1]:,}"] + [f"{v:.2f}" for v in r[2:]] for r in period])
P("The last column is a sensitivity check that also takes refunded GMV off before the 22% margin. "
  "Night orders are not margin-positive on either basis.")
hb = get_hour_band_city_margin(city="All", week_range=(9, 16), experiment_group="All")
T([["Hour band", "City", "Orders", "AOV", "Margin / order", "Total margin"]]
  + [[r.hour_band, r.city, f"{r.orders:,}", f"{r.aov:.2f}", f"{r.cm_per_order:.2f}",
      f"{r.cm_total:,.0f}"] for r in hb.itertuples()])

H("3. The 12 questions")
P("Exact SQL for every answer is in docs/answers.md in the repository.")
answers = compute_mandatory_answers(persist=False)
T([["#", "Question", "Answer"]] + [[a["id"], a["question"], a["answer"]] for a in answers],
  [0.05, 0.45, 0.50])

H("4. Experiment readout")
P("Randomisation checks:")
b = ex["balance_checks"]
T([list(b.columns)] + b.values.tolist())
rt = ex["readout_table"]
T([["Measure", "Control", "Free delivery", "Effect", "95% CI", "p"]] + [r[:-1] + ["<0.001" if r[-1] < 0.001 else r[-1]] for r in rt.values.tolist()],
  [0.30, 0.12, 0.13, 0.12, 0.23, 0.10])
w = ex["weekly_lift"]
P("Novelty check, night orders per assigned user by week:")
T([["Week since launch", "Lift %", "95% CI %", "p"]]
  + [[r.week_label, r.lift_pct, f"{r.ci_95_low_pct} to {r.ci_95_high_pct}", "<0.001" if r.p_value < 0.001 else r.p_value] for r in w.itertuples()])
P("<b>Could this be wrong?</b> Yes. Both groups share stores and riders, so they may affect each "
  "other. Eight weekly tests and several outcomes were examined without a multiple-testing "
  "correction. The total-margin effect is only modestly significant (p about 0.02). Week 8 alone is "
  "noisy, so the fade is better evidence than the exact 0%. Removing the perk was not tested.")

H("5. Where AI helped, how it was checked, where it was wrong")
P("AI helped write the pipeline, SQL, dashboard and drafts. Checks: automated tests, and a separate "
  "pandas recomputation from the raw CSVs that matched all 12 answers.")
P("<b>Where it was wrong:</b> AI-written code claimed there was no pre-launch baseline for the "
  "experiment. Weeks 1–8 daytime orders exist for all assigned users and give a valid balance check "
  "(p = 0.83). The limitation text was corrected and the check added. An early version also "
  "reported the 8-week lift without the weekly breakdown, which hid the fade.")

SimpleDocTemplate(str(config.DOCS_DIR / "report.pdf"), pagesize=A4, leftMargin=40,
                  rightMargin=40, topMargin=36, bottomMargin=36).build(story)
print("Wrote docs/report.pdf")
