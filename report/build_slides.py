"""Build the final presentation (16:9 .pptx, <= 20 slides) from results/summary.json and figures."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "results" / "figures"
S = json.loads((ROOT / "results" / "summary.json").read_text())
ST = json.loads((ROOT / "data" / "processed" / "stats.json").read_text())
EDA = json.loads((ROOT / "data" / "processed" / "eda.json").read_text())
OUT = ROOT.parent / "CSE881_Final_Presentation.pptx"
T = S["table"]
C3 = ["chicago", "nyc", "seattle"]

INK, MUTED, LINE = RGBColor(0x1D, 0x1D, 0x1F), RGBColor(0x5F, 0x5F, 0x66), RGBColor(0xDD, 0xDD, 0xDA)
ACCENT, BLUE, PALE = RGBColor(0xB4, 0x32, 0x1E), RGBColor(0x00, 0x72, 0xB2), RGBColor(0xF4, 0xF3, 0xF0)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W = 13.333


def f2(x):
    return f"{x:.2f}"


def pct(x):
    return f"{100 * x:.1f}%"


def text(slide, x, y, w, h, runs, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         spacing=1.1):
    """runs: str, or list of paragraphs; a paragraph is str or list of (text, {bold,color,size}) tuples."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(0.02))
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        for seg, fmt in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = seg
            r.font.name = FONT
            r.font.size = Pt(fmt.get("size", size))
            r.font.bold = fmt.get("bold", bold)
            r.font.italic = fmt.get("italic", False)
            r.font.color.rgb = fmt.get("color", color)
            if fmt.get("sub") or fmt.get("sup"):
                r.font._rPr.set("baseline", "-25000" if fmt.get("sub") else "30000")
    return tb


def bullets(slide, x, y, w, h, items, size=18, gap=8):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.08
        segs = [(it, {})] if isinstance(it, str) else it
        r = p.add_run()
        r.text = "▪  "
        r.font.size, r.font.color.rgb, r.font.name = Pt(size - 4), ACCENT, FONT
        for seg, fmt in segs:
            r = p.add_run()
            r.text = seg
            r.font.name = FONT
            r.font.size = Pt(fmt.get("size", size))
            r.font.bold = fmt.get("bold", False)
            r.font.color.rgb = fmt.get("color", INK)
            if fmt.get("sub"):
                r.font._rPr.set("baseline", "-25000")
    return tb


