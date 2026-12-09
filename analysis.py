"""112–114 學年度問卷的欄位與配對分析。"""

from pathlib import Path
import re
import unicodedata

import pandas as pd

DATA_PATH = Path(__file__).with_name("112-114學年度問卷合併與填答統計_去識別.xlsx")

ENGAGEMENT = {
    "掌握／整理重點": ("q28_12", "能整理上課重點"),
    "遇到問題求助": ("q28_7", "遇到課業難題會上網找資料或向人請教"),
    "準時上課": ("q25_10", "會提前或準時到教室上課"),
    "連結新舊知識": (None, "念書時會把正在學習的知識和過去所學做連結"),
    "參與社群課程": (None, "樂於參與老師用"),
    "準時完成作業": ("q25_11", "會準時完成老師指定的作業"),
    "妥善規劃時間": ("q28_8", "能妥善規劃課業學習的時間"),
    "學習得心應手": ("q28_4", "對課業的學習得心應手"),
    "達到教師期望": (None, "會盡力表現以達到或超越教師期望"),
    "滿意學業表現": ("q28_5", "對於自己目前的學業表現感到滿意"),
    "團體合作": ("q28_9", "容易與同學共同完成團體作業"),
}
SKILLS = {
    "專業能力": "q28_4", "溝通表達": "q28_11", "團隊合作": "q28_9",
    "問題解決能力": "q27_8", "自主探索學習": "q27_3",
    "分析思考": None, "領導力": None, "創新能力": None, "人際互動": None, "外語能力": None,
}
TEACHERS = {
    "老師關心": "有沒有老師關心您",
    "老師啟發": "有沒有老師能啟發您",
    "認真上課的老師": "有沒有碰到專心認真上課的老師",
}
RESOURCES = {
    "學習輔導": "學生學習輔導方案",
    "生活／導師輔導": "生活相關輔導",
    "職涯輔導": "職涯輔導",
    "外語學習輔導": "外語教學中心學習輔導",
    "國際化資源": "國際化資源",
}
PLANS = {
    "專業證照": "專業證照考試", "校外實習": "校外實習", "研究所": "申請(考)研究所",
    "外語能力鑑定": "外語能力鑑定考試", "公職": "公職考試", "遊留學": "遊留學",
}

# Each entry is (year, a unique substring of the original header).
FIELDS = {
    "combination": ("", "填答組合"),
    "class2": ("大二", "系級"),
    "class3": ("大三", "班級"),
    "career1": ("大一", "31未來生涯規劃最主要的目標"),
    "career2": ("大二", "大學畢業後的規劃"),
    "work1": ("大二", "您一年級就學期間是否曾工讀"),
    "work2": ("大二", "您二年級就學期間是否曾工讀"),
    "work3": ("大三", "您三年級就學期間是否曾工讀"),
    "engage3": ("大三", "您在專業課程學習上的投入/認真程度"),
    "career3": ("大三", "對畢業後的生涯發展有明確方向與規劃"),
    "intern_plan2": ("大二", "就學期間,是否有以下的規劃或想法"),
    "intern_experience3": ("大三", "您參與過哪些課外活動"),
    "intern_plan3": ("大三", "大四或畢業後之規劃"),
}
for n in (10, 11):
    FIELDS[f"q25_{n}"] = ("大一", f"25-{n}")
for n in (3, 8):
    FIELDS[f"q27_{n}"] = ("大一", f"27-{n}")
for n in range(1, 13):
    FIELDS[f"q28_{n}"] = ("大一", f"28-{n}")
for name, (_, question) in ENGAGEMENT.items():
    FIELDS[f"engage2_{name}"] = ("大二", question)
for name in SKILLS:
    FIELDS[f"skill_{name}"] = ("大三", f"skills?).{name}")
for name, question in TEACHERS.items():
    FIELDS[f"teacher2_{name}"] = ("大二", question)
    FIELDS[f"teacher3_{name}"] = ("大三", question)
for name, question in RESOURCES.items():
    FIELDS[f"resource2_{name}"] = ("大二", question)
    FIELDS[f"resource3_{name}"] = ("大三", question)
for name, question in PLANS.items():
    if name != "校外實習":
        FIELDS[f"plan_{name}"] = ("大三", question)

CAREER1_OPTIONS = ["進入職場", "國內繼續升學", "國外進修", "尚無明確規劃", "服兵役"]
CAREER2_OPTIONS = ["就業", "升學", "還沒有想法"]

