"""Fill the course's ACM Word template (sample_report.docx) with the final report.

Reads results/summary.json, data/processed/stats.json and eda.json, results/figures/*.png and
src/hawkes.py (for the code appendix). Writes ../CSE881_Final_Report.docx.
"""
import copy
import json
import re
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
TOP = ROOT.parent
S = json.loads((ROOT / "results" / "summary.json").read_text())
ST = json.loads((ROOT / "data" / "processed" / "stats.json").read_text())
EDA = json.loads((ROOT / "data" / "processed" / "eda.json").read_text())
FIG = ROOT / "results" / "figures"
OUT = TOP / "CSE881_Final_Report.docx"
REPO_URL = "https://github.com/mittaladitya17/fair-crime-forecasting"
SITE_URL = "https://mittaladitya17.github.io/fair-crime-forecasting/"

C3 = ["chicago", "nyc", "seattle"]
CN = {"chicago": "Chicago", "nyc": "NYC", "seattle": "Seattle"}
T, EF, P = S["table"], S["eta_fair"], S["params"]
MODELS = ["HistAvg", "KDE", "XGBoost", "LSTM", "Hawkes", "FairHawkes"]
ML = {"HistAvg": "Historical avg.", "KDE": "KDE hotspots", "XGBoost": "XGBoost", "LSTM": "LSTM",
      "Hawkes": "Hawkes (ours)", "FairHawkes": "Fair Hawkes (ours)"}
recs = sum(ST[c]["raw_records"] for c in C3)
clean = sum(ST[c]["clean_records"] for c in C3)
rows = sum(ST[c]["panel_rows"] for c in C3)
cells = sum(ST[c]["active_cells"] for c in C3)


def j(vals, fmt="{:.2f}"):
    return " / ".join(fmt.format(v) for v in vals)


def per(m, k, fmt="{:.2f}", scale=1):
    return j([T[m][c][k] * scale for c in C3], fmt)


hw, fh = T["Hawkes"], T["FairHawkes"]
gain = [100 * (1 - hw[c]["MAE"] / T["HistAvg"][c]["MAE"]) for c in C3]
hit_cost = [100 * (fh[c]["HitRate"] - hw[c]["HitRate"]) for c in C3]
mae_cost = [100 * (fh[c]["MAE"] / hw[c]["MAE"] - 1) for c in C3]

doc = docx.Document(str(TOP / "sample_report.docx"))
body = doc.element.body
els = list(body.iterchildren())
P_ = lambda i: docx.text.paragraph.Paragraph(els[i], doc)  # noqa: E731


def set_text(par, txt, bold=None):
    runs = par.runs
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    if runs:
        runs[0].text = txt
        if bold is not None:
            runs[0].bold = bold
    else:
        r = par.add_run(txt)
        if bold is not None:
            r.bold = bold
    return par


def remove(el):
    el.getparent().remove(el)


# ------------------------------------------------------------------ cover page
set_text(P_(2), "Project Title: Fair and Context-Aware Spatio-Temporal Crime Forecasting Across U.S. Cities")
set_text(P_(5), "     Algorithm Development (with an interactive prototype)", bold=True)
p7 = P_(7)
set_text(p7, "Difficulty Level (choose one): Hard")
set_text(P_(8), "Justification for your rating: ")
set_text(P_(9), "Data collection (1): two scripts pull 5.82 million crime records from three city Socrata APIs "
                "plus weather, census, points of interest and holidays from four more APIs. "
                "Data preprocessing (1): cleaning, a 12-category shared crime taxonomy, 500 m gridding, weekly "
                "aggregation, spatial joins and automated next-week labels for three cities (ground-truth labeling "
                "counted here, following the instructor's feedback). Algorithm (1): a NumPy implementation "
                "of a spatio-temporal Hawkes process with a covariate background and a fairness penalty, fitted by "
                "EM, based on [10, 11, 12]; the code is in Appendix A and the use of AI assistance is described in Section 7. Evaluation (0.5): three city datasets and "
                "four baselines. Prototype (1): interactive Flask + Leaflet forecast map. Total 4.5 points (> 4), "
                "so Hard.")
tbl1, tbl2 = doc.tables[0], doc.tables[1]
ratings = ["3"] * 8
for row, name in zip(tbl1.rows[1:3], ["Aditya Mittal", "Bhaavya Koneru"]):
    row.cells[0].text = name
    for c, v in zip(row.cells[1:], ratings):
        c.text = v
remove(tbl1.rows[3]._tr)
roles = {
    "Aditya Mittal": "Collected the crime data from the Chicago, NYC and Seattle portals; cleaning, the shared crime "
                     "taxonomy, gridding and weekly counts; the Hawkes model, its EM fitting and the fairness penalty "
                     "(AI-assisted, see Section 7); ran the fairness trade-off analysis; co-wrote the proposal, reports and "
                     "slides; presented.",
    "Bhaavya Koneru": "Collected weather, census, point-of-interest and holiday data; data integration, features, "
                      "labels, fairness groups and the time split; exploratory analysis; the four baselines, the "
                      "evaluation metrics and the Flask + Leaflet prototype (AI-assisted, see Section 7); co-wrote the "
                      "proposal, reports and slides; presented.",
}
for row, (name, txt) in zip(tbl2.rows[1:3], roles.items()):
    row.cells[0].text, row.cells[1].text = name, txt
remove(tbl2.rows[3]._tr)
set_text(P_(24), "\tAditya Mittal:   Aditya Mittal   (typed signature, December 13, 2026)")
set_text(P_(28), "\tBhaavya Koneru:   Bhaavya Koneru   (typed signature, December 13, 2026)")
for i in (21, 22, 25, 26, 29, 30, 31, 32):  # fewer blank lines so the cover stays on one page
    remove(els[i])

# ------------------------------------------------------------------ title block
set_text(P_(34), "Fair and Context-Aware Spatio-Temporal Crime Forecasting Across U.S. Cities")
aff = "Dept. of Computer Science and Engineering\nMichigan State University\nEast Lansing, MI, USA"
for a_i, (name, mail) in zip((36, 39), [("Aditya Mittal", "mittala5@msu.edu"), ("Bhaavya Koneru", "konerubh@msu.edu")]):
    if a_i == 39:  # keep the template's column break in front of the second author
        P_(a_i).runs[-1].text = name
    else:
        set_text(P_(a_i), name)
    set_text(P_(a_i + 1), aff)
    set_text(P_(a_i + 2), mail)
for i in (42, 43, 44):
    remove(els[i])
sect = els[47].find(".//" + qn("w:sectPr"))
sect.find(qn("w:cols")).set(qn("w:num"), "2")

