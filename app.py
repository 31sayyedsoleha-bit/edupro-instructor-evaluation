# EduPro - Instructor Performance & Course Quality Dashboard
# Run:  streamlit run app.py
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st
from scipy import stats

st.set_page_config(page_title="EduPro Instructor Analytics", page_icon="🎓", layout="wide")
sns.set_theme(style="whitegrid")
BLUE, ORANGE, GREEN, RED = "#2F5D9E", "#E08A2E", "#3C9D6B", "#C8453F"
TIER_COL = {"Low": RED, "Mid": ORANGE, "High": GREEN}
LEVELS = ["Beginner", "Intermediate", "Advanced"]
APP_DIR = os.path.dirname(os.path.abspath(__file__))


def find_data_file():
    # Look for the Excel file in the usual places, then anywhere in the repo.
    for sub in ("data", ""):
        for name in ("EduPro_Online_Platform.xlsx",):
            f = os.path.join(APP_DIR, sub, name)
            if os.path.exists(f):
                return f
    for root, _, files in os.walk(APP_DIR):
        for fn in files:
            if fn.lower().endswith(".xlsx") and "edupro" in fn.lower():
                return os.path.join(root, fn)
    for root, _, files in os.walk(APP_DIR):
        for fn in files:
            if fn.lower().endswith(".xlsx"):
                return os.path.join(root, fn)
    return None


DATA_PATH = find_data_file()
if DATA_PATH is None:
    st.error("Excel data file not found. Please upload EduPro_Online_Platform.xlsx to the data/ folder of the GitHub repo.")
    st.stop()


# ----------------------------------------------------------------------------- DATA
@st.cache_data(show_spinner="Loading EduPro data...")
def load_data():
    sheets = pd.read_excel(DATA_PATH, sheet_name=None)
    T, C, X = sheets["Teachers"].copy(), sheets["Courses"].copy(), sheets["Transactions"].copy()
    # fixed (global) instructor tiers so filters never redefine them
    T["Tier"] = pd.qcut(T.TeacherRating, 3, labels=["Low", "Mid", "High"]).astype(str)
    master = X.merge(C, on="CourseID", how="left").merge(T, on="TeacherID", how="left", suffixes=("_txn", "_teacher"))
    return T, C, X, master


def teacher_table(m, T):
    # Instructor-level metrics computed from the (filtered) transactions.
    g = m.groupby("TeacherID")
    t = T.set_index("TeacherID").loc[g.size().index].copy()
    t["Enrollments"] = g.size()
    t["CoursesTaught"] = g.CourseID.nunique()
    t["AvgCourseRating"] = g.CourseRating.mean()
    std = g.CourseRating.std().fillna(0)
    t["RatingConsistencyIndex"] = 1 - std / t.AvgCourseRating
    return t.reset_index()


def safe_corr(a, b):
    if len(a) < 4 or a.nunique() < 2 or b.nunique() < 2:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


T_all, C_all, X_all, M_all = load_data()

# ----------------------------------------------------------------------------- SIDEBAR FILTERS
st.sidebar.title("🎛️ Filters")
exp_sel = st.sidebar.multiselect("Instructor expertise", sorted(T_all.Expertise.unique()), default=[])
cat_sel = st.sidebar.multiselect("Course category", sorted(C_all.CourseCategory.unique()), default=[])
lvl_sel = st.sidebar.multiselect("Course level", LEVELS, default=[])
tr_rng = st.sidebar.slider("Teacher rating range", 1.0, 5.0, (1.0, 5.0), 0.05)
cr_rng = st.sidebar.slider("Course rating range", 1.0, 5.0, (1.0, 5.0), 0.05)
yrs_max = int(T_all.YearsOfExperience.max())
yr_rng = st.sidebar.slider("Years of experience", 0, yrs_max, (0, yrs_max))
st.sidebar.caption("Leave a multiselect empty to include everything.")

m = M_all.copy()
if exp_sel:
    m = m[m.Expertise.isin(exp_sel)]