def box(slide, x, y, w, h, fill=PALE, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    s.shadow.inherit = False
    return s


def new(title, kicker=None, speaker=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    box(s, 0, 0, 0.16, 7.5, fill=ACCENT)
    if kicker:
        text(s, 0.6, 0.32, 9, 0.35, kicker.upper(), size=12, color=ACCENT, bold=True)
    text(s, 0.6, 0.62, 12.1, 0.8, title, size=30, bold=True)
    n = len(prs.slides)
    text(s, 0.6, 7.0, 9, 0.3, "Fair & Context-Aware Crime Forecasting · CSE 881 · Mittal & Koneru", size=10, color=MUTED)
    text(s, 12.1, 7.0, 0.8, 0.3, str(n), size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    if speaker or notes:
        s.notes_slide.notes_text_frame.text = (f"[{speaker}] " if speaker else "") + notes
    return s


def pic(slide, path, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)


def table(slide, x, y, w, data, col_w=None, size=13, header_fill=INK, row_h=0.36, bold_rows=()):
    rows, cols = len(data), len(data[0])
    shp = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(row_h * rows))
    tbl = shp.table
    tbl.first_row = True
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
    for r in range(rows):
        tbl.rows[r].height = Inches(row_h)
        for c in range(cols):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if r == 0 else (PALE if r in bold_rows else RGBColor(255, 255, 255))
            tf = cell.text_frame
            tf.paragraphs[0].text = ""
            run = tf.paragraphs[0].add_run()
            run.text = str(data[r][c])
            run.font.name, run.font.size = FONT, Pt(size)
            run.font.bold = r == 0 or r in bold_rows
            run.font.color.rgb = RGBColor(255, 255, 255) if r == 0 else INK
            tf.paragraphs[0].alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
    return tbl


def stat(slide, x, y, w, big, small, color=ACCENT):
    text(slide, x, y, w, 0.7, big, size=34, bold=True, color=color)
    text(slide, x, y + 0.72, w, 0.9, small, size=13, color=MUTED)


# ---------------------------------------------------------------- numbers used on slides
recs = sum(ST[c]["raw_records"] for c in C3)
rows = sum(ST[c]["panel_rows"] for c in C3)
ef = S["eta_fair"]
hw, fh, xg = T["Hawkes"], T["FairHawkes"], T["XGBoost"]
ha = T["HistAvg"]
p_ch = S["params"]["chicago"]["Hawkes"]


def mae_gain(c, m="Hawkes"):
    return 100 * (1 - T[m][c]["MAE"] / ha[c]["MAE"])


# 1 ------------------------------------------------------------------------------- title
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, W, 7.5, fill=INK)
box(s, 0.8, 2.15, 0.12, 2.0, fill=ACCENT)
text(s, 1.15, 1.2, 11, 0.5, "CSE 881 DATA MINING · FINAL PROJECT · FALL 2026", size=14, color=RGBColor(0xE8, 0x9B, 0x8C),
     bold=True)
text(s, 1.15, 2.0, 11.2, 2.3, ["Fair and Context-Aware", "Spatio-Temporal Crime Forecasting"], size=44, bold=True,
     color=RGBColor(255, 255, 255), spacing=1.0)
text(s, 1.15, 3.75, 11, 0.6, "A fairness-penalized Hawkes process for Chicago, New York City and Seattle", size=20,
     color=RGBColor(0xCC, 0xCC, 0xCC))
text(s, 1.15, 5.4, 11, 0.9, [[("Aditya Mittal", {"bold": True}), ("   ·   ", {}), ("Bhaavya Koneru", {"bold": True})],
                             "Michigan State University"], size=18, color=RGBColor(255, 255, 255))
s.notes_slide.notes_text_frame.text = ("[Aditya] Good morning. We are Aditya and Bhaavya. Our project forecasts next-"
                                       "week crime on a 500-meter grid in three U.S. cities, and adds a fairness term "
                                       "inside the model so the forecasts do not over-target low-income neighborhoods.")

# 2 ------------------------------------------------------------------------------- motivation
s = new("Forecasts help plan patrols, but can amplify bias", "Motivation", "Aditya",
        "Crime is concentrated and it repeats near past crime. That makes it forecastable. But the training data is "
        "police records, so heavily patrolled areas generate more records, the model flags them more, and they get "
        "patrolled more. Lum and Isaac showed this feedback loop. So we treat fairness as part of the model.")
bullets(s, 0.6, 1.6, 6.6, 5, [
    [("Crime clusters in space and time: ", {"bold": True}), ("a burglary raises the risk of another one nearby "
                                                              "for weeks (near-repeat effect).", {})],
    [("Cities use hotspot forecasts ", {"bold": True}), ("to place patrols, outreach and lighting.", {})],
    [("But the labels are police records. ", {"bold": True}), ("Areas that are patrolled more record more crime, get "
                                                              "flagged more, and are patrolled even more.", {})],
    [("Our goal: ", {"bold": True}), ("an accurate weekly forecast whose flags do not over-target low-income "
                                      "neighborhoods, with fairness built into the model's objective.", {})],
], size=19)
box(s, 7.7, 1.7, 5.0, 4.6, fill=PALE)
stat(s, 8.0, 1.95, 4.5, f"{EDA['seattle']['top5_share'] * 100:.0f}%" if "top5_share" in EDA.get("seattle", {}) else
     "21–34%", "of all crime falls in the top 5% of grid cells")
stat(s, 8.0, 3.45, 4.5, "1.6–2.3×", "more recorded crime per cell in low- vs high-income areas")
stat(s, 8.0, 4.95, 4.5, f"{hw['seattle']['FlagRatio_low_high']:.1f}×",
     "how much more often an accuracy-only model flags a low-income Seattle cell than a high-income one")

# 3 ------------------------------------------------------------------------------- problem
s = new("Problem statement", "Task", "Aditya",
        "Formally: each city is a grid of 500 m cells. For every cell and week we predict the count in the next week "
        "using only data available up to that week. Each week the top 10 percent of cells are flagged, which is the "
        "patrol budget. Fairness: the flags should not burden low-income cells beyond what their recorded crime "
        "supports.")
bullets(s, 0.6, 1.6, 7.2, 5, [
    [("Input: ", {"bold": True}), ("crime history of cell i and its 8 neighbors up to week t, plus census, points of "
                                   "interest, weather and calendar features.", {})],
    [("Output: ", {"bold": True}), ("λ", {"bold": True}), ("i,t+1", {"size": 18, "sub": True}),
     (" = expected number of crimes in cell i next week.", {})],
    [("Decision: ", {"bold": True}), ("flag the top 10% of cells each week (a patrol budget).", {})],
    [("Accuracy: ", {"bold": True}), ("MAE, RMSE, Poisson deviance; hit rate and PAI of the flagged cells.", {})],
    [("Fairness: ", {"bold": True}), ("flag ratio = flag rate of low-income cells ÷ flag rate of high-income "
                                      "cells; over-flagging = group's share of flags ÷ its share of crime.", {})],
], size=18)
box(s, 8.4, 1.75, 4.3, 4.3, fill=PALE)
text(s, 8.7, 1.95, 3.8, 4, [[("Setting", {"bold": True, "color": ACCENT})], "3 cities · 500 m cells · weekly",
                            f"{sum(ST[c]['active_cells'] for c in C3):,} cells × 359 weeks", f"{rows / 1e6:.2f} M cell-weeks",
                            "", [("Split (by time)", {"bold": True, "color": ACCENT})], "Train: 2019–2023",
                            "Test: 2024–2025 (104 weeks)", "No look-ahead: features use weeks ≤ t", "",
                            [("Baselines", {"bold": True, "color": ACCENT})],
                            "4-week average · KDE hotspots", "XGBoost (Poisson) · LSTM"], size=15)

# 4 ------------------------------------------------------------------------------- data
s = new("Data: 5.8 million crimes + 4 context sources, 7 public APIs", "Data collection", "Bhaavya",
        "We wrote two collectors. Crime comes from the three cities' Socrata portals with paging and retries; NYC had "
        "to be pulled one year at a time. Context: NOAA weather, census ACS through Census Reporter, OpenStreetMap "
        "points of interest, and holidays.")
data = [["Source", "Records", "Used for"],
        ["Chicago crimes (Socrata)", f"{ST['chicago']['raw_records']:,}", "crime counts, 32 offense labels"],
        ["NYPD complaints (Socrata)", f"{ST['nyc']['raw_records']:,}", "crime counts, 70 offense labels"],
        ["Seattle SPD offenses (Socrata)", f"{ST['seattle']['raw_records']:,}", "crime counts, NIBRS codes"],
        ["NOAA GHCN-Daily weather", "7,671", "temperature, rain, snow"],
        ["ACS 2020–24 census (4,154 tracts)", "4,154", "income, poverty, vacancy, race shares"],
        ["OpenStreetMap points of interest", "47,298", "bars, transit, schools, parks …"],
        ["U.S. public holidays", "117", "calendar effects"]]
table(s, 0.6, 1.65, 12.1, data, col_w=[4.6, 2.0, 5.5], size=15, row_h=0.5)
text(s, 0.6, 6.25, 12, 0.5, f"Total: {recs:,} crime records, Jan 2019 – Dec 2025; 325 MB raw snapshots stored for "
                            "reproducibility.", size=15, color=MUTED)

# 5 ------------------------------------------------------------------------------- preprocessing
s = new("Preprocessing: from raw records to a cell-week panel", "Data preprocessing", "Bhaavya",
        "Main issues: Seattle redacts 82 thousand locations, Chicago has 28 thousand missing coordinates, the cities "
        "use different offense labels, and many cells are mostly zero. We built a shared 12-category taxonomy, a 500 "
        "m grid, weekly counts, and joined context by week and by nearest census tract.")
steps = [("Clean", "duplicates, bad dates,\nmissing / redacted /\nout-of-city coordinates"),
         ("Unify", "130 offense labels →\n12 shared categories"),
         ("Grid", "500 m cells, Mon–Sun\nweeks, drop cells with\n<10 crimes in 7 years"),
         ("Integrate", "weather & holidays by\nweek; POIs by cell;\nnearest census tract"),
         ("Label", "next-week count;\nincome tercile and\nmajority group per cell")]
for i, (h, b) in enumerate(steps):
    x = 0.6 + i * 2.48
    box(s, x, 1.8, 2.2, 2.5, fill=PALE)
    text(s, x + 0.15, 1.95, 1.9, 0.5, h, size=20, bold=True, color=ACCENT)
    text(s, x + 0.15, 2.5, 1.95, 1.8, b.split("\n"), size=14)
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.22), Inches(2.9), Inches(0.24), Inches(0.3))
        a.fill.solid()
        a.fill.fore_color.rgb = MUTED
        a.line.fill.background()