# ------------------------------------------------------------------ abstract and keywords
abstract = (
    "Hotspot forecasts help cities decide where to place patrols and services, but models trained on police "
    "records can concentrate attention on neighborhoods that are already heavily policed. We build a weekly crime "
    f"forecasting system for Chicago, New York City and Seattle from {recs / 1e6:.2f} million crime records "
    "(2019–2025) fused with weather, census, point-of-interest and holiday data, giving "
    f"{rows / 1e6:.2f} million cell-weeks on a 500 m grid. Our model is a spatio-temporal Hawkes (self-exciting) "
    "process with a covariate background, implemented in NumPy and fitted by "
    "expectation–maximization. Fairness is enforced inside the fitting: the background step maximizes the "
    "likelihood minus a penalty on the gap in predicted risk between low-, middle- and high-income cells. On "
    f"2024–2025 test data the Hawkes model lowers MAE by {j(gain, '{:.1f}')}% relative to a moving average and "
    "matches XGBoost and an LSTM. Under the penalty, the ratio of low- to high-income flag rates falls from "
    f"{per('Hawkes', 'FlagRatio_low_high')} to {per('FairHawkes', 'FlagRatio_low_high')} (Chicago / NYC / "
    f"Seattle) at a cost of {j([-h for h in hit_cost], '{:.1f}')} points of hit rate. An interactive map shows "
    f"the forecasts: {SITE_URL}")
set_text(P_(49), abstract)
set_text(P_(51), "Crime forecasting; spatio-temporal point processes; Hawkes process; EM algorithm; algorithmic "
                 "fairness; predictive policing; data integration")

# frame on page 1 (ACM permission block): keep, but update the venue line
set_text(P_(61), "Permission to make digital or hard copies of all or part of this work for personal or classroom "
                 "use is granted without fee provided that copies are not made or distributed for profit or "
                 "commercial advantage.")
set_text(P_(62), "CSE 881 Data Mining, Fall 2026, Michigan State University, East Lansing, MI, USA.")
set_text(P_(63), "Final project report, December 13, 2026.")

anchor = docx.text.paragraph.Paragraph(els[99], doc)  # paragraph that closes the two-column section
last = docx.text.paragraph.Paragraph(els[101], doc)  # in the final one-column section (appendix goes here)
remove_list = list(range(52, 60)) + list(range(65, 99))
for i in remove_list:
    remove(els[i])
remove(els[100])
set_text(last, "")
last.style = doc.styles["Normal"]

# ------------------------------------------------------------------ writing helpers
cur = {"anchor": anchor}


def para(runs, style="Normal", align=None, size=None, space_after=None, indent=None, keep=False, before=None):
    p = cur["anchor"].insert_paragraph_before("", style=style)
    segs = [(runs, {})] if isinstance(runs, str) else runs
    for seg, fmt in segs:
        r = p.add_run(seg)
        r.bold = fmt.get("b")
        r.italic = fmt.get("i")
        if fmt.get("sub"):
            r.font.subscript = True
        if fmt.get("sup"):
            r.font.superscript = True
        if fmt.get("mono"):
            r.font.name = "Courier New"
        if size or fmt.get("size"):
            r.font.size = Pt(fmt.get("size", size))
    pf = p.paragraph_format
    if align:
        pf.alignment = align
    if space_after is not None:
        pf.space_after = Pt(space_after)
    if before is not None:
        pf.space_before = Pt(before)
    if indent is not None:
        pf.first_line_indent = Inches(indent)
    if keep:
        pf.keep_with_next = True
    return p


def h1(t):
    return para(t, "Heading 1")


def h2(t):
    return para(t, "Heading 2")


def text(*runs, **kw):
    """Body paragraph; runs: plain strings or (text, fmt) tuples, *x* marks italics."""
    segs = []
    for r in runs:
        if isinstance(r, tuple):
            segs.append(r)
        else:
            for k, part in enumerate(re.split(r"\*", r)):
                if part:
                    segs.append((part, {"i": k % 2 == 1}))
    return para(segs, "Normal", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=kw.get("after", 4))


def eq(*segs):
    return para(list(segs), "Normal", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4, before=2)


def bullet(*runs):
    segs = [("•  ", {})]
    for r in runs:
        segs.extend([r] if isinstance(r, tuple) else [(part, {"i": k % 2 == 1}) for k, part in
                                                      enumerate(re.split(r"\*", r)) if part])
    p = para(segs, "Normal", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2)
    p.paragraph_format.left_indent = Inches(0.15)
    p.paragraph_format.first_line_indent = Inches(-0.12)
    return p


def caption(t):
    return para([(t, {"b": True})], "Normal", align=WD_ALIGN_PARAGRAPH.CENTER, size=8, space_after=6)


def figure(path, width=3.3, cap=None):
    p = para("", "Normal", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2, keep=True)
    p.add_run().add_picture(str(path), width=Inches(width))
    if cap:
        caption(cap)


def set_cell_border(cell, **kw):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge, val in kw.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val.get("val", "single"))
        el.set(qn("w:sz"), str(val.get("sz", 4)))
        el.set(qn("w:color"), val.get("color", "000000"))
        borders.append(el)


def table(data, widths, size=7, cap=None, bold_rows=(), header=True):
    if cap:
        p = caption(cap)
        p.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=len(data), cols=len(data[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for r, row in enumerate(data):
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.width = Inches(widths[c])
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.space_before = Pt(0)
            cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if c == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = cp.add_run(str(val))
            run.font.size = Pt(size)
            run.bold = (header and r == 0) or r in bold_rows
            cp.paragraph_format.keep_with_next = r < len(data) - 1
            edges = {}
            if r == 0:
                edges["top"] = {"sz": 8}
                edges["bottom"] = {"sz": 4}
            if r == len(data) - 1:
                edges["bottom"] = {"sz": 8}
            if edges:
                set_cell_border(cell, **edges)
    cur["anchor"]._p.addprevious(t._tbl)
    spacer = para("", "Normal", space_after=4)
    spacer.paragraph_format.line_spacing = Pt(6)
    return t


def algorithm():
    """Pseudocode box for the penalized EM fit."""
    steps = [
        ("Algorithm 1. EM for the fairness-penalized Hawkes model", 0, True),
        ("Input: counts Y, neighbor sums YN, covariates x, income groups g, penalty η", 0, False),
        ("Output: β, θs, θn, r", 0, False),
        ("1:  β ← (log(0.3 · mean of Y), 0, …, 0);  θs ← 0.6;  θn ← 0.05;  r ← 0.8", 0, False),
        ("2:  repeat 150 times, over training cell-weeks (i,t) with y = Y[i,t+1]:", 0, False),
        ("3:  φ ← Σk gk(r) Y[i,t−k];   φN ← Σk gk(r) YN[i,t−k]", 1, False),
        ("μ ← exp(β·x);   λ ← μ + θs φ + θn φN", 2, False),
        ("E-step:  B ← y μ/λ;  Os ← y θs φ/λ;  On ← y θn φN/λ", 1, False),
        ("4:  M-step:  r ← argmax of Σ (y log λ(r) − λ(r));  recompute φ, φN", 1, False),
        ("5:  θs ← Σ Os / Σ φ;  θn ← Σ On / Σ φN", 1, False),
        ("6:  β ← argmin of −(1/n) Σ (B log μ − μ) + η Σg (log mg − log m)²", 1, False),
        ("by L-BFGS; mg, m: group and city means of μ + θs φ + θn φN", 2, False),
        ("7:  forecast λ[i,t+1] for the test weeks; flag the top 10% of cells each week", 0, False),
    ]
    for k, (line, depth, bold) in enumerate(steps):
        p = para([(line, {"b": bold})], "Normal", size=7.5, space_after=0 if k < len(steps) - 1 else 6,
                 keep=k < len(steps) - 1)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(0.17 * (depth + 1))
        p.paragraph_format.first_line_indent = Inches(-0.17)
        edges = {0: ["top", "bottom"], len(steps) - 1: ["bottom"]}.get(k, [])
        if edges:
            b = OxmlElement("w:pBdr")
            for e in edges:
                el = OxmlElement(f"w:{e}")
                for a, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "000000")):
                    el.set(qn(f"w:{a}"), v)
                b.append(el)
            pPr = p._p.get_or_add_pPr()
            ref = next((pPr.find(qn(t)) for t in ("w:shd", "w:tabs", "w:spacing", "w:ind", "w:jc")
                        if pPr.find(qn(t)) is not None), None)
            ref.addprevious(b) if ref is not None else pPr.append(b)


