"""
EduPro - Instructor Performance & Course Quality Evaluation
Reproducible analysis script.  Run:  python analysis.py
Outputs: charts/*.png, results.json, teacher_profile.csv, master_dataset.csv
"""
import json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "EduPro_Online_Platform.xlsx")
OUT = os.path.join(BASE, "charts")
os.makedirs(OUT, exist_ok=True)

sns.set_theme(style="whitegrid", font_scale=1.0)
BLUE, ORANGE, GREEN, RED, GREY = "#2F5D9E", "#E08A2E", "#3C9D6B", "#C8453F", "#7A8794"
TIER_COL = {"Low": RED, "Mid": ORANGE, "High": GREEN}


def save(name):
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, name), dpi=150, bbox_inches="tight")
    plt.close()


# ------------------------------------------------------------------ 1. LOAD + INTEGRATE
sheets = pd.read_excel(DATA, sheet_name=None)
T, C, X = sheets["Teachers"], sheets["Courses"], sheets["Transactions"]

checks = {
    "teachers": len(T), "courses": len(C), "transactions": len(X), "users": len(sheets["Users"]),
    "missing_values_total": int(sum(s.isna().sum().sum() for s in sheets.values())),
    "duplicate_rows_total": int(sum(s.duplicated().sum() for s in sheets.values())),
    "orphan_teacher_ids_in_transactions": len(set(X.TeacherID) - set(T.TeacherID)),
    "orphan_course_ids_in_transactions": len(set(X.CourseID) - set(C.CourseID)),
    "teachers_with_transactions": int(X.TeacherID.nunique()),
    "courses_with_transactions": int(X.CourseID.nunique()),
}
tpc = X.groupby("CourseID").TeacherID.nunique()
cpt = X.groupby("TeacherID").CourseID.nunique()
checks["teachers_per_course_min"] = int(tpc.min())
checks["teachers_per_course_max"] = int(tpc.max())
checks["teachers_per_course_median"] = float(tpc.median())
checks["courses_per_teacher_min"] = int(cpt.min())
checks["courses_per_teacher_max"] = int(cpt.max())
checks["courses_per_teacher_median"] = float(cpt.median())

master = X.merge(C, on="CourseID", how="left").merge(T, on="TeacherID", how="left", suffixes=("_txn", "_teacher"))
master["ExpertiseMatchesCategory"] = master.Expertise == master.CourseCategory
checks["expertise_matches_category_pct"] = round(100 * master.ExpertiseMatchesCategory.mean(), 1)
master.to_csv(os.path.join(BASE, "master_dataset.csv"), index=False)

# ------------------------------------------------------------------ 2. TEACHER PROFILE TABLE
g = master.groupby("TeacherID")
tp = T.set_index("TeacherID").copy()
tp["Enrollments"] = g.size()
tp["CoursesTaught"] = g.CourseID.nunique()
tp["AvgCourseRating"] = g.CourseRating.mean()
tp["CourseRatingStd"] = g.CourseRating.std()
tp["RatingConsistencyIndex"] = 1 - tp.CourseRatingStd / tp.AvgCourseRating
tp["Tier"] = pd.qcut(tp.TeacherRating, 3, labels=["Low", "Mid", "High"])
tp["ExpBand"] = pd.cut(tp.YearsOfExperience, [0, 2, 4, 6, 8, 12, 30],
                       labels=["1-2", "3-4", "5-6", "7-8", "9-12", "13+"])
tp.reset_index().to_csv(os.path.join(BASE, "teacher_profile.csv"), index=False)

R = {"data_checks": checks}

# ------------------------------------------------------------------ 3. DISTRIBUTIONS
R["teacher_rating"] = T.TeacherRating.describe().round(3).to_dict()
R["course_rating"] = C.CourseRating.describe().round(3).to_dict()
R["teacher_age"] = T.Age.describe().round(2).to_dict()
R["teacher_exp"] = T.YearsOfExperience.describe().round(2).to_dict()
R["teacher_rating_skew"] = round(float(T.TeacherRating.skew()), 3)
R["rating_band_counts_teacher"] = dict(zip(["1-2", "2-3", "3-4", "4-5"], np.histogram(T.TeacherRating, [1, 2, 3, 4, 5])[0].tolist()))
R["rating_band_counts_course"] = dict(zip(["1-2", "2-3", "3-4", "4-5"], np.histogram(C.CourseRating, [1, 2, 3, 4, 5])[0].tolist()))
R["gender_counts"] = T.Gender.value_counts().to_dict()
R["expertise_counts"] = T.Expertise.value_counts().to_dict()

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
sns.histplot(T.TeacherRating, bins=12, color=BLUE, ax=ax[0], kde=True)
ax[0].axvline(T.TeacherRating.mean(), color=RED, ls="--", label=f"Mean {T.TeacherRating.mean():.2f}")
ax[0].set(title="Distribution of Teacher Ratings", xlabel="Teacher rating", ylabel="Teachers")
ax[0].legend()
sns.histplot(C.CourseRating, bins=12, color=ORANGE, ax=ax[1], kde=True)
ax[1].axvline(C.CourseRating.mean(), color=RED, ls="--", label=f"Mean {C.CourseRating.mean():.2f}")
ax[1].set(title="Distribution of Course Ratings", xlabel="Course rating", ylabel="Courses")
ax[1].legend()
save("fig01_rating_distributions.png")