data = [["After preprocessing", "Chicago", "NYC", "Seattle"],
        ["Clean crime records", *(f"{ST[c]['clean_records']:,}" for c in C3)],
        ["Cells × labeled weeks", *(f"{ST[c]['active_cells']:,} × 359" for c in C3)],
        ["Share of zero cell-weeks", *(pct(ST[c]['zero_label_share']) for c in C3)]]
table(s, 0.6, 4.7, 12.1, data, col_w=[4.6, 2.5, 2.5, 2.5], size=15, row_h=0.45)

# 6 ------------------------------------------------------------------------------- EDA
s = new("What the data says before modeling", "Exploratory analysis", "Bhaavya",
        "Three findings shaped the model. Crime persists week to week, which motivates self-excitation. It is "
        "concentrated, so hotspot metrics fit. And low-income cells record about twice as much crime, so an "
        "accuracy-only ranking will flag them disproportionately.")
cards = [("0.77–0.89", "correlation of next week's count with the 4-week average → self-exciting model"),
         ("21–34%", "of crime in the top 5% of cells → evaluate hit rate and PAI of flagged cells"),
         ("1.7–3.9×", "more weekly crime in cells with a bar → points of interest in the background"),
         ("1.6–2.3×", "more recorded crime in low- than high-income cells → fairness risk"),
         ("−14% / −4% / +18%", "change 2019→2020 (Chicago / NYC / Seattle) → drift; split by time")]