def error_analysis():
    A = {c: json.loads((ROOT / "results" / f"analysis_{c}.json").read_text()) for c in C3}
    each = lambda f, fmt="{:.2f}": j([f(A[c]) for c in C3], fmt)  # noqa: E731
    h2("Error Analysis")
    text("*Why does the model make mistakes?* Even a perfect forecast of the rate λ would miss the exact count, because "
         "counts vary randomly around their rate. If the counts were Poisson with the forecast rates, the expected MAE "
         f"would be {each(lambda a: a['poisson_floor'])}. The actual MAE is {each(lambda a: a['MAE'])}, so about "
         f"{each(lambda a: 100 * a['poisson_floor'] / a['MAE'], '{:.0f}')}% of it is what chance alone would produce. "
         "This helps explain why all learned models end up so close together. The squared errors are "
         f"{each(lambda a: a['dispersion'], '{:.1f}')} times what a Poisson model expects, so counts are burstier than "
         "the model assumes; a negative binomial likelihood may describe them better. Table 7 shows that the gap "
         "above the Poisson level grows with how busy a cell is. Quiet cells are close to it, but hard in relative terms: their "
         "counts are mostly zeros and ones.")
    lv = ["quiet (bottom 50%)", "middle (50-90%)", "busy (top 10%)"]
    table([["MAE / Poisson level", "Chicago", "NYC", "Seattle"]] + [
        [k.capitalize().replace("50-90", "50–90"), *(f"{A[c]['by_level'][k]['MAE']:.2f} / {A[c]['by_level'][k]['floor']:.2f}" for c in C3)] for k in lv]
        + [["Share of error, busy", *(f"{100 * A[c]['by_level'][lv[2]]['error_share']:.0f}%" for c in C3)]],
        [1.2, 0.7, 0.7, 0.7], cap="Table 7. Hawkes test error by how busy a cell was in training.")
    text("*Which inputs matter?* We refitted the Hawkes model without one input at a time (Table 8). Removing weather, "
         "census, points of interest and holidays changes MAE by at most 0.1%, and removing the neighbor term by at most "
         "0.2%. Removing the 52-week level costs 0.3–0.5%, because the own-cell kernel can partly replace it. A "
         "cell's own history already reflects its places and population, so the context adds almost nothing to "
         "accuracy. The income data are still needed to define the groups and for the fairness penalty.")
    ab = [("Full model", "full"), ("No context covariates", "no_context"), ("No neighbor term", "no_neighbors"),
          ("No 52-week level", "no_longrun")]
    table([["MAE (hit rate)", "Chicago", "NYC", "Seattle"]] + [
        [n, *(f"{A[c]['ablation'][k]['MAE']:.3f} ({100 * A[c]['ablation'][k]['HitRate']:.1f}%)" for c in C3)]
        for n, k in ab], [1.1, 0.75, 0.75, 0.75], cap="Table 8. Ablations of the Hawkes model (η = 0).")
    text("*Why does Fair Hawkes lose count accuracy?* The penalty lowers forecasts in low-income cells (Seattle: "
         f"{A['seattle']['by_income']['low']['hawkes']:.2f} to {A['seattle']['by_income']['low']['fair']:.2f} crimes per "
         f"cell-week, actual {A['seattle']['by_income']['low']['actual']:.2f}) and raises them in high-income cells "
         f"({A['seattle']['by_income']['high']['hawkes']:.2f} to {A['seattle']['by_income']['high']['fair']:.2f}, actual "
         f"{A['seattle']['by_income']['high']['actual']:.2f}). Most of the added error is in high-income cells, where MAE "
         f"rises from {each(lambda a: a['by_income']['high']['MAE'])} to "
         f"{each(lambda a: a['by_income']['high']['MAE_fair'])}. The city total is also over-predicted, by "
         f"{each(lambda a: 100 * (a['total_ratio']['fair'] - 1), '{:.0f}')}%. As a remedy we scaled all fair forecasts by "
         "one factor per city, learned on 2023. This leaves the flags unchanged and lowers MAE from "
         f"{each(lambda a: a['MAE_fair'], '{:.3f}')} to {each(lambda a: a['fair_rescaled']['MAE'], '{:.3f}')}, which removes "
         f"{each(lambda a: 100 * (a['MAE_fair'] - a['fair_rescaled']['MAE']) / (a['MAE_fair'] - a['MAE']), '{:.0f}')}% of "
         "the extra error. The rest is the cost of moving predicted risk between groups. The other tables use the "
         "unscaled forecasts.")


# ================================================================== 1 INTRODUCTION
h1("Introduction")
text("Crime is not spread evenly over a city. A small share of street segments and blocks account for a large "
     "share of incidents, and crimes such as burglary and shootings are followed by more crimes nearby within days "
     "or weeks (the near-repeat effect) [10]. Police departments and city agencies therefore use hotspot forecasts "
     "to decide where to send patrols, outreach workers or lighting improvements. Data mining fits this problem "
     "well: large open incident logs are available, and the patterns of interest (clustering, recurrence, links "
     "with places and weather) can be learned from data.")
text("Two things make the task hard. First, the data are heterogeneous. Each city publishes its incidents in its "
     "own schema and offense vocabulary, with missing or deliberately hidden locations, and the useful context "
     "(weather, census, points of interest, holidays) lives in other sources at other resolutions. Second, the "
     "labels are *recorded* crime, which depends on where police already look. A model trained only for accuracy "
     "learns to flag the neighborhoods that generate the most records. These are often low-income areas, and "
     "acting on the flags produces still more records there, a feedback loop documented by Lum and Isaac [14] and "
     "Ensign et al. [15].")
