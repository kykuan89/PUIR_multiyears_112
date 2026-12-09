from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import analysis as a

st.set_page_config(page_title="112–114 學年度跨年度問卷分析", layout="wide")


@st.cache_data(show_spinner="正在讀取問卷資料…")
def load_data(path: Path, modified: int) -> pd.DataFrame:
    return a.load_data(path)


def chart(group: pd.Series, answer: pd.Series, total: int, title: str, x_label: str) -> None:
    table, valid = a.cross_table(group, answer)
    st.subheader(title)
    if table.empty:
        st.info("目前條件下沒有有效配對答案。")
        return
    if not a.publishable(table, valid, total):
        st.warning("有效人數少於 10 人、排除人數為 1–9 人，或非零交叉格少於 10 人；結果可能不穩定，且有再識別風險，請謹慎解讀及限制分享。")
    st.caption(f"篩選後群體 {total:,} 人；有效配對 {valid:,} 人；未納入（缺漏或未辨識等）{total - valid:,} 人。各柱以該組有效配對人數為分母。")
    fig = px.bar(table, x="組別", y="百分比", color="答案", barmode="stack",
                 hover_data={"人數": True, "組內有效人數": True, "百分比": ":.1f"},
                 labels={"組別": x_label, "答案": "答案", "百分比": "組內百分比（%）"})
    fig.update_layout(yaxis_range=[0, 100])
    st.plotly_chart(fig, width="stretch")
    table["百分比"] = table["百分比"].round(1)
    st.dataframe(table, hide_index=True, width="stretch")


def required(years: tuple[str, ...], selected: tuple[str, ...]) -> bool:
    if not set(years).issubset(selected):
        st.info("此分析需要共同填答" + "、".join(years) + "；請在左側選取包含這些年度的群體。")
        return False
    return True