for i, (big, small) in enumerate(cards):
    col, row = i % 3, i // 3
    x, y = 0.6 + col * 4.1, 1.7 + row * 2.55
    box(s, x, y, 3.85, 2.3, fill=PALE)
    text(s, x + 0.25, y + 0.2, 3.5, 0.7, big, size=30, bold=True, color=ACCENT)
    text(s, x + 0.25, y + 1.0, 3.4, 1.2, small, size=15)

# 7 ------------------------------------------------------------------------------- model
s = new("Our model: a spatio-temporal Hawkes process on the grid", "Method", "Aditya",
        "Each cell's expected count is a background rate plus excitation from its own recent crimes plus a smaller "
        "term from its neighbors. The background is log-linear in a 52-week endemic level, census, POI, weather and "
        "calendar features. The kernel decays geometrically over 52 weeks. This follows Mohler 2011, adapted to "
        "weekly grid counts.")
box(s, 0.6, 1.65, 12.1, 1.35, fill=PALE)
text(s, 0.9, 1.75, 11.6, 1.2, [
    [("λ", {"bold": True}), ("i,t+1", {"sub": True}), ("  =  ", {}), ("μ", {"bold": True, "color": ACCENT}),
     ("i,t", {"sub": True}), ("  +  θ", {}), ("self", {"sub": True}), (" Σ", {}), ("k", {"sub": True}),
     (" g", {}), ("k", {"sub": True}), (" Y", {}), ("i,t−k", {"sub": True}), ("  +  θ", {}), ("nbr", {"sub": True}),
     (" Σ", {}), ("k", {"sub": True}), (" g", {}), ("k", {"sub": True}), (" Y", {}), ("N(i),t−k", {"sub": True})],
    [("μ", {"color": ACCENT, "bold": True}), ("i,t", {"sub": True}), (" = exp(β·x", {}), ("i,t", {"sub": True}),
     (")        g", {}), ("k", {"sub": True}), (" = (1−r) r", {}), ("k", {"sup": True}),
     (" / (1−r", {}), ("K", {"sup": True}), (")   (sums to 1 over K = 52 weeks)", {})]], size=24,
     align=PP_ALIGN.CENTER)
cols = [("Background μ", ACCENT, "Long-run risk from the cell's 52-week level, census (income, poverty, vacancy, "
                                 "race shares), points of interest, last week's weather, holidays, season."),
        ("Self-excitation", BLUE, "Each crime raises the cell's rate for the following weeks; θ_self is the "
                                  "expected number of follow-on crimes, r sets how fast it fades."),
        ("Neighbor spread", INK, "Crime in the 8 surrounding cells adds θ_nbr per event, capturing spatial "
                                 "near-repeat spillover across cell edges.")]
for i, (h, c, b) in enumerate(cols):
    x = 0.6 + i * 4.1
    text(s, x, 3.35, 3.8, 0.5, h, size=20, bold=True, color=c)
    text(s, x, 3.85, 3.8, 2.6, b, size=16)
text(s, 0.6, 6.25, 12, 0.5, "Count model: Y ~ Poisson(λ). Forecasts use data up to week t only. Based on Mohler et "
                            "al. (2011, 2015).", size=14, color=MUTED)

# 8 ------------------------------------------------------------------------------- EM
s = new("Fitting by Expectation–Maximization, written from scratch in NumPy", "Algorithm", "Aditya",
        "We fit it with EM. The hidden variable is whether each crime is a background event or an offspring of an "
        "earlier crime. The E-step splits the counts; the M-step has closed forms for the branching ratios, a 1-D "
        "search for the decay, and a penalized Poisson regression for the background. The code is about 150 lines "
        "of NumPy and is in the report appendix.")