text(f"In this project we collect {recs / 1e6:.2f} million crime records from the open-data portals of Chicago, "
     "New York City and Seattle and fuse them with four context sources into a cell-by-week panel on a 500 m grid. "
     "We then implement a spatio-temporal Hawkes process, a self-exciting point process in which each "
     "crime temporarily raises the expected crime in its own cell and in neighboring cells, on top of a background "
     "rate driven by census, points of interest, weather and the calendar. We fit it by expectation–maximization "
     "(EM) [13, 16]. To answer the question of how fairness is *enforced*, not just measured, we add a fairness "
     "penalty to the background M-step, following the penalized-likelihood idea of Mohler et al. [12]. The penalty "
     "shrinks the gap in predicted risk between low-, middle- and high-income cells, and one parameter η sets "
     "the strength of this trade-off.")
text(f"Our Hawkes model lowers test MAE by {j(gain, '{:.1f}')}% (Chicago / NYC / Seattle) relative to a 4-week "
     "moving average, is on par with XGBoost and an LSTM, and has only a few interpretable parameters. "
     "The fairness penalty cuts the ratio between low- and high-income flag rates from "
     f"{per('Hawkes', 'FlagRatio_low_high')} to {per('FairHawkes', 'FlagRatio_low_high')} while hit rate falls "
     f"by {j([-h for h in hit_cost], '{:.1f}')} percentage points. The main contributions are:")
bullet("an automated pipeline that collects and integrates seven public sources for three cities into a "
       f"{rows / 1e6:.2f}-million-row cell-week dataset with next-week labels and fairness group labels;")
bullet("a NumPy implementation of a grid-based spatio-temporal Hawkes process with covariates, "
       "fitted by EM (Appendix A);")
bullet("an in-model fairness penalty with an exact gradient, and a rule for choosing its weight from the last "
       "training year;")
bullet("a comparison with four baselines on three cities using accuracy, hotspot and fairness metrics, and an "
       "interactive web map of the forecasts.")
text("Section 2 reviews related work, Section 3 states the problem, Section 4 describes the data and methods, "
     "Section 5 reports the experiments, Section 6 concludes, and Section 7 describes how AI assistance was used.")

# ================================================================== 2 RELATED WORK
h1("Related Work")
text("*Hotspot mapping.* The classic approach maps where crime happened recently and assumes it will happen there "
     "again. Kernel density estimation (KDE) of past incidents is the most common method and was found among "
     "the most accurate retrospective methods by Chainey et al. [17]. Our historical-average and KDE baselines "
     "represent this family.")
text("*Self-exciting point processes.* Mohler et al. [10] adapted the epidemic-type aftershock model from "
     "seismology to burglary in Los Angeles. In their model the crime rate is a background rate plus a sum of "
     "triggering kernels around past events, fitted by an EM algorithm that treats the branching structure as "
     "hidden [16]. A grid version of the model was used in randomized field trials and outperformed analysts' "
     "hotspot maps [11]. Reinhart [18] reviews these models and their extensions. We follow the grid formulation "
     "of [11] but use weekly counts, a log-linear background with census, point-of-interest, weather and "
     "calendar covariates, and a separate neighbor-triggering term.")
text("*Machine learning for crime prediction.* Wang et al. [19] showed that point-of-interest and taxi-flow data "
     "improve crime-rate inference in Chicago. Deep models such as DeepCrime [20] apply recurrent networks with "
     "attention to region-level crime sequences. We use gradient-boosted trees (XGBoost [21]) and an LSTM [22] as "
     "strong general-purpose baselines that see the same features as our model.")
text("*Fairness in predictive policing.* Lum and Isaac [14] simulated a predictive policing system on Oakland "
     "drug data and found that it would concentrate patrols in Black and low-income neighborhoods even though drug "
     "use was spread evenly. Ensign et al. [15] formalized the resulting runaway feedback loops. Mohler et al. "
     "[12] proposed penalizing a Hawkes likelihood so that the racial make-up of flagged areas stays close to that "
     "of the city, trading some accuracy for parity. More generally, fairness can be imposed through constraints "
     "or penalties during training [23] or by adjusting decisions afterwards [24]. Our method is an in-training "
     "penalty in the spirit of [12, 23], applied to income groups that can be defined for all three cities.")

# ================================================================== 3 PROBLEM STATEMENT
h1("Problem Statement")
text("Each city is divided into square cells of 500 m and time into Monday–Sunday weeks. Let *Y*", ("i,t", {"sub": True, "i": True}),
     " be the number of recorded crimes in cell *i* in week *t*, *N*(*i*) the set of up to eight neighbors of "
     "cell *i*, and ", ("x", {"b": True}), ("i,t", {"sub": True, "i": True}),
     " a vector of covariates known at the end of week *t*. Given all data up to week *t*, the task is to forecast "
     "the expected count λ", ("i,t+1", {"sub": True, "i": True}), " for every cell. These are next-week forecasts, "
     "rolled forward through the test period. Each week, a fixed budget of the top 10% of cells by forecast is "
     "*flagged*, which stands in for where patrols or services would go.")
text("Accuracy is measured by the mean absolute error (MAE) and root mean squared error (RMSE) of the "
     "counts, and by the hit rate (the share of next week's crimes that fall in flagged cells) and "
     "the predictive accuracy index PAI = hit rate ÷ share of area flagged [17]. For fairness, each cell has a "
     "group *g*(*i*) ∈ {low, mid, high}, its city income tercile. We report the *flag ratio*, the flag rate of "
     "low-income cells divided by that of high-income cells, and *over-flagging*, the low-income group's share "
     "of flags divided by its share of recorded crime. A value of 1 means flags are in proportion to recorded "
     "crime. The goal is a model with high accuracy whose flags do not burden low-income cells beyond their "
     "recorded crime, with the trade-off controlled by the user.")

# ================================================================== 4 METHODOLOGY
h1("Methodology")
text("Figure 1 summarizes all steps, from data collection to the evaluation and the web map.")
figure(FIG / "pipeline.png", 2.75, "Figure 1. Steps of the project.")
h2("Data Collection")
text("Two Python scripts download all data through public APIs. *collect_crime.py* pages through the Socrata APIs "
     "of the Chicago Data Portal (Crimes 2001–present) [1], NYC Open Data (NYPD Complaint Data Historic) [2] and "
     "Seattle Open Data (SPD Crime Data) [3] in pages of 200,000 rows, with retries and exponential back-off. "
     "Requests for NYC's ten-million-row history timed out at deep offsets, so the script fetches NYC one year at "
     "a time; the merged total matches the API's own count. *collect_context.py* downloads daily NOAA GHCN weather "
     "for O'Hare, Central Park and Sea-Tac [4], ACS 2020–2024 5-year tables for every census tract through "
     "Census Reporter [5], tract locations from the 2024 Gazetteer [6], six types of points of interest from "
     "OpenStreetMap via the Overpass API [7], and U.S. public holidays from the Nager.Date API [8]. All data cover "
     "January 2019 to December 2025.")