fig, ax = plt.subplots(1, 3, figsize=(14, 4))
sns.histplot(T.Age, bins=10, color=BLUE, ax=ax[0])
ax[0].set(title="Instructor Age", xlabel="Age")
sns.histplot(T.YearsOfExperience, bins=12, color=GREEN, ax=ax[1])
ax[1].set(title="Years of Experience", xlabel="Years")
ec = T.Expertise.value_counts().sort_values()
ax[2].barh(ec.index, ec.values, color=ORANGE)
ax[2].set(title="Instructors by Expertise", xlabel="Instructors")
save("fig02_instructor_profile.png")

# leaderboard
cols_lb = ["TeacherID", "TeacherName", "Expertise", "YearsOfExperience", "TeacherRating", "Enrollments", "AvgCourseRating"]
top = tp.sort_values("TeacherRating", ascending=False).head(10)
bot = tp.sort_values("TeacherRating").head(10)
R["top10"] = top.reset_index()[cols_lb].round(2).to_dict("records")
R["bottom10"] = bot.reset_index()[cols_lb].round(2).to_dict("records")
fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
ax[0].barh(top.TeacherName[::-1], top.TeacherRating[::-1], color=GREEN)
ax[0].set(title="Top 10 Instructors", xlabel="Teacher rating", xlim=(0, 5))
ax[1].barh(bot.TeacherName[::-1], bot.TeacherRating[::-1], color=RED)
ax[1].set(title="Bottom 10 Instructors", xlabel="Teacher rating", xlim=(0, 5))
save("fig03_top_bottom_instructors.png")


# ------------------------------------------------------------------ 4. EXPERIENCE vs PERFORMANCE
def corr(a, b, df=tp):
    p, pp = stats.pearsonr(df[a], df[b])
    s, sp = stats.spearmanr(df[a], df[b])
    return {"pearson_r": round(p, 3), "pearson_p": round(pp, 4), "spearman_rho": round(s, 3), "spearman_p": round(sp, 4)}


R["corr_exp_teacherrating"] = corr("YearsOfExperience", "TeacherRating")
R["corr_exp_courserating"] = corr("YearsOfExperience", "AvgCourseRating")
R["corr_teacher_course_rating"] = corr("TeacherRating", "AvgCourseRating")
R["corr_age_teacherrating"] = corr("Age", "TeacherRating")
R["corr_teacherrating_enroll"] = corr("TeacherRating", "Enrollments")
R["corr_exp_enroll"] = corr("YearsOfExperience", "Enrollments")
R["corr_teacher_course_rating_txn_level"] = round(float(master.TeacherRating.corr(master.CourseRating)), 4)
sl = stats.linregress(tp.YearsOfExperience, tp.TeacherRating)
R["regression_exp_teacherrating"] = {"slope_per_year": round(sl.slope, 4), "intercept": round(sl.intercept, 3),
                                     "r2": round(sl.rvalue ** 2, 3), "p": float(sl.pvalue)}
for cap in (6, 8, 10):
    lo = tp[tp.YearsOfExperience <= cap]
    hi = tp[tp.YearsOfExperience > cap]
    R[f"slope_exp_le_{cap}"] = round(stats.linregress(lo.YearsOfExperience, lo.TeacherRating).slope, 3)
    R[f"slope_exp_gt_{cap}"] = round(stats.linregress(hi.YearsOfExperience, hi.TeacherRating).slope, 3) if len(hi) > 3 else None

band = tp.groupby("ExpBand", observed=True).agg(Instructors=("TeacherRating", "size"), AvgTeacherRating=("TeacherRating", "mean"),
                                              AvgCourseRating=("AvgCourseRating", "mean"),
                                              MedianEnrollments=("Enrollments", "median")).round(3)