cols = [("E-step", "For every cell-week, split the observed count y into\n• background part  y·μ/λ\n• offspring of "
                   "own past crime  y·θ_self·φ/λ\n• offspring of neighbors  y·θ_nbr·φ_N/λ"),
        ("M-step", "• θ = expected offspring ÷ exposure (closed form)\n• decay r: 1-D search of the observed "
                   "likelihood (ECME step)\n• β: Poisson regression on the background part, minus the fairness penalty "
                   "(L-BFGS)")]
for i, (h, b) in enumerate(cols):
    x = 0.6 + i * 4.25
    box(s, x, 1.7, 4.0, 3.7, fill=PALE)
    text(s, x + 0.25, 1.85, 3.6, 0.5, h, size=22, bold=True, color=ACCENT)
    text(s, x + 0.25, 2.45, 3.6, 3, b.split("\n"), size=15, spacing=1.15)
pic(s, FIG / "em_convergence.png", 9.2, 1.75, w=3.7)
text(s, 9.2, 4.2, 3.7, 1.2, "Log-likelihood rises at every iteration (150 iterations).", size=13, color=MUTED)
fit = S["params"]
text(s, 0.6, 5.7, 12.2, 1.2, [[("Learned (accuracy-only fit): ", {"bold": True}),
                               ("θ_self = " + " / ".join(f2(fit[c]["Hawkes"]["theta_self"]) for c in C3) +
                                ",  θ_nbr = " + " / ".join(f"{fit[c]['Hawkes']['theta_neighbors']:.3f}" for c in C3) +
                                ",  mean lag = " + " / ".join(f"{fit[c]['Hawkes']['mean_lag_weeks']:.1f}" for c in C3) +
                                " weeks  (Chicago / NYC / Seattle)", {})]], size=16)

# 9 ------------------------------------------------------------------------------- fairness
s = new("How fairness is enforced inside the model", "Fairness penalty", "Aditya",
        "This answers the feedback on our intermediate report. Fairness is not only measured afterwards; it is in "
        "the objective. In the background M-step we minimize the negative log-likelihood plus eta times the squared "
        "log-gap between each income group's average predicted intensity and the city average. eta = 0 is the plain "
        "model. As eta grows, the model shifts background risk so low-income cells stop being flagged out of "
        "proportion. We pick eta without touching test data: the smallest eta where, in the last training year "
        "2023, low-income cells get no larger share of flags than their share of crime.")
box(s, 0.6, 1.65, 12.1, 1.5, fill=PALE)
text(s, 0.9, 1.75, 11.6, 1.4, [
    [("minimize over β:   ", {}), ("− (1/n) Σ (B log μ − μ)", {"bold": True}), ("   +   ", {}),
     ("η · Σ", {"bold": True, "color": ACCENT}), ("g", {"sub": True, "color": ACCENT}),
     (" ( log m", {"bold": True, "color": ACCENT}), ("g", {"sub": True, "color": ACCENT}),
     (" − log m )²", {"bold": True, "color": ACCENT})],
    [("background Poisson likelihood (E-step weights B)", {"size": 15, "color": MUTED}),
     ("        g = low, mid, high income;  m_g = mean predicted λ in group g;  m = city mean", {"size": 15, "color": MUTED})]],
     size=24, align=PP_ALIGN.CENTER)
bullets(s, 0.6, 3.5, 7.3, 3.3, [
    [("Where: ", {"bold": True}), ("inside every EM M-step for the background coefficients β, with its exact "
                                   "gradient (so it changes the fitted model, not a post-hoc re-ranking).", {})],
    [("Effect: ", {"bold": True}), ("η = 0 is the maximum-likelihood model; larger η moves predicted risk between "
                                    "income groups toward parity.", {})],
    [("Choosing η without test data: ", {"bold": True}), ("the smallest η on our grid {0 … 5} whose flags for the last "
                                                         "training year (2023) give low-income cells no more than "
                                                         "their share of recorded crime.", {})],
    [("Idea from ", {"bold": True}), ("Mohler et al. (2018), penalized likelihood for accuracy vs. fairness.", {})],
], size=16, gap=6)
box(s, 8.3, 3.55, 4.4, 2.9, fill=INK)
text(s, 8.55, 3.7, 4.0, 2.7, [[("Chosen η", {"bold": True, "color": RGBColor(0xE8, 0x9B, 0x8C)})],
                              *[[(f"{c.upper() if c == 'nyc' else c.title()}:  ", {"color": RGBColor(255, 255, 255)}),
                                 (f"η = {ef[c]:g}", {"bold": True, "color": RGBColor(255, 255, 255)})] for c in C3],
                              [("Low/high flag ratio", {"bold": True, "color": RGBColor(0xE8, 0x9B, 0x8C)})],
                              *[[(f"{hw[c]['FlagRatio_low_high']:.2f}× → {fh[c]['FlagRatio_low_high']:.2f}×",
                                  {"color": RGBColor(255, 255, 255)})] for c in C3]], size=16)