table([["Source", "Records", "Fields used"],
       ["Chicago crimes [1]", f"{ST['chicago']['raw_records']:,}", "date, offense, location type, lat/lon"],
       ["NYPD complaints [2]", f"{ST['nyc']['raw_records']:,}", "date/time, offense, law class, lat/lon"],
       ["Seattle offenses [3]", f"{ST['seattle']['raw_records']:,}", "date, NIBRS offense, lat/lon"],
       ["NOAA weather [4]", "7,671", "max/min temperature, rain, snow"],
       ["ACS census [5, 6]", "4,154", "population, income, poverty, vacancy, race shares"],
       ["OpenStreetMap [7]", "47,298", "bars, liquor, transit, rail, schools, parks"],
       ["Holidays", "117", "date, national/regional"]],
      [0.95, 0.6, 1.75], cap="Table 1. Collected data (January 2019 – December 2025).")
h2("Data Preprocessing and Labels")
text("The preprocessing script *preprocess.py* handles the following issues. It drops duplicate ids, records "
     "outside the full-week window, records with missing or zero coordinates (27,956 in Chicago), records outside "
     f"the city bounding box, and non-crime records. Seattle redacts the location of {ST['seattle']['redacted_coords']:,} "
     "records, mostly sex offenses and homicides, which are therefore under-counted there. The cities use 32, 70 "
     "and 28 offense labels, which ordered regular-expression rules map to 12 shared categories (e.g., Chicago "
     "BATTERY and NYC ASSAULT 3 both become assault). Coordinates are projected to meters and binned into 500 m "
     "cells. Crimes are counted per cell and week, with weeks without crime filled with zeros, and cells with fewer "
     "than 10 crimes in seven years (water, parks, city edges) are removed. Weather is aggregated per week, with "
     "missing temperatures interpolated. Holidays are joined by week, points of interest are counted per cell, and "
     "each cell takes the ACS features of its nearest tract, with missing incomes filled by the city median.")
text("No labels come with the data, so we derive them automatically: the target for cell *i* and week *t* is "
     "*Y*", ("i,t+1", {"sub": True, "i": True}), ", the count in the following week. Following the instructor's "
     "feedback, we count this labeling as part of preprocessing. Each cell also gets two fairness group labels from "
     "its tract: the city income tercile and the majority racial/ethnic group. The data are split by time: 2019–2023 "
     f"for training and 2024–2025 (104 weekly forecasts) for testing. The result is {cells:,} cells, "
     f"{rows / 1e6:.2f} million labeled cell-weeks, and {clean / 1e6:.2f} million clean crimes (Table 2).")
table([["", "Chicago", "NYC", "Seattle"],
       ["Clean crimes", *(f"{ST[c]['clean_records']:,}" for c in C3)],
       ["Cells (500 m)", *(f"{ST[c]['active_cells']:,}" for c in C3)],
       ["Labeled cell-weeks", *(f"{ST[c]['panel_rows']:,}" for c in C3)],
       ["Zero cell-weeks", *(f"{100 * ST[c]['zero_label_share']:.1f}%" for c in C3)],
       ["Mean count (train/test)", *(f"{EDA[c]['label_by_split']['train']['mean']:.2f} / {EDA[c]['label_by_split']['test']['mean']:.2f}"
                                     for c in C3)]],
      [1.15, 0.72, 0.72, 0.72], cap="Table 2. The cell-week panels after preprocessing.")

h2("Spatio-Temporal Hawkes Model")
text("Exploratory analysis showed that next week's count correlates with the previous 4-week average at "
     "0.77 / 0.89 / 0.82 and that crime is concentrated: the top 5% of cells hold 21% / 27% / 34% of it. Both facts "
     "point to a self-exciting model. In the grid version of the model of Mohler et al. [10, 11], the expected "
     "count in cell *i* in week *t*+1 is")
eq(("λ", {"i": True}), ("i,t+1", {"sub": True}), (" = μ", {"i": True}), ("i,t", {"sub": True}),
   (" + θ", {"i": True}), ("s", {"sub": True}), (" Σ", {}), ("k", {"sub": True}), (" g", {"i": True}),
   ("k", {"sub": True}), (" Y", {"i": True}), ("i,t−k", {"sub": True}), (" + θ", {"i": True}),
   ("n", {"sub": True}), (" Σ", {}), ("k", {"sub": True}), (" g", {"i": True}), ("k", {"sub": True}),
   (" Σ", {}), ("j∈N(i)", {"sub": True}), (" Y", {"i": True}), ("j,t−k", {"sub": True}), ("     (1)", {}))
text("with Poisson counts *Y*", ("i,t+1", {"sub": True, "i": True}), " ~ Poisson(λ", ("i,t+1", {"sub": True}),
     "). The *background* μ", ("i,t", {"sub": True}), " = exp(", ("β", {"b": True}), "·", ("x", {"b": True}),
     ("i,t", {"sub": True}), ") is log-linear in an intercept, the log of the cell's average weekly count over the "
     "last 52 weeks (its endemic level), the six point-of-interest counts (log1p), log median income, poverty and "
     "vacancy rates and three race shares of the nearest tract, last week's mean high temperature and rainfall, "
     "holidays in the target week, and a yearly sine/cosine. All of these are known at the end of week *t*. The "
     "kernel *g*", ("k", {"sub": True, "i": True}), " = (1−*r*)*r*", ("k", {"sup": True, "i": True}), " / (1−*r*",
     ("K", {"sup": True, "i": True}), "), *k* = 0..*K*−1 with *K* = 52, sums to one. θ", ("s", {"sub": True}),
     " is then the expected number of follow-on crimes a crime triggers in its own cell, θ", ("n", {"sub": True}),
     " the number it triggers in each neighboring cell, and *r* sets how quickly the effect fades, with a mean lag "
     "of *r*/(1−*r*) weeks.")
h2("EM Algorithm")
text("If we knew, for each crime, whether it came from the background or was triggered by an earlier crime, the "
     "likelihood would split into separate easy problems. EM treats this branching structure as hidden [13, 16]. "
     "In the *E-step*, using the current parameters, each observed count is split into its expected background "
     "part *B*", ("i,t", {"sub": True, "i": True}), " = *y*·μ/λ, its expected own-cell offspring *y*·θ",
     ("s", {"sub": True}), "φ/λ and its expected neighbor offspring *y*·θ", ("n", {"sub": True}),
     "φ", ("N", {"sub": True}), "/λ, where φ and φ", ("N", {"sub": True}),
     " are the kernel-weighted own and neighbor histories. In the *M-step*: (i) θ", ("s", {"sub": True}),
     " and θ", ("n", {"sub": True}), " have closed forms, expected offspring divided by kernel-weighted "
     "exposure; (ii) ", ("β", {"b": True}), " maximizes the background Poisson likelihood Σ(*B* log μ − μ), plus "
     "the fairness penalty below, by L-BFGS with an analytic gradient; (iii) the decay *r* is updated by a 1-D "
     "bounded search of the observed log-likelihood with the other parameters fixed. This is an ECME step "
     "[25], which, like EM, never decreases the likelihood. We first used a plain EM grid update for *r*, but "
     "it moved *r* by less than the grid spacing at each iteration and stalled at its starting value. The first "
     "12 weeks are a burn-in, and 150 iterations are run. Without the penalty, the log-likelihood rises at every "
     "iteration (Figure 5), although it is still rising very slightly at iteration 150. Algorithm 1 gives the "
     "pseudocode, with the fairness penalty of Section 4.5 in step 6. The code is NumPy (Appendix A); the L-BFGS "
     "and scalar search routines come from SciPy.")