if cat_sel:
    m = m[m.CourseCategory.isin(cat_sel)]
if lvl_sel:
    m = m[m.CourseLevel.isin(lvl_sel)]
m = m[m.TeacherRating.between(*tr_rng) & m.CourseRating.between(*cr_rng) & m.YearsOfExperience.between(*yr_rng)]

st.title("🎓 EduPro: Instructor Performance & Course Quality Evaluation")
st.caption("Data-driven framework to evaluate instructor effectiveness and course quality consistency.")

if m.empty:
    st.warning("No data matches the current filters. Please widen the filters in the sidebar.")
    st.stop()

tt = teacher_table(m, T_all)
courses_f = C_all[C_all.CourseID.isin(m.CourseID.unique())]

# ----------------------------------------------------------------------------- KPIs
slope = np.nan
if len(tt) >= 4 and tt.YearsOfExperience.nunique() > 1:
    slope = stats.linregress(tt.YearsOfExperience, tt.TeacherRating).slope
hi, lo = tt[tt.Tier == "High"], tt[tt.Tier == "Low"]
eir = (hi.Enrollments.mean() / lo.Enrollments.mean()) if len(hi) and len(lo) else np.nan

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Avg Teacher Rating", f"{tt.TeacherRating.mean():.2f}", help="Teaching quality benchmark (instructors in the current filter).")
k2.metric("Avg Course Rating", f"{courses_f.CourseRating.mean():.2f}", help="Content effectiveness (courses in the current filter).")
k3.metric("Rating Consistency Index", f"{tt.RatingConsistencyIndex.mean():.2f}",
          help="1 - (std / mean) of the ratings of the courses an instructor's learners enrolled in. Higher = more consistent/reliable.")
k4.metric("Experience Impact Score", "n/a" if np.isnan(slope) else f"{slope:+.3f} / yr",
          help="Regression slope: change in teacher rating for each extra year of experience.")
k5.metric("Enrollment Influence Ratio", "n/a" if np.isnan(eir) else f"{eir:.2f}x",
          help="Mean enrollments of High-tier instructors / Low-tier instructors. Can be driven by a few outliers - see the Tiers tab.")
st.caption(f"Showing **{len(tt)} instructors**, **{len(courses_f)} courses**, **{len(m):,} enrollments**.")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["🏆 Leaderboard", "📈 Experience vs Rating", "🔥 Course Quality", "🧩 Expertise", "🎚️ Instructor Tiers & Enrollment", "📄 Data"])

# ----------------------------------------------------------------------------- TAB 1 LEADERBOARD
with tab1:
    st.subheader("Instructor performance leaderboard")
    c1, c2 = st.columns([1, 3])
    sort_by = c1.selectbox("Rank by", ["TeacherRating", "AvgCourseRating", "Enrollments", "RatingConsistencyIndex", "YearsOfExperience"])
    n_show = c1.slider("Instructors to show", 5, 30, 10)
    order = c1.radio("Order", ["Highest first", "Lowest first"], horizontal=True)
    lb = tt.sort_values(sort_by, ascending=(order == "Lowest first")).head(n_show)
    fig, ax = plt.subplots(figsize=(8, max(3, 0.38 * len(lb))))
    ax.barh(lb.TeacherName[::-1], lb[sort_by][::-1], color=GREEN if order == "Highest first" else RED)
    ax.set(xlabel=sort_by, ylabel="", title=f"Top {n_show} by {sort_by} ({order.lower()})")
    c2.pyplot(fig)
    plt.close(fig)
    show_cols = ["TeacherName", "Expertise", "Gender", "YearsOfExperience", "TeacherRating", "Tier", "CoursesTaught", "Enrollments",
                 "AvgCourseRating", "RatingConsistencyIndex"]
    st.dataframe(lb[show_cols].round(2), hide_index=True)