# 10 ------------------------------------------------------------------------------ setup
s = new("Experimental setup", "Evaluation", "Bhaavya",
        "We compare against four baselines on three cities, train on 2019 to 2023 and forecast every week of 2024 "
        "and 2025 one step ahead. All models see the same information.")
data = [["Model", "What it does"],
        ["Historical average", "mean of the last 4 weeks in the cell"],
        ["KDE hotspots", "Gaussian kernel smoothing of the last 52 weeks; bandwidth tuned on training weeks"],
        ["XGBoost (Poisson)", "400 trees on lags, rolling means, neighbor counts, census, POIs, weather, calendar"],
        ["LSTM", "16-week sequence of own and neighbor counts + same side features; Poisson loss (PyTorch)"],
        ["Hawkes (ours, η = 0)", "self-exciting point process, EM in NumPy"],
        ["Fair Hawkes (ours)", "same model with the fairness penalty, η chosen on 2023 (last training year)"]]
table(s, 0.6, 1.65, 12.1, data, col_w=[3.3, 8.8], size=15, row_h=0.5, bold_rows=(5, 6))
text(s, 0.6, 5.4, 12.1, 1.4, ["Train 2019–2023 · test 2024–2025 (104 weekly forecasts per cell) · top 10% of cells "
                              "flagged each week.",
                              "Metrics: MAE, RMSE, Poisson deviance, hit rate, PAI (hit rate ÷ area share), flag "
                              "ratio and over-flagging by income group."], size=15, color=MUTED)

# 11 ------------------------------------------------------------------------------ accuracy
s = new("Accuracy: our Hawkes model is on par with XGBoost and LSTM", "Results", "Bhaavya",
        "Bars show MAE relative to the historical average. Our Hawkes model and XGBoost are the two best in every "
        "city, both about three to six percent better than the moving average. The fair version gives up some MAE "
        "because it moves predicted counts between groups.")
pic(s, FIG / "accuracy.png", 0.5, 1.55, w=12.3)
data = [["Test MAE", "Hist. avg", "KDE", "XGBoost", "LSTM", "Hawkes", "Fair Hawkes"]] + \
       [[{"chicago": "Chicago", "nyc": "NYC", "seattle": "Seattle"}[c],
         *(f"{T[m][c]['MAE']:.3f}" for m in ["HistAvg", "KDE", "XGBoost", "LSTM", "Hawkes", "FairHawkes"])] for c in C3]
table(s, 0.6, 5.25, 12.1, data, size=14, row_h=0.4)

# 12 ------------------------------------------------------------------------------ hotspots
s = new("Hotspot quality: hit rate and PAI of the flagged 10%", "Results", "Bhaavya",
        "For patrol planning what matters is how much of next week's crime falls in the flagged cells. Here all "
        "learned models are close; the fairness penalty costs between half a point and one and a half points of hit rate.")
data = [["Hit rate (PAI)", "Chicago", "NYC", "Seattle"]] + \
       [[{"HistAvg": "Historical average", "KDE": "KDE hotspots", "XGBoost": "XGBoost", "LSTM": "LSTM",
          "Hawkes": "Hawkes (ours)", "FairHawkes": "Fair Hawkes (ours)"}[m],
         *(f"{pct(T[m][c]['HitRate'])}  ({T[m][c]['PAI']:.2f})" for c in C3)]
        for m in ["HistAvg", "KDE", "XGBoost", "LSTM", "Hawkes", "FairHawkes"]]
table(s, 0.6, 1.7, 8.0, data, col_w=[2.9, 1.7, 1.7, 1.7], size=15, row_h=0.55, bold_rows=(5, 6))
box(s, 9.0, 1.7, 3.7, 3.85, fill=PALE)
text(s, 9.25, 1.85, 3.3, 3.6, [[("Reading it", {"bold": True, "color": ACCENT})],
                               "Flagging 10% of Seattle's cells captures about half of next week's crime (PAI ≈ 5).",
                               "", "Chicago's crime is more spread out, so the same budget captures about a third.",
                               "", "Fairness costs: " + " / ".join(
                                   f"{100 * (fh[c]['HitRate'] - hw[c]['HitRate']):+.1f}" for c in C3) + " points."],
     size=15)

# 13 ------------------------------------------------------------------------------ tradeoff
s = new("The accuracy–fairness trade-off", "Results", "Bhaavya",
        "Each curve sweeps eta. Moving left means flags are spread more evenly between low- and high-income cells; "
        "moving down means a lower hit rate. The curves are flat at first: we can cut the disparity substantially "
        "for a small loss in hit rate. Grey markers are baselines; they all sit at the accuracy-only end.")