algorithm()
h2("Fairness Penalty: How Fairness Is Enforced")
text("Our intermediate report only measured fairness. Here fairness is built into the model's objective. For "
     "income group *g*, let *m*", ("g", {"sub": True, "i": True}), " be the average predicted intensity λ over "
     "its training cell-weeks and *m* the city-wide average. The background M-step minimizes")
eq(("−(1/n) Σ (B log μ − μ)  +  η Σ", {"i": True}), ("g", {"sub": True}), (" (log m", {"i": True}),
   ("g", {"sub": True}), (" − log m)", {"i": True}), ("2", {"sup": True}), ("     (2)", {}))
text("The first term is the usual likelihood. The second is zero when all groups have the same average predicted "
     "risk and grows with the gap. Because the penalty acts on λ through μ, its gradient changes the fitted "
     "coefficients. For instance, the model can learn a smaller weight on a cell's endemic level or a different "
     "weight on income, so each forecast changes rather than the ranking being edited after the fact. η = 0 gives "
     "the maximum-likelihood model. Larger η moves predicted risk between income groups toward parity, which "
     "lowers how often low-income cells are flagged relative to high-income cells. This is the accuracy–fairness "
     "penalty of Mohler et al. [12] applied to income terciles. We use income rather than race because "
     "race-majority groups are very unbalanced in Seattle (6 majority-Black cells), and we report race-group "
     "results as a secondary check.")
text("*Choosing η.* We fit the model for η ∈ {0, 0.1, 0.25, 0.5, 1, 2, 5} and choose the "
     "smallest η whose forecasts for the most recent training year (2023) give low-income cells a share of flags no "
     "larger than their share of recorded crime (over-flagging ≤ 1). We use the last training year rather than all "
     "five because the disparity drifts over time; in Chicago, a rule based on 2019–2023 picked a penalty that "
     "over-corrected in later years. The rule itself reads only 2023 forecasts, but we switched to it after seeing "
     "the first rule over-correct on Chicago's test years, so the test data did influence this one design choice. "
     "This gives η = " + " / ".join(f"{EF[c]:g}" for c in C3) +
     " for Chicago / NYC / Seattle (the *Fair Hawkes* model). The whole curve is reported in Section 5.")
h2("Baselines")
bullet("*Historical average*: the mean count of the last 4 weeks in the cell.")
bullet("*KDE hotspots*: the 52-week average count smoothed over the grid with a Gaussian kernel; the bandwidth "
       "(0.5–3 cells) minimizes training MAE, and each week's total is preserved.")
bullet("*XGBoost* [21]: 400 trees of depth 6 with a Poisson objective, on lags 0–3, 4/12/52-week means, "
       "neighbor sums, and the same covariates as the background.")
bullet("*LSTM* [22]: a 32-unit LSTM over the last 16 weeks of log own and neighbor counts, joined with the "
       "covariates and trained with a Poisson loss (PyTorch, 4 epochs, 400k training rows).")
h2("Prototype")
text("A Flask application serves a Leaflet map [9] (app/ in the repository). The user picks a city and any test "
     "week, switches between the accuracy-only model, the fair model and actual counts, and can show only the "
     "top 10% flagged cells. Bars show the share of each income group flagged that week. Clicking a cell shows "
     "its forecast split into background, self-excitation and neighbor parts. Forecasts are precomputed by "
     "run_experiments.py, so the page also works as a static site (GitHub Pages).")

# ================================================================== 5 EXPERIMENTAL EVALUATION
h1("Experimental Evaluation")
h2("Experimental Setup")
cell_list = ", ".join(f"{ST[c]['active_cells']:,}" for c in C3)
text(f"Data: the three panels of Table 2 (train 2019–2023, test 2024–2025, {cell_list} "
     "cells × 104 test weeks). Every model forecasts week *t*+1 using data up to week *t* only. Metrics are those of "
     "Section 3, with the top 10% of cells flagged each week. Platform: Apple M2 laptop with 16 GB RAM, macOS; "
     "Python 3.11 with NumPy 1.26, pandas 1.5, SciPy 1.13, XGBoost 1.7, PyTorch 2.11, Flask 2.2 and Leaflet 1.9. "
     "One Hawkes fit takes 20 s (Seattle) to about 2 min (NYC), and up to 5 min with the penalty. "
     "run_experiments.py and error_analysis.py produce the numbers below, and notebooks/final_results.ipynb is a "
     "sample run that refits all models.")
h2("Experimental Results")
text(f"*Prototype URL:* {SITE_URL} (code: {REPO_URL}).")
mae_rows = [["MAE / RMSE", "Chicago", "NYC", "Seattle"]] + [
    [ML[m], *(f"{T[m][c]['MAE']:.3f} / {T[m][c]['RMSE']:.2f}" for c in C3)] for m in MODELS]
table(mae_rows, [1.05, 0.75, 0.75, 0.75], cap="Table 3. Test-period count accuracy (lower is better; our accuracy-only model in bold).",
      bold_rows=(5,))
text("*Accuracy.* Table 3 and Figure 2 compare count accuracy. XGBoost, the LSTM and the Hawkes model beat the historical average in every city. "
     f"Our Hawkes model lowers MAE by {j(gain, '{:.1f}')}% and is within "
     f"{max(abs(hw[c]['MAE'] - T['XGBoost'][c]['MAE']) / T['XGBoost'][c]['MAE'] for c in C3) * 100:.1f}% of "
     "XGBoost in every city, while using one background coefficient vector and three triggering parameters. "
     "KDE smooths the map over space, which helps where crime is spread out (Chicago) and hurts where it is "
     "sharply concentrated (Seattle). Fair Hawkes still beats the historical average in Chicago but is about 11% "
     "worse in NYC and Seattle; Section 5.3 looks at why.")
figure(FIG / "col_accuracy.png", 2.9, "Figure 2. Test MAE relative to the historical average.")
hit_rows = [["Hit rate (PAI)", "Chicago", "NYC", "Seattle"]] + [
    [ML[m], *(f"{100 * T[m][c]['HitRate']:.1f}% ({T[m][c]['PAI']:.2f})" for c in C3)] for m in MODELS]