R["exp_band_table"] = band.reset_index().astype({"ExpBand": str}).to_dict("records")

fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
sns.regplot(data=tp, x="YearsOfExperience", y="TeacherRating", ax=ax[0], color=BLUE, line_kws={"color": RED})
ax[0].set(title=f"Experience vs Teacher Rating (r = {R['corr_exp_teacherrating']['pearson_r']})",
          xlabel="Years of experience", ylabel="Teacher rating")
sns.regplot(data=tp, x="YearsOfExperience", y="AvgCourseRating", ax=ax[1], color=ORANGE, line_kws={"color": RED})
ax[1].set(title=f"Experience vs Avg Course Rating (r = {R['corr_exp_courserating']['pearson_r']})",
          xlabel="Years of experience", ylabel="Avg rating of instructor's courses")
save("fig04_experience_scatter.png")

fig, ax = plt.subplots(figsize=(7.5, 4.3))
ax.bar(band.index.astype(str), band.AvgTeacherRating, color=BLUE, label="Teacher rating")
ax.plot(band.index.astype(str), band.AvgCourseRating, color=ORANGE, marker="o", lw=2.5, label="Avg course rating")
for i, v in enumerate(band.AvgTeacherRating):
    ax.text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=9)
ax.set(title="Average rating by experience band (years)", xlabel="Years of experience", ylabel="Rating", ylim=(0, 5))
ax.legend(loc="lower right")
save("fig05_experience_bands.png")

# ------------------------------------------------------------------ 5. COURSE QUALITY
cat = C.groupby("CourseCategory").CourseRating.agg(["mean", "std", "min", "max", "count"]).round(3).sort_values("mean", ascending=False)
lvl = C.groupby("CourseLevel").CourseRating.agg(["mean", "std", "count"]).round(3)
typ = C.groupby("CourseType").CourseRating.agg(["mean", "std", "count"]).round(3)
R["category_table"] = cat.reset_index().to_dict("records")
R["level_table"] = lvl.reset_index().to_dict("records")
R["type_table"] = typ.reset_index().to_dict("records")
a_lvl = stats.f_oneway(*[v.CourseRating.values for _, v in C.groupby("CourseLevel")])
a_cat = stats.f_oneway(*[v.CourseRating.values for _, v in C.groupby("CourseCategory")])
R["anova_level"] = {"F": round(float(a_lvl.statistic), 3), "p": round(float(a_lvl.pvalue), 3)}
R["anova_category"] = {"F": round(float(a_cat.statistic), 3), "p": round(float(a_cat.pvalue), 3)}

fig, ax = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [2.2, 1]})
order = cat.index.tolist()
sns.barplot(data=C, y="CourseCategory", x="CourseRating", order=order, color=BLUE, ax=ax[0], errorbar="sd")
ax[0].axvline(C.CourseRating.mean(), color=RED, ls="--", label="Platform mean")
ax[0].legend()
ax[0].set(title="Course rating by category (mean +/- SD)", xlabel="Course rating", ylabel="")
sns.boxplot(data=C, x="CourseLevel", y="CourseRating", order=["Beginner", "Intermediate", "Advanced"],
            hue="CourseLevel", palette=[GREEN, ORANGE, RED], legend=False, ax=ax[1])
ax[1].set(title="Course rating by level", xlabel="", ylabel="Course rating")
save("fig06_course_rating_category_level.png")

pivot = C.pivot_table(index="CourseCategory", columns="CourseLevel", values="CourseRating", aggfunc="mean")[["Beginner", "Intermediate", "Advanced"]]
plt.figure(figsize=(7.5, 6))
sns.heatmap(pivot, annot=True, fmt=".2f", cmap="RdYlGn", vmin=1, vmax=5, linewidths=.5, cbar_kws={"label": "Avg course rating"})
plt.title("Course quality heatmap: Category x Level\n(blank = no course in that cell)")
plt.ylabel("")
plt.xlabel("")
save("fig07_heatmap_category_level.png")