pic(s, FIG / "tradeoff.png", 0.45, 1.5, w=12.4)
text(s, 0.6, 5.55, 12.1, 1.3, [
    [("Flag ratio (low vs high income), accuracy-only → fair:  ", {"bold": True}),
     ("   ".join(f"{c.upper() if c == 'nyc' else c.title()} {hw[c]['FlagRatio_low_high']:.2f}× → "
                f"{fh[c]['FlagRatio_low_high']:.2f}×" for c in C3), {})],
    [("Hit-rate cost:  ", {"bold": True}),
     ("   ".join(f"{c.upper() if c == 'nyc' else c.title()} {100 * (fh[c]['HitRate'] - hw[c]['HitRate']):+.1f} pts"
                for c in C3), {})],
    [("Over-flagging of low-income cells (flag share ÷ crime share):  ", {"bold": True}),
     ("   ".join(f"{c.upper() if c == 'nyc' else c.title()} {hw[c]['OverFlag_low']:.2f} → "
                f"{fh[c]['OverFlag_low']:.2f}" for c in C3) + "   (1 = in proportion)", {})]], size=15)

# 14 ------------------------------------------------------------------------------ shares
s = new("Who gets flagged: share of flags vs. share of crime", "Results", "Aditya",
        "Light bars are each income group's share of recorded crime. The accuracy-only model gives low-income cells "
        "a larger share of the flags than of the crime. With the penalty, the flag share of low-income cells moves "
        "to roughly its crime share.")
pic(s, FIG / "flag_shares.png", 0.45, 1.5, w=12.4)
text(s, 0.6, 5.35, 12.1, 1.5, [
    [("Over-flagging of low-income cells (flag share ÷ crime share):  ", {"bold": True}),
     ("   ".join(f"{c.upper() if c == 'nyc' else c.title()} {hw[c]['OverFlag_low']:.2f} → "
                f"{fh[c]['OverFlag_low']:.2f}" for c in C3), {})],
    "A value of 1 means low-income cells are flagged exactly in proportion to their recorded crime."], size=15)

# 15 ------------------------------------------------------------------------------ prototype
s = new("Prototype: interactive forecast map (Flask + Leaflet)", "Demo", "Bhaavya",
        "The prototype shows every city's forecasts for each test week. You can switch between the accuracy-only "
        "and fair model, show only the flagged cells, and click a cell to see its forecast split into background, "
        "self-excitation and neighbor parts. A live demo follows if time allows.")
pic(s, FIG / "app_screenshot.png", 0.6, 1.5, h=5.2)
bullets(s, 9.3, 1.6, 3.6, 5, ["Pick a city and any test week (2024–2025)",
                              "Switch Hawkes / Fair Hawkes / actual counts",
                              "Show only the top-10% flagged cells",
                              "Bars: share of each income group flagged this week",
                              "Click a cell: forecast = background + self + neighbors"], size=15, gap=10)

# 16 ------------------------------------------------------------------------------ discussion
s = new("Discussion and limitations", "Discussion", "Bhaavya",
        "The key points: the Hawkes model is as accurate as XGBoost while being interpretable; fairness can be "
        "bought cheaply in hit rate but costs more in MAE. Limitations: recorded crime is not true crime, census "
        "and OSM are recent snapshots, Seattle redacts sensitive offenses, and we only used income groups in the "
        "penalty.")
bullets(s, 0.6, 1.6, 6.0, 5, [
    [("Self-excitation is real: ", {"bold": True}), ("each crime brings about " +
                                                    " / ".join(f2(fit[c]["Hawkes"]["theta_self"]) for c in C3) +
                                                    " follow-on crimes in the same cell, fading over about two months.", {})],
    [("Interpretable ≈ accurate: ", {"bold": True}), ("our model ties XGBoost on MAE and hit rate with a handful "
                                                       "of parameters.", {})],
    [("Fairness is cheap for ranking, costly for counts: ", {"bold": True}),
     ("hit rate falls only 0.6–1.5 points, while MAE rises because counts are shifted between groups.", {})],
], size=17)
bullets(s, 6.9, 1.6, 5.9, 5, [
    [("Labels are recorded crime, ", {"bold": True}), ("not true crime; enforcement bias stays in the data.", {})],
    [("Static context: ", {"bold": True}), ("census and OSM are single recent snapshots.", {})],
    [("Seattle redacts ", {"bold": True}), ("82,572 locations (sex offenses, homicides).", {})],
    [("Parity target is a choice: ", {"bold": True}), ("we penalize income groups; race groups are too unbalanced "
                                                      "in Seattle (6 majority-Black cells).", {})],
], size=17)