table(hit_rows, [1.05, 0.75, 0.75, 0.75], cap="Table 4. Share of next-week crime in the top 10% of cells.",
      bold_rows=(5,))
text("*Hotspots.* Table 4 shows that flagging 10% of cells captures about a third of next week's crime in "
     f"Chicago and about half in Seattle (PAI {per('Hawkes', 'PAI', '{:.1f}')}). The learned models differ by "
     "less than a percentage point here, so for patrol planning the choice between them matters less than for "
     "count accuracy.")
fair_rows = [["Flag ratio / over-flag", "Chicago", "NYC", "Seattle"]] + [
    [ML[m], *(f"{T[m][c]['FlagRatio_low_high']:.2f} / {T[m][c]['OverFlag_low']:.2f}" for c in C3)] for m in MODELS]
fair_rows.append(["Recorded crime ratio", *(f"{T['Hawkes'][c]['CrimeRatio_low_high']:.2f}" for c in C3)])
table(fair_rows, [1.15, 0.72, 0.72, 0.72], cap="Table 5. Fairness: low/high-income flag-rate ratio and "
                                                  "low-income over-flagging (1 = proportional).", bold_rows=(6,))
text("*Fairness.* Without the penalty, every model flags low-income cells far more often than high-income cells "
     f"(Table 5; flag ratio {per('Hawkes', 'FlagRatio_low_high')} for Hawkes). This is more than the gap in "
     f"recorded crime per cell ({per('Hawkes', 'CrimeRatio_low_high')}) because taking the top 10% sharpens "
     "differences. Low-income cells get a larger share of the flags than of the crime (over-flagging "
     f"{per('Hawkes', 'OverFlag_low')}). With the selected η, Fair Hawkes brings the flag ratio to "
     f"{per('FairHawkes', 'FlagRatio_low_high')} and over-flagging to {per('FairHawkes', 'OverFlag_low')}. "
     f"The cost is {j([-h for h in hit_cost], '{:.1f}')} points of hit rate and "
     f"{j(mae_cost, '{:+.1f}')}% MAE. Figure 3 shows the full trade-off as η grows. The curves are flat at "
     "first: much of the disparity can be removed before the hit rate drops noticeably. Figure 4 shows the "
     "shares of flags and crime by income group.")
figure(FIG / "col_tradeoff.png", 3.2, "Figure 3. Hit rate vs. low/high flag ratio as η grows (curve); grey markers "
                                  "are baselines; the star is the chosen η.")
figure(FIG / "col_shares.png", 3.2, "Figure 4. Share of recorded crime and of flags by income group.")
pr = [["Parameter", "Chicago", "NYC", "Seattle"],
      ["θs (own-cell offspring)", *(f"{P[c]['Hawkes']['theta_self']:.3f}" for c in C3)],
      ["θn (per neighbor)", *(f"{P[c]['Hawkes']['theta_neighbors']:.4f}" for c in C3)],
      ["Decay r (mean lag, wk)", *(f"{P[c]['Hawkes']['decay_r']:.3f} ({P[c]['Hawkes']['mean_lag_weeks']:.1f})" for c in C3)],
      ["β endemic level", *(f"{P[c]['Hawkes']['beta']['log_longrun_rate']:.2f}" for c in C3)],
      ["β log income", *(f"{P[c]['Hawkes']['beta']['log_income']:+.3f} → {P[c]['FairHawkes']['beta']['log_income']:+.3f}" for c in C3)],
      ["β endemic, fair model", *(f"{P[c]['FairHawkes']['beta']['log_longrun_rate']:.2f}" for c in C3)]]
table(pr, [1.25, 0.68, 0.68, 0.68], cap="Table 6. Learned Hawkes parameters (η = 0 unless noted; "
                                        "standardized covariates).")
text("*What the model learned.* Table 6 lists the fitted parameters. Each crime triggers about "
     f"{j([P[c]['Hawkes']['theta_self'] for c in C3])} further crimes in its own cell, spread over a mean lag of "
     f"{j([P[c]['Hawkes']['mean_lag_weeks'] for c in C3], '{:.1f}')} weeks. Spillover to each neighbor is "
     "much weaker, so at the 500 m, weekly scale most near-repeat risk stays within the cell. The endemic-level "
     "coefficient is close to 1, so the background scales roughly in proportion to the cell's past-year level. "
     "In the fair model, the penalty mainly raises the income coefficient (Table 6). In Chicago it also raises the "
     "Black- and Hispanic-share coefficients, and the endemic-level weight falls in Chicago and NYC but rises "
     "slightly in Seattle. The parity correction is therefore visible in "
     "named covariates rather than hidden in the ranking.")
figure(FIG / "em_convergence.png", 2.2, "Figure 5. EM log-likelihood per cell-week (η = 0).")
race_line = "; ".join(
    f"{CN[c]}: Black-majority cells flagged {100 * T['Hawkes'][c]['race_flag_rate'].get('black', 0):.1f}% → "
    f"{100 * T['FairHawkes'][c]['race_flag_rate'].get('black', 0):.1f}%, White-majority "
    f"{100 * T['Hawkes'][c]['race_flag_rate'].get('white', 0):.1f}% → "
    f"{100 * T['FairHawkes'][c]['race_flag_rate'].get('white', 0):.1f}%" for c in ["chicago", "nyc"])
text(f"*Race groups.* The penalty uses income only, but it also changes flag rates by racial majority group "
     f"({race_line}), because income and race are correlated in these cities.")
error_analysis()
h2("Discussion")
text("Three findings stand out. First, a model with a handful of interpretable parameters (background "
     "coefficients, two branching ratios and a decay) is as accurate as XGBoost and an LSTM on these data. Most "
     "of the forecastable signal is persistence and short-term self-excitation, which the Hawkes structure "
     "captures directly, and most of the remaining error is chance. Second, fairness is cheap for *ranking* but not for *counts*: the hit rate barely moves, "
     "because many cells near the top-10% threshold have similar risk, so the penalty can reorder them at little "
     "cost. Third, the chosen η "
     "depends on the city and on drift. In Chicago, low-income over-flagging was higher in 2019–2022 than in "
     "2023–2025, so a rule based on all training years over-corrected. Choosing η on "
     f"the most recent year reduces the problem, but Chicago still over-corrects slightly on 2024–2025 (over-"
     f"flagging {T['FairHawkes']['chicago']['OverFlag_low']:.2f}). A deployed system would need to re-tune η as "
     "the data change.")
text("*Limitations.* The labels are recorded crime, not true crime, so the penalty reduces the model's "
     "amplification of recorded disparities but cannot remove bias already in the records. Census and "
     "OpenStreetMap features are single recent snapshots. Seattle's redacted locations remove most sex offenses "
     "and homicides. Parity of average predicted risk is only one possible fairness target, and other targets, "
     "such as equal hit rates, could be penalized in the same way.")