gl = master.groupby(["Gender", "CourseLevel"]).CourseRating.mean().unstack()[["Beginner", "Intermediate", "Advanced"]]
glc = pd.crosstab(master.Gender, master.CourseLevel, normalize="index")[["Beginner", "Intermediate", "Advanced"]] * 100
R["gender_level_rating"] = gl.round(3).to_dict("index")
R["gender_level_share_pct"] = glc.round(1).to_dict("index")
R["gender_teacher_rating"] = T.groupby("Gender").TeacherRating.mean().round(3).to_dict()
tt = stats.ttest_ind(T[T.Gender == "Male"].TeacherRating, T[T.Gender == "Female"].TeacherRating)
R["gender_ttest_p"] = round(float(tt.pvalue), 3)
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
gl.plot(kind="bar", ax=ax[0], color=[GREEN, ORANGE, RED], rot=0)
ax[0].set(title="Avg course rating: instructor gender x level", ylabel="Avg course rating", xlabel="", ylim=(0, 4))
glc.plot(kind="bar", ax=ax[1], color=[GREEN, ORANGE, RED], rot=0)
ax[1].set(title="Share of enrollments by level (%)", ylabel="%", xlabel="")
save("fig08_gender_level.png")

fig, ax = plt.subplots(figsize=(6.5, 5))
sc = ax.scatter(tp.TeacherRating, tp.AvgCourseRating, s=np.clip(tp.Enrollments / 8, 25, 400), c=tp.YearsOfExperience,
                cmap="viridis", alpha=.8, edgecolor="white")
plt.colorbar(sc, label="Years of experience")
ax.set(title=f"Teacher rating vs avg course rating (r = {R['corr_teacher_course_rating']['pearson_r']})\nbubble size = enrollments",
       xlabel="Teacher rating", ylabel="Avg course rating of taught courses")
save("fig09_teacher_vs_course_rating.png")

# ------------------------------------------------------------------ 6. INSTRUCTOR TIERS
tier = tp.groupby("Tier", observed=True).agg(Instructors=("TeacherRating", "size"), RatingMin=("TeacherRating", "min"),
                                              RatingMax=("TeacherRating", "max"), AvgTeacherRating=("TeacherRating", "mean"),
                                              AvgCourseRating=("AvgCourseRating", "mean"), AvgExperience=("YearsOfExperience", "mean"),
                                              TotalEnrollments=("Enrollments", "sum"), MeanEnrollments=("Enrollments", "mean"),
                                              MedianEnrollments=("Enrollments", "median"),
                                              AvgConsistency=("RatingConsistencyIndex", "mean")).round(3)
tier["EnrollmentShare"] = (100 * tier.TotalEnrollments / tier.TotalEnrollments.sum()).round(1)
R["tier_table"] = tier.reset_index().astype({"Tier": str}).to_dict("records")
big2 = tp.Enrollments.nlargest(2).index.tolist()
R["top2_enrollment_teachers"] = tp.loc[big2, ["TeacherName", "Expertise", "YearsOfExperience", "TeacherRating", "Enrollments"]].reset_index().round(2).to_dict("records")
R["top2_enrollment_share_pct"] = round(100 * tp.loc[big2, "Enrollments"].sum() / tp.Enrollments.sum(), 1)
R["top10_enrollment_share_pct"] = round(100 * tp.Enrollments.nlargest(10).sum() / tp.Enrollments.sum(), 1)
v = np.sort(tp.Enrollments.values)
n = len(v)
R["enrollment_gini"] = round(float((2 * np.sum(np.arange(1, n + 1) * v)) / (n * v.sum()) - (n + 1) / n), 3)
tp2 = tp.drop(big2)
pr = stats.pearsonr(tp2.TeacherRating, tp2.Enrollments)
R["corr_teacherrating_enroll_excl_top2"] = {"pearson_r": round(float(pr[0]), 3), "pearson_p": round(float(pr[1]), 3)}
R["tier_excl_top2_mean_enroll"] = tp2.groupby("Tier", observed=True).Enrollments.mean().round(1).to_dict()
R["tier_excl_top2_median_enroll"] = tp2.groupby("Tier", observed=True).Enrollments.median().round(1).to_dict()
R["anova_tier_course_rating_p"] = round(float(stats.f_oneway(*[v_.AvgCourseRating.values for _, v_ in tp.groupby("Tier", observed=True)]).pvalue), 3)

fig, ax = plt.subplots(1, 3, figsize=(14, 4.2))
cols = [TIER_COL[t] for t in tier.index]
ax[0].bar(tier.index.astype(str), tier.AvgCourseRating, color=cols)
ax[0].set(title="Avg course rating by instructor tier", ylim=(0, 5), ylabel="Avg course rating")
for i, v_ in enumerate(tier.AvgCourseRating):
    ax[0].text(i, v_ + .05, f"{v_:.2f}", ha="center")