# ----------------------------------------------------------------------------- TAB 2 EXPERIENCE
with tab2:
    st.subheader("Does experience translate into better ratings?")
    c1, c2 = st.columns(2)
    for col, ycol, colr, ttl in [(c1, "TeacherRating", BLUE, "Experience vs Teacher Rating"),
                                 (c2, "AvgCourseRating", ORANGE, "Experience vs Avg Course Rating")]:
        fig, ax = plt.subplots(figsize=(6, 4.2))
        if len(tt) >= 3 and tt.YearsOfExperience.nunique() > 1:
            sns.regplot(data=tt, x="YearsOfExperience", y=ycol, ax=ax, color=colr, line_kws={"color": RED})
        else:
            ax.scatter(tt.YearsOfExperience, tt[ycol], color=colr)
        r = safe_corr(tt.YearsOfExperience, tt[ycol])
        ax.set(title=f"{ttl}" + ("" if np.isnan(r) else f" (r = {r:.2f})"), xlabel="Years of experience", ylabel=ycol)
        col.pyplot(fig)
        plt.close(fig)
    bands = pd.cut(tt.YearsOfExperience, [0, 2, 4, 6, 8, 12, 30], labels=["1-2", "3-4", "5-6", "7-8", "9-12", "13+"])
    bt = tt.groupby(bands, observed=True).agg(Instructors=("TeacherID", "size"), AvgTeacherRating=("TeacherRating", "mean"),
                                               AvgCourseRating=("AvgCourseRating", "mean")).round(2)
    st.markdown("**Experience bands (diminishing-returns check)**")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.bar(bt.index.astype(str), bt.AvgTeacherRating, color=BLUE, label="Teacher rating")
    ax.plot(bt.index.astype(str), bt.AvgCourseRating, color=ORANGE, marker="o", lw=2.5, label="Avg course rating")
    ax.set(ylim=(0, 5), xlabel="Years of experience", ylabel="Rating")
    ax.legend(loc="lower right")
    st.pyplot(fig)
    plt.close(fig)
    st.dataframe(bt)

# ----------------------------------------------------------------------------- TAB 3 COURSE QUALITY
with tab3:
    st.subheader("Course quality heatmap and comparisons")
    c1, c2 = st.columns([3, 2])
    pv = courses_f.pivot_table(index="CourseCategory", columns="CourseLevel", values="CourseRating", aggfunc="mean")
    pv = pv.reindex(columns=[l for l in LEVELS if l in pv.columns])
    fig, ax = plt.subplots(figsize=(7, max(3, 0.5 * len(pv) + 1)))
    sns.heatmap(pv, annot=True, fmt=".2f", cmap="RdYlGn", vmin=1, vmax=5, linewidths=.5, ax=ax, cbar_kws={"label": "Avg course rating"})
    ax.set(title="Category x Level (blank = no course)", xlabel="", ylabel="")
    c1.pyplot(fig)
    plt.close(fig)
    cat_t = courses_f.groupby("CourseCategory").CourseRating.agg(["mean", "std", "count"]).round(2).sort_values("mean", ascending=False)
    cat_t.columns = ["Mean rating", "Std dev", "Courses"]
    c2.markdown("**Rating by category**")
    c2.dataframe(cat_t)
    lvl_t = courses_f.groupby("CourseLevel").CourseRating.agg(["mean", "std", "count"]).round(2).reindex(LEVELS).dropna(how="all")
    lvl_t.columns = ["Mean rating", "Std dev", "Courses"]
    c2.markdown("**Rating by level**")
    c2.dataframe(lvl_t)

    st.markdown("**Instructor gender vs course level**")
    gl = m.groupby(["Gender", "CourseLevel"]).CourseRating.mean().unstack().reindex(columns=LEVELS)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    gl.plot(kind="bar", ax=ax, color=[GREEN, ORANGE, RED][:len(gl.columns)], rot=0)
    ax.set(ylabel="Avg course rating", xlabel="", ylim=(0, 5))
    st.pyplot(fig)
    plt.close(fig)