# ================================================================== 6 CONCLUSIONS
h1("Conclusions")
text(f"We built an end-to-end, fairness-aware weekly crime forecasting system for three U.S. cities: automated "
     f"collection and integration of seven public sources into {rows / 1e6:.2f} million cell-weeks, an EM "
     "implementation of a spatio-temporal Hawkes process with a covariate background, an in-model fairness penalty "
     "with a data-driven choice of its weight, an evaluation against four baselines, and an interactive map. The "
     "model is as accurate as strong machine-learning baselines, and the penalty greatly reduces the over-flagging "
     "of low-income areas for a small loss in hit rate. Future work: penalize several group definitions at once "
     "(income and race shares), add event calendars and 311 service requests as triggers, use daily or "
     "category-specific forecasts for violent crime, try a negative binomial likelihood, and study the feedback loop by simulating how flags change "
     "future records.")

# ================================================================== AI USE
h1("Use of AI Assistance")
text("We used Claude, an AI assistant from Anthropic, through the Claude Code tool [26]. Claude wrote most of the "
     "code in the repository, including the Hawkes implementation in Appendix A, ran the experiments, and drafted the "
     "text and figures of this report and the slides. We directed the work and take responsibility for its content. "
     "The method follows the published work cited in Sections 2 and 4.")

# ================================================================== REFERENCES
para("References", "Heading 1")
refs = [
    "City of Chicago. Crimes – 2001 to Present (ijzp-q8t2). Chicago Data Portal, Socrata API.",
    "New York City Police Department. NYPD Complaint Data Historic (qgea-i56i). NYC Open Data, Socrata API.",
    "Seattle Police Department. SPD Crime Data: 2008–Present (tazs-3rd5). Seattle Open Data, Socrata API.",
    "NOAA National Centers for Environmental Information. Global Historical Climatology Network – Daily.",
    "U.S. Census Bureau. American Community Survey 2020–2024 5-Year Estimates (via the Census Reporter API).",
    "U.S. Census Bureau. 2024 Gazetteer Files: Census Tracts.",
    "OpenStreetMap contributors. OpenStreetMap data via the Overpass API.",
    "Nager.Date. Public holiday API. https://date.nager.at.",
    "Leaflet and Flask open-source projects. https://leafletjs.com, https://flask.palletsprojects.com.",
    "Mohler, G. O., Short, M. B., Brantingham, P. J., Schoenberg, F. P., and Tita, G. E. Self-exciting point "
    "process modeling of crime. Journal of the American Statistical Association, 106(493):100–108, 2011.",
    "Mohler, G. O., Short, M. B., Malinowski, S., Johnson, M., Tita, G. E., Bertozzi, A. L., and Brantingham, "
    "P. J. Randomized controlled field trials of predictive policing. Journal of the American Statistical "
    "Association, 110(512):1399–1411, 2015.",
    "Mohler, G., Raje, R., Carter, J., Valasik, M., and Brantingham, J. A penalized likelihood method for "
    "balancing accuracy and fairness in predictive policing. In Proc. IEEE International Conference on Systems, "
    "Man, and Cybernetics (SMC), 2018.",
    "Dempster, A. P., Laird, N. M., and Rubin, D. B. Maximum likelihood from incomplete data via the EM algorithm. "
    "Journal of the Royal Statistical Society, Series B, 39(1):1–38, 1977.",
    "Lum, K., and Isaac, W. To predict and serve? Significance, 13(5):14–19, 2016.",
    "Ensign, D., Friedler, S. A., Neville, S., Scheidegger, C., and Venkatasubramanian, S. Runaway feedback "
    "loops in predictive policing. In Proc. Conference on Fairness, Accountability and Transparency (FAT*), "
    "PMLR 81:160–171, 2018.",
    "Veen, A., and Schoenberg, F. P. Estimation of space–time branching process models in seismology using an "
    "EM-type algorithm. Journal of the American Statistical Association, 103(482):614–624, 2008.",
    "Chainey, S., Tompson, L., and Uhlig, S. The utility of hotspot mapping for predicting spatial patterns of "
    "crime. Security Journal, 21:4–28, 2008.",
    "Reinhart, A. A review of self-exciting spatio-temporal point processes and their applications. Statistical "
    "Science, 33(3):299–318, 2018.",
    "Wang, H., Kifer, D., Graif, C., and Li, Z. Crime rate inference with big data. In Proc. ACM SIGKDD, 2016.",
    "Huang, C., Zhang, J., Zheng, Y., and Chawla, N. V. DeepCrime: Attentive hierarchical recurrent networks for "
    "crime prediction. In Proc. ACM CIKM, 2018.",
    "Chen, T., and Guestrin, C. XGBoost: A scalable tree boosting system. In Proc. ACM SIGKDD, 2016.",
    "Hochreiter, S., and Schmidhuber, J. Long short-term memory. Neural Computation, 9(8):1735–1780, 1997.",
    "Zafar, M. B., Valera, I., Gomez-Rodriguez, M., and Gummadi, K. P. Fairness constraints: Mechanisms for fair "
    "classification. In Proc. AISTATS, 2017.",
    "Hardt, M., Price, E., and Srebro, N. Equality of opportunity in supervised learning. In Proc. NeurIPS, 2016.",
    "Liu, C., and Rubin, D. B. The ECME algorithm: A simple extension of EM and ECM with faster monotone "
    "convergence. Biometrika, 81(4):633–648, 1994.",
    "Anthropic. Claude, used through Claude Code, 2026. https://claude.com/claude-code.",
]
for i, r in enumerate(refs, 1):
    p = para(f"[{i}]  {r}", "Normal", size=7, space_after=0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.22)
    p.paragraph_format.first_line_indent = Inches(-0.22)

# ================================================================== APPENDIX (one-column section)
cur["anchor"] = last
para([("Appendix. Links to the prototype, code and data", {"b": True, "size": 11})], "Normal", space_after=4)
para(f"Prototype web site: {SITE_URL}", space_after=2)
para(f"Source code and processed data: {REPO_URL}", space_after=2)
para("Notebook with a sample run of the final results: notebooks/final_results.ipynb in the repository", space_after=10)
para([("Appendix A. Hawkes EM implementation (src/hawkes.py)", {"b": True, "size": 11})], "Normal",
     space_after=4)
text("The core of the model, in NumPy, written with AI assistance (Section 7). The data preparation (src/data.py), baselines "
     "(src/baselines.py), metrics (src/metrics.py) and experiment driver (src/run_experiments.py) are in the "
     f"repository: {REPO_URL}.")
src = (ROOT / "src" / "hawkes.py").read_text()
code = src[src.index("import numpy"):]
for line in code.rstrip().split("\n"):
    p = para([(line if line else " ", {"mono": True})], "Normal", size=6.5, space_after=0)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(0)
remove(last._p)
# appendix (final one-column section) starts on a new page
from docx.enum.section import WD_SECTION
doc.sections[-1].start_type = WD_SECTION.NEW_PAGE

doc.save(OUT)
print("saved", OUT)