ax[1].bar(tier.index.astype(str), tier.TotalEnrollments, color=cols)
ax[1].set(title="Total enrollments by tier", ylabel="Enrollments")
for i, v_ in enumerate(tier.TotalEnrollments):
    ax[1].text(i, v_ + 80, f"{int(v_):,}", ha="center")
ex2 = tp2.groupby("Tier", observed=True).Enrollments.median()
ax[2].bar(ex2.index.astype(str), ex2.values, color=cols)
ax[2].set(title="Median enrollments per instructor\n(excluding top-2 outliers)", ylabel="Enrollments")
for i, v_ in enumerate(ex2.values):
    ax[2].text(i, v_ + 1, f"{v_:.0f}", ha="center")
save("fig10_tier_comparison.png")

srt = tp.sort_values("Enrollments", ascending=False)
fig, ax = plt.subplots(1, 2, figsize=(13, 4.3))
ax[0].bar(range(len(srt)), srt.Enrollments, color=[GREEN if i < 2 else GREY for i in range(len(srt))])
ax[0].set(title="Enrollments per instructor (sorted)", xlabel="Instructor rank", ylabel="Enrollments")
cum = srt.Enrollments.cumsum() / srt.Enrollments.sum() * 100
ax[1].plot(range(1, len(srt) + 1), cum, color=BLUE, lw=2.5)
ax[1].axhline(50, color=GREY, ls=":")
ax[1].set(title="Cumulative share of enrollments", xlabel="Number of top instructors", ylabel="% of all enrollments")
save("fig11_enrollment_concentration.png")

# ------------------------------------------------------------------ 7. EXPERTISE INSIGHTS
ex = tp.groupby("Expertise").agg(Instructors=("TeacherRating", "size"), AvgTeacherRating=("TeacherRating", "mean"),
                                 AvgExperience=("YearsOfExperience", "mean"), AvgCourseRating=("AvgCourseRating", "mean"),
                                 Enrollments=("Enrollments", "sum"), AvgConsistency=("RatingConsistencyIndex", "mean")).round(3)
ex["Gap_Teacher_minus_Course"] = (ex.AvgTeacherRating - ex.AvgCourseRating).round(3)
ex = ex.sort_values("AvgTeacherRating", ascending=False)
R["expertise_table"] = ex.reset_index().to_dict("records")
R["expertise_anova_teacher_rating_p"] = round(float(stats.f_oneway(*[v_.TeacherRating.values for _, v_ in T.groupby("Expertise") if len(v_) > 1]).pvalue), 3)
fig, ax = plt.subplots(figsize=(11, 5))
xx = np.arange(len(ex))
w = .4
ax.bar(xx - w / 2, ex.AvgTeacherRating, w, color=BLUE, label="Avg teacher rating")
ax.bar(xx + w / 2, ex.AvgCourseRating, w, color=ORANGE, label="Avg course rating")
ax.set_xticks(xx)
ax.set_xticklabels([f"{e}\n(n={k})" for e, k in zip(ex.index, ex.Instructors)], rotation=35, ha="right", fontsize=8.5)
ax.set(title="Expertise areas: instructor rating vs course rating", ylabel="Rating", ylim=(0, 5))
ax.legend()
save("fig12_expertise_comparison.png")

# ------------------------------------------------------------------ 8. KPIs
KPI = {
    "Average Teacher Rating": round(float(T.TeacherRating.mean()), 2),
    "Average Course Rating": round(float(C.CourseRating.mean()), 2),
    "Rating Consistency Index (mean)": round(float(tp.RatingConsistencyIndex.mean()), 3),
    "Experience Impact Score (rating pts per extra year)": round(float(sl.slope), 3),
    "Experience Impact (correlation r)": round(float(sl.rvalue), 3),
    "Enrollment Influence Ratio (High vs Low tier, mean enrollments)": round(float(tier.loc['High', 'MeanEnrollments'] / tier.loc['Low', 'MeanEnrollments']), 2),
    "Enrollment Influence Ratio (High vs Low tier, median enrollments)": round(float(tier.loc['High', 'MedianEnrollments'] / tier.loc['Low', 'MedianEnrollments']), 2),
    "High-tier share of enrollments (%)": float(tier.loc["High", "EnrollmentShare"]),
}
R["KPIs"] = KPI

with open(os.path.join(BASE, "results.json"), "w") as f:
    json.dump(R, f, indent=2, default=str)
print("Done. Charts ->", OUT)
print(json.dumps(KPI, indent=2))