# ----------------------------------------------------------------------------- TAB 4 EXPERTISE
with tab4:
    st.subheader("Expertise-wise performance")
    ex = tt.groupby("Expertise").agg(Instructors=("TeacherID", "size"), AvgTeacherRating=("TeacherRating", "mean"),
                                      AvgCourseRating=("AvgCourseRating", "mean"), AvgExperience=("YearsOfExperience", "mean"),
                                      Enrollments=("Enrollments", "sum")).round(2)
    ex["Gap (teacher - course)"] = (ex.AvgTeacherRating - ex.AvgCourseRating).round(2)
    ex = ex.sort_values("AvgTeacherRating", ascending=False)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    xx = np.arange(len(ex))
    w = .4
    ax.bar(xx - w / 2, ex.AvgTeacherRating, w, color=BLUE, label="Avg teacher rating")
    ax.bar(xx + w / 2, ex.AvgCourseRating, w, color=ORANGE, label="Avg course rating")
    ax.set_xticks(xx)
    ax.set_xticklabels([f"{e}\n(n={n})" for e, n in zip(ex.index, ex.Instructors)], rotation=35, ha="right", fontsize=8)
    ax.set(ylim=(0, 5), ylabel="Rating")
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)
    st.dataframe(ex)
    st.info("A **positive gap** means instructors are rated higher than the courses they are linked to (possible content/curriculum issue). "
            "A **negative gap** means strong courses but weaker instructor ratings (possible delivery/training need). "
            "Expertise areas with 1-2 instructors should be interpreted with caution.")

# ----------------------------------------------------------------------------- TAB 5 TIERS
with tab5:
    st.subheader("High / Mid / Low rated instructors")
    tier_t = tt.groupby("Tier").agg(Instructors=("TeacherID", "size"), AvgTeacherRating=("TeacherRating", "mean"),
                                     AvgCourseRating=("AvgCourseRating", "mean"), TotalEnrollments=("Enrollments", "sum"),
                                     MeanEnrollments=("Enrollments", "mean"), MedianEnrollments=("Enrollments", "median")).round(2)
    tier_t = tier_t.reindex([t for t in ["Low", "Mid", "High"] if t in tier_t.index])
    c1, c2, c3 = st.columns(3)
    for col, metric, ttl in [(c1, "AvgCourseRating", "Avg course rating"), (c2, "TotalEnrollments", "Total enrollments"),
                             (c3, "MedianEnrollments", "Median enrollments per instructor")]:
        fig, ax = plt.subplots(figsize=(4.2, 3.6))
        ax.bar(tier_t.index, tier_t[metric], color=[TIER_COL[t] for t in tier_t.index])
        ax.set(title=ttl)
        col.pyplot(fig)
        plt.close(fig)
    st.dataframe(tier_t)
    top2 = tt.nlargest(2, "Enrollments")
    share = 100 * top2.Enrollments.sum() / tt.Enrollments.sum()
    st.warning(f"**Enrollment concentration:** the 2 most-enrolled instructors ({', '.join(top2.TeacherName)}) account for "
               f"**{share:.1f}%** of enrollments in the current view. Mean-based comparisons are therefore dominated by outliers - "
               "prefer the median chart above when judging whether rating drives demand.")
    fig, ax = plt.subplots(figsize=(9, 3.6))
    s = tt.sort_values("Enrollments", ascending=False)
    ax.bar(range(len(s)), s.Enrollments, color=[TIER_COL[t] for t in s.Tier])
    ax.set(xlabel="Instructor rank", ylabel="Enrollments", title="Enrollments per instructor (colour = rating tier)")
    st.pyplot(fig)
    plt.close(fig)

# ----------------------------------------------------------------------------- TAB 6 DATA
with tab6:
    st.subheader("Instructor-level data (current filter)")
    st.dataframe(tt.round(3), hide_index=True)
    st.download_button("Download instructor table (CSV)", tt.round(3).to_csv(index=False).encode("utf-8"),
                       "edupro_instructor_metrics.csv", "text/csv")
    st.caption("Mapping note: Transactions is the bridge table linking TeacherID and CourseID. A course appears with several instructors, "
               "so an instructor's 'courses' are the courses in which that instructor has enrollments.")