def engagement(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大一", "大二"), years):
        return
    st.write("大一 1–5 分與大二逐題是／否題題型不同；大二不適用不納入是非有效分母，不可解讀為同量尺成長。")
    names = [name for name, (start, _) in a.ENGAGEMENT.items() if start]
    name = st.selectbox("選擇近似題", names)
    start = a.ENGAGEMENT[name][0]
    if start is not None:
        chart(a.likert_group(df[start]), a.yes_no(df[f"engage2_{name}"]), len(df),
              f"{name}：大一起點與大二行為", "大一起點")
    if required(("大一", "大二", "大三"), years):
        st.write("三波串連：大一第 28 題十二項平均，以 3、4 分分組；大二 11 題中「是」占有效是非題的比例，以 50%、80% 分組，至少 8 題有效。切點歸較低組。")
        groups = a.engagement_groups(df)
        path = groups["大一掌握度"] + " → " + groups["大二是率"]
        chart(path, groups["大三投入"], len(df), "大一掌握度 × 大二是率 → 大三投入", "大一平均 → 大二是率")


def skills(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大一", "大三"), years):
        return
    st.write("大三是回溯自評及主觀歸因，不是客觀能力增值；大一近似題與大三不是同一前後測。")
    name = st.selectbox("選擇能力", list(a.SKILLS))
    start = a.SKILLS[name]
    group = a.likert_group(df[start]) if start else pd.Series("整體", index=df.index, dtype="string")
    chart(group, a.ability(df[f"skill_{name}"]), len(df), f"{name}：大三能力回溯", "大一起點" if start else "群體")


def teachers(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大二", "大三"), years):
        return
    st.write("兩年皆為逐項是／否；就學期間的累積觀察時間增加，不能將變化直接歸因於教師行為。")
    name = st.selectbox("選擇教師支持項目", list(a.TEACHERS))
    chart(a.yes_no(df[f"teacher2_{name}"]), a.yes_no(df[f"teacher3_{name}"]),
          len(df), f"{name}：大二與大三配對", "大二")


def resources(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大二", "大三"), years):
        return
    st.write("大二為使用或知曉狀態，大三為滿意度；「不適用」獨立顯示，不可推定是否使用或將比例相減。")
    name = st.selectbox("選擇資源", list(a.RESOURCES))
    text = df[f"resource2_{name}"].fillna("").str.strip()
    use = pd.Series(pd.NA, index=df.index, dtype="string")
    for prefix, label in (("是", "有使用"), ("否", "未使用"), ("不知道", "不知道")):
        use.loc[text.str.startswith(prefix)] = label
    chart(use, a.satisfaction(df[f"resource3_{name}"]), len(df), f"{name}：大二使用與大三評價", "大二使用狀態")


def career(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大一", "大二"), years):
        return
    st.write("大一、大二是主要方向；大三是方向明確題，不是相同量尺。")
    second = a.career2(df["career2"])
    chart(df["career1"].where(df["career1"].isin(a.CAREER1_OPTIONS)),
          second, len(df), "大一生涯目標 → 大二畢業規劃", "大一主要目標")
    if required(("大一", "大二", "大三"), years):
        first_direction = df["career1"].map({"進入職場": "有方向", "國內繼續升學": "有方向",
                                              "國外進修": "有方向", "尚無明確規劃": "未定"})
        second_direction = second.map({"就業": "有方向", "升學": "有方向", "還沒有想法": "未定"})
        positive = a.satisfaction(df["career3"]).map({"非常滿意": "正向", "滿意": "正向",
                                                      "不滿意": "非正向", "非常不滿意": "非正向"})
        st.caption("大一服兵役排除於方向路徑；大三中文標示滿意度、英文為同意量尺，暫稱正向。")
        chart(first_direction + " → " + second_direction, positive, len(df), "大一與大二方向 → 大三方向明確題", "大一 → 大二")
        name = st.selectbox("選擇大三計畫", list(a.PLANS))
        st.caption("大三計畫可同時選擇多項；每項分開計算。")
        field = "intern_plan3" if name == "校外實習" else f"plan_{name}"
        chart(second, a.yes_no(df[field]), len(df), f"大二規劃 → 大三計畫：{name}", "大二規劃")


def internships(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大二", "大三"), years):
        return
    st.write("大二為複選規劃，未勾選不等於明確否定；大三分別詢問曾參與及未來計畫，不代表因果。")
    plan = a.internship_plan(df["intern_plan2"])
    chart(plan, a.yes_no(df["intern_experience3"]), len(df), "大二實習規劃 → 大三曾參與校外實習", "大二")
    chart(plan, a.yes_no(df["intern_plan3"]), len(df), "大二實習規劃 → 大三未來實習計畫", "大二")
    st.caption("報告指出大三實習參與與效益題存在作答邏輯差異；此處不使用效益題推定參與。")


def work(df: pd.DataFrame, years: tuple[str, ...]) -> None:
    if not required(("大二", "大三"), years):
        return
    st.write("大一工讀由大二回溯；兩年大二工讀答案的回溯敘述可能不一致。此為描述性關聯，不代表因果。")
    first, second, third = (a.yes_no(df[f"work{n}"]) for n in (1, 2, 3))
    chart(first + " → " + second, third, len(df), "大一、大二工讀狀態 → 大三工讀狀態", "大一 → 大二")


def main() -> None:
    st.title("112–114 學年度跨年度問卷分析")
    st.caption("112 大一 → 113 大二 → 114 大三｜依報告第二部分呈現同一批學生的路徑與條件分布")
    try:
        df = load_data(a.DATA_PATH, a.DATA_PATH.stat().st_mtime_ns)
    except (OSError, ValueError, ImportError) as exc:
        st.error(f"無法讀取或辨識問卷資料：{exc}")
        st.stop()
    st.sidebar.header("選擇共同填答群體")
    selection = st.sidebar.radio("至少共同填答", ["大一＋大二＋大三", "大一＋大二", "大一＋大三", "大二＋大三"])
    years = tuple(selection.split("＋"))
    df = a.cohort(df, years)
    st.sidebar.caption("二年群體包含三年皆填者；預設三年共同填答 1,035 人。未對應紀錄不推測配對。")
    st.sidebar.subheader("學院、系所與班級")
    st.sidebar.caption(
        "依大二及大三班級推定系所；選項取聯集，全部留空表示不篩選。"
        "兩年系所不一致歸「其他」，不能據此確定轉系；缺一年的資料無法比對。"
        "班級優先使用大二，缺少時使用大三。"
    )
    filters = {}
    for column, label, order in (
        ("college", "選取學院", a.COLLEGE_ORDER),
        ("department", "選取系所", a.DEPARTMENT_ORDER),
        ("class", "選取班級", []),
    ):
        values = set(df[column].dropna()) | {"其他"}
        options = [value for value in order if value in values]
        options += sorted(values - set(options))
        filters[column] = st.sidebar.multiselect(label, options)
    if any(filters.values()):
        mask = pd.Series(False, index=df.index)
        for column, selected in filters.items():
            if selected:
                mask |= df[column].isin(selected)
        df = df.loc[mask]
    selected = st.sidebar.multiselect("大一生涯目標", a.CAREER1_OPTIONS, help="不選表示全部；選取後排除缺漏或未知答案。")
    if selected:
        df = df[df["career1"].isin(selected)]
    second = st.sidebar.multiselect("大二畢業規劃", a.CAREER2_OPTIONS, help="不選表示全部；選取後排除缺漏或未知答案。")
    if second:
        df = df[a.career2(df["career2"]).isin(second)]
    st.sidebar.metric("篩選後群體", f"{len(df):,} 人")
    st.warning("僅呈現彙總，不顯示個人紀錄。小群體及反覆交叉篩選可能洩露個人答案或造成再識別；請嚴格限制存取與發布。")
    if df.empty:
        st.info("目前篩選條件下沒有資料，請調整篩選條件。")
        return
    st.info("各分析只使用該圖所需題目皆有可辨識答案者；人數及排除數列於圖上方。關聯不代表因果，完整填答者可能有選樣偏差。")
    sections = {"學習投入": engagement, "能力回溯": skills, "教師支持": teachers, "學習資源": resources,
                "生涯方向": career, "實習規劃": internships, "工讀軌跡": work}
    section = st.radio("分析主題", list(sections), horizontal=True)
    sections[section](df, years)


if __name__ == "__main__":
    main()