# 17 ------------------------------------------------------------------------------ conclusion
s = new("Conclusions and limitations", "Summary", "Both",
        "To sum up: a full pipeline from 7 APIs to a 2-million-row panel, our own Hawkes EM with a fairness penalty, "
        "a fair comparison with four baselines in three cities, and a working prototype.")
bullets(s, 0.6, 1.6, 12, 4, [
    [("Data: ", {"bold": True}), (f"{recs / 1e6:.2f} M crimes from 3 cities fused with weather, census, POIs and "
                                  f"holidays into {rows / 1e6:.2f} M cell-weeks.", {})],
    [("Model: ", {"bold": True}), ("a spatio-temporal Hawkes process with covariate background, fitted by our own "
                                   "EM code, " + " / ".join(f"{mae_gain(c):.1f}%" for c in C3) +
                                   " lower MAE than the historical average.", {})],
    [("Fairness inside the objective: ", {"bold": True}), ("the penalty cuts the low/high-income flag ratio from " +
                                                          " / ".join(f"{hw[c]['FlagRatio_low_high']:.1f}×" for c in C3)
                                                          + " to " + " / ".join(
        f"{fh[c]['FlagRatio_low_high']:.1f}×" for c in C3) + " for " + " / ".join(f"{-h:.1f}" for h in [100 * (fh[c]['HitRate'] - hw[c]['HitRate']) for c in C3]) + " points of hit rate.", {})],
    [("Limitations: ", {"bold": True}), ("labels are recorded crime, not true crime; census and OSM are single "
                                         "snapshots; Seattle redacts 82,572 locations.", {})],
    [("Future work: ", {"bold": True}), ("penalize several group definitions at once, add events and 311 calls, and "
                                         "daily forecasts for violent crime.", {})],
], size=18, gap=12)

# 18 ------------------------------------------------------------------------------ team
s = new("Team contributions", "Team", "Bhaavya",
        "We split the work evenly. Aditya led the crime data and the Hawkes model; Bhaavya led the context data, "
        "baselines and prototype. We wrote the report and slides together.")
data = [["", "Aditya Mittal", "Bhaavya Koneru"],
        ["Data", "crime collectors (3 portals), cleaning, taxonomy, grid", "context collectors (weather, census, POIs, "
                                                                          "holidays), integration"],
        ["Modeling", "Hawkes EM in NumPy, fairness penalty, η selection", "baselines: hist. avg, KDE, XGBoost, LSTM"],
        ["Evaluation", "trade-off sweep, fairness analysis", "metrics, accuracy and hotspot analysis"],
        ["Prototype", "forecast export for the map", "Flask + Leaflet web app"],
        ["Writing", "proposal, reports, slides (shared)", "proposal, reports, slides (shared)"]]
table(s, 0.6, 1.7, 12.1, data, col_w=[2.0, 5.05, 5.05], size=15, row_h=0.62)

# 19 ------------------------------------------------------------------------------ thanks
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, W, 7.5, fill=INK)
text(s, 1.0, 2.2, 11, 1.2, "Thank you — questions?", size=48, bold=True, color=RGBColor(255, 255, 255))
text(s, 1.0, 3.6, 11.3, 2.8, [
    "Key references: Mohler et al., JASA 2011 · Mohler et al., JASA 2015 · Mohler et al., IEEE SMC 2018 · "
    "Lum & Isaac, Significance 2016 · Wang et al., KDD 2016",
    "", "Code & data: github.com/mittaladitya17/fair-crime-forecasting",
    "Live demo: mittaladitya17.github.io/fair-crime-forecasting"], size=17, color=RGBColor(0xCC, 0xCC, 0xCC))
s.notes_slide.notes_text_frame.text = "[Both] Thank you. We are happy to take questions."

DROP = {"What the data says before modeling", "Experimental setup", "Hotspot quality: hit rate and PAI of the flagged 10%",
        "Who gets flagged: share of flags vs. share of crime", "Discussion and limitations", "Team contributions"}
lst = prs.slides._sldIdLst
for sld, sid in list(zip(prs.slides, list(lst))):
    if any(sh.has_text_frame and sh.text_frame.text in DROP for sh in sld.shapes):
        prs.part.drop_rel(sid.rId)
        lst.remove(sid)
for n, sld in enumerate(prs.slides, 1):
    for sh in sld.shapes:
        if sh.has_text_frame and sh.left == Inches(12.1) and sh.text_frame.text.isdigit():
            sh.text_frame.paragraphs[0].runs[0].text = str(n)
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