# 與 111 專案使用相同學院分類，並將 114 學年度更名視為同一系所。
PROGRAMS = [
    ("外語學院", "英文系", ("英",)),
    ("外語學院", "日文系", ("日",)),
    ("外語學院", "西文系", ("西",)),
    ("人文暨社會科學學院", "中文系", ("中",)),
    ("人文暨社會科學學院", "社工系", ("社工",)),
    ("人文暨社會科學學院", "台文系", ("台文",)),
    ("人文暨社會科學學院", "法律系", ("法律",)),
    ("人文暨社會科學學院", "大傳系", ("大傳",)),
    ("人文暨社會科學學院", "生態系", ("生態",)),
    ("人文暨社會科學學院", "法律原住民專班", ("法律原專",)),
    ("人文暨社會科學學院", "社工原住民專班", ("社工原專",)),
    ("理學院", "財工系", ("財工",)),
    ("理學院", "應化系", ("應化",)),
    ("理學院", "食營系", ("食營",)),
    ("理學院", "化科系", ("化科",)),
    ("管理學院", "國企系", ("國企",)),
    ("管理學院", "會計系", ("會計",)),
    ("管理學院", "觀光系", ("觀光",)),
    ("管理學院", "財金系", ("財金",)),
    ("資訊學院", "資管系", ("資管",)),
    ("資訊學院", "資工系", ("資工",)),
    ("資訊學院", "資科系", ("資科",)),
    ("國際學院", "國際資訊學士學位學程", ("國際資訊學士學位學程",)),
    ("國際學院", "寰宇外語教育學士學位學程", ("寰宇外語教育",)),
    ("國際學院", "寰宇管理學士學位學程", ("寰宇管理學程",)),
    ("管理學院", "企管系", ("企管", "行銷與數位經營")),
    ("資訊學院", "資傳系", ("資傳", "人工智慧")),
]
COLLEGE_ORDER = list(dict.fromkeys(college for college, _, _ in PROGRAMS))
DEPARTMENT_ORDER = [department for _, department, _ in PROGRAMS]
CLASS_PREFIXES = sorted(
    ((prefix, college, department) for college, department, prefixes in PROGRAMS for prefix in prefixes),
    key=lambda item: len(item[0]), reverse=True,
)


def classify_programs(df: pd.DataFrame) -> pd.DataFrame:
    def class_info(value: object, year: str) -> tuple[str, str, str] | None:
        if pd.isna(value):
            return None
        name = unicodedata.normalize("NFKC", str(value)).strip()
        if not name:
            return None
        for prefix, college, department in CLASS_PREFIXES:
            if re.match(rf"^{re.escape(prefix)}\s*[{year}]", name):
                return college, department, name
        return "未分類", "未分類", name

    def classify(row: pd.Series) -> tuple[str, str, str]:
        second = class_info(row["class2"], "二2")
        third = class_info(row["class3"], "三3")
        if second is None and third is None:
            return ("未提供",) * 3
        if any(info is not None and info[1] == "未分類" for info in (second, third)):
            return ("未分類",) * 3
        if second is not None and third is not None and second[1] != third[1]:
            return ("其他",) * 3
        chosen = second if second is not None else third
        assert chosen is not None
        return chosen

    return pd.DataFrame(
        [classify(row) for _, row in df[["class2", "class3"]].iterrows()],
        index=df.index, columns=["college", "department", "class"], dtype="string",
    )


def normalize(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value))


def load_data(path: Path = DATA_PATH) -> pd.DataFrame:
    headers = pd.read_excel(path, sheet_name="合併資料", nrows=0).columns
    selected = {}
    for key, (year, question) in FIELDS.items():
        matches = []
        for header in headers:
            text = normalize(str(header))
            needle = normalize(question)
            if year and not text.startswith(f"{year}|"):
                continue
            if key.startswith(("intern_experience3", "intern_plan3")) and "校外實習" not in text:
                continue
            if key.startswith("plan_") and "大四或畢業後之規劃" not in text:
                continue
            if re.match(r"q\d+_\d+$", key):
                if not re.search(re.escape(needle) + r"(?!\d)", text):
                    continue
            elif needle not in text:
                continue
            matches.append(header)
        if len(matches) != 1 or matches[0] in selected:
            raise ValueError(f"欄位 {key} 對應不唯一（{len(matches)} 個），請確認問卷版本。")
        selected[matches[0]] = key
    df = pd.read_excel(path, sheet_name="合併資料", usecols=list(selected)).rename(columns=selected)
    df = df.astype("string").apply(lambda col: col.str.strip().replace("", pd.NA))
    return df.join(classify_programs(df)).drop(columns=["class2", "class3"])


def cohort(df: pd.DataFrame, years: tuple[str, ...]) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    for year in years:
        mask &= df["combination"].str.contains(year, regex=False, na=False)
    return df.loc[mask].copy()


def score(series: pd.Series) -> pd.Series:
    values = series.map(lambda v: unicodedata.normalize("NFKC", str(v)).strip() if pd.notna(v) else "")
    return pd.to_numeric(values.where(values.isin(["1", "2", "3", "4", "5"])), errors="coerce")


def yes_no(series: pd.Series) -> pd.Series:
    text = series.fillna("").astype(str).str.strip()
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    result.loc[text.str.startswith("是")] = "是"
    result.loc[text.str.startswith("否")] = "否"
    return result


def engagement_groups(df: pd.DataFrame) -> pd.DataFrame:
    values = pd.concat([score(df[f"q28_{n}"]) for n in range(1, 13)], axis=1)
    mean = values.mean(axis=1).where(values.notna().all(axis=1))
    answers = pd.concat([yes_no(df[f"engage2_{name}"]) for name in ENGAGEMENT], axis=1)
    valid = answers.notna().sum(axis=1)
    rate = answers.eq("是").sum(axis=1) / valid.where(valid >= 8)
    groups = pd.DataFrame(index=df.index)
    groups["大一掌握度"] = pd.cut(mean, [-float("inf"), 3, 4, float("inf")],
                               labels=["≤3", ">3–4", ">4"]).astype("string")
    groups["大二是率"] = pd.cut(rate, [-float("inf"), .5, .8, float("inf")],
                             labels=["≤50%", ">50–80%", ">80%"]).astype("string")
    text = df["engage3"].fillna("").str.strip()
    groups["大三投入"] = pd.Series(pd.NA, index=df.index, dtype="string")
    groups.loc[text.str.startswith(("認真", "非常認真")), "大三投入"] = "認真／非常認真"
    groups.loc[text.str.startswith(("普通", "不認真", "非常不認真")), "大三投入"] = "其他"
    return groups


def likert_group(series: pd.Series) -> pd.Series:
    values = score(series)
    return pd.cut(values, [0, 2, 3, 5], labels=["低（1–2）", "中（3）", "高（4–5）"]).astype("string")


def ability(series: pd.Series) -> pd.Series:
    text = series.fillna("").str.strip()
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    result.loc[text.str.startswith("沒有提升")] = "沒有提升"
    result.loc[text.str.startswith("有提升") & text.str.contains("課程相關", regex=False)] = "提升（課程相關）"
    result.loc[text.str.startswith("有提升") & text.str.contains("課程無關", regex=False)] = "提升（課程無關）"
    return result


def satisfaction(series: pd.Series) -> pd.Series:
    text = series.fillna("").str.strip()
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    for label in ("非常不滿意", "不滿意", "非常滿意", "滿意", "不適用"):
        result.loc[text.str.startswith(label)] = label
    return result


def internship_plan(series: pd.Series) -> pd.Series:
    options = {"國內實習", "國外實習", "國外遊學", "國外交換", "畢業後國外進修"}
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    for index, value in series.dropna().items():
        tokens = [re.sub(r"\s*\([^)]*\)\s*$", "", part).strip()
                  for part in unicodedata.normalize("NFKC", value).split(";") if part.strip()]
        if tokens and set(tokens).issubset(options):
            result.loc[index] = "有勾選實習" if {"國內實習", "國外實習"} & set(tokens) else "未勾選實習"
    return result


def career2(series: pd.Series) -> pd.Series:
    text = series.fillna("").str.strip()
    result = pd.Series(pd.NA, index=series.index, dtype="string")
    for label in CAREER2_OPTIONS:
        result.loc[text.str.startswith(label)] = label
    return result


def cross_table(group: pd.Series, answer: pd.Series) -> tuple[pd.DataFrame, int]:
    pairs = pd.DataFrame({"組別": group, "答案": answer}).dropna()
    counts = pairs.groupby(["組別", "答案"], observed=True).size().rename("人數").reset_index()
    if not counts.empty:
        counts["組內有效人數"] = counts.groupby("組別")["人數"].transform("sum")
        counts["百分比"] = counts["人數"] / counts["組內有效人數"] * 100
    return counts, len(pairs)


def publishable(table: pd.DataFrame, valid: int, total: int, minimum: int = 10) -> bool:
    excluded = total - valid
    return (valid >= minimum and (excluded == 0 or excluded >= minimum)
            and (table["人數"] >= minimum).all())
