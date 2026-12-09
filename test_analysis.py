import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

import analysis as a


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = a.load_data()
        cls.complete = a.cohort(cls.data, ("大一", "大二", "大三"))

    def test_cohorts_and_report_baselines(self):
        self.assertEqual(len(self.data), 2092)
        self.assertEqual(len(self.complete), 1035)
        self.assertEqual(len(a.cohort(self.data, ("大一", "大二"))), 1308)
        self.assertEqual(len(a.cohort(self.data, ("大一", "大三"))), 1146)
        self.assertEqual(len(a.cohort(self.data, ("大二", "大三"))), 1214)
        groups = a.engagement_groups(self.complete)
        self.assertEqual(groups.notna().all(axis=1).sum(), 990)
        low = groups[(groups["大一掌握度"] == "≤3") & (groups["大二是率"] == "≤50%")]
        self.assertEqual(len(low), 68)
        self.assertEqual(low["大三投入"].eq("認真／非常認真").sum(), 19)
        self.assertEqual(a.internship_plan(self.complete["intern_plan2"]).eq("有勾選實習").sum(), 798)
        self.assertEqual(a.yes_no(self.complete["intern_experience3"]).eq("是").sum(), 145)
        self.assertEqual(a.yes_no(self.complete["teacher2_老師關心"]).eq("是").sum(), 893)

    def test_scores_and_engagement_missing(self):
        self.assertEqual(a.score(pd.Series(["４", "6不知道", None, "3"])).dropna().tolist(), [4, 3])
        row = {f"q28_{n}": "3" for n in range(1, 13)}
        row.update({f"engage2_{name}": "不適用" for name in a.ENGAGEMENT})
        row["engage3"] = "認真 (Committed)"
        for name in list(a.ENGAGEMENT)[:8]:
            row[f"engage2_{name}"] = "是" if name in list(a.ENGAGEMENT)[:4] else "否"
        row2 = row.copy()
        row2[f"engage2_{list(a.ENGAGEMENT)[7]}"] = "不適用"
        groups = a.engagement_groups(pd.DataFrame([row, row2], dtype="string"))
        self.assertEqual(groups.loc[0, "大一掌握度"], "≤3")
        self.assertEqual(groups.loc[0, "大二是率"], "≤50%")
        self.assertTrue(pd.isna(groups.loc[1, "大二是率"]))

    def test_internship_requires_known_complete_answer(self):
        answers = pd.Series(["國內實習 (Domestic internship);國外交換;", "國外遊學;", "國外交換;其他;", None], dtype="string")
        parsed = a.internship_plan(answers)
        self.assertEqual(parsed.iloc[:2].tolist(), ["有勾選實習", "未勾選實習"])
        self.assertTrue(parsed.iloc[2:].isna().all())

    def test_pair_denominator_and_na(self):
        table, valid = a.cross_table(pd.Series(["A", "A", "A", None]), pd.Series(["是", "否", None, "是"]))
        self.assertEqual(valid, 2)
        self.assertEqual(table["組內有效人數"].tolist(), [2, 2])
        self.assertEqual(table["百分比"].tolist(), [50.0, 50.0])
        self.assertTrue(pd.isna(a.yes_no(pd.Series(["不適用"])).iloc[0]))

    def test_sensitive_fields_are_not_retained(self):
        self.assertTrue({"gender", "entry", "class2", "class3"}.isdisjoint(self.data.columns))
        self.assertNotIn("諮商輔導", a.RESOURCES)
        sensitive = ("帳號", "姓名", "學號", "性別", "入學管道", "經濟", "諮商")
        self.assertFalse(any(term in question for _, question in a.FIELDS.values() for term in sensitive))
        self.assertEqual(set(self.data.columns), set(a.FIELDS) - {"class2", "class3"} | {"college", "department", "class"})

    def test_program_classification_across_years(self):
        data = pd.DataFrame({
            "class2": ["法律原專二A", "應化二A", "企管二A", "資傳二A", None, "社工二A", "未知二A", None],
            "class3": ["法律原專三A", "資工三A", "行銷與數位經營三B", "人工智慧三A", "英三A", None, "英三A", None],
        }, index=[3, 5, 7, 9, 11, 13, 15, 17])
        result = a.classify_programs(data)
        self.assertEqual(result.loc[3].tolist(), ["人文暨社會科學學院", "法律原住民專班", "法律原專二A"])
        self.assertEqual(result.loc[5].tolist(), ["其他"] * 3)
        self.assertEqual(result.loc[7].tolist(), ["管理學院", "企管系", "企管二A"])
        self.assertEqual(result.loc[9].tolist(), ["資訊學院", "資傳系", "資傳二A"])
        self.assertEqual(result.loc[11].tolist(), ["外語學院", "英文系", "英三A"])
        self.assertEqual(result.loc[13].tolist(), ["人文暨社會科學學院", "社工系", "社工二A"])
        self.assertEqual(result.loc[15].tolist(), ["未分類"] * 3)
        self.assertEqual(result.loc[17].tolist(), ["未提供"] * 3)

    def test_filters_and_small_groups_in_app(self):
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "1,035 人")
        app.multiselect[1].select("應化系")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "58 人")
        self.assertEqual(len(app.get("plotly_chart")), 2)

        app.multiselect[3].select("國外進修")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "8 人")
        self.assertEqual(len(app.get("plotly_chart")), 2)
        self.assertTrue(any("再識別風險" in warning.value for warning in app.warning))

        app.multiselect[1].set_value(["應化系"])
        app.multiselect[2].select("社工二A")
        app.multiselect[3].set_value([])
        app.multiselect[4].select("就業")
        app.run()
        expected = self.complete[
            (self.complete["department"].eq("應化系") | self.complete["class"].eq("社工二A"))
            & a.career2(self.complete["career2"]).eq("就業")
        ]
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, f"{len(expected):,} 人")

        app.multiselect[1].set_value(["其他"])
        app.multiselect[2].set_value([])
        app.multiselect[4].set_value([])
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "2 人")
        self.assertEqual(len(app.get("plotly_chart")), 2)

        app.multiselect[1].set_value([])
        next(widget for widget in app.radio if widget.label == "至少共同填答").set_value("大一＋大三")
        app.run()
        app.multiselect[2].select("應化三B")
        app.run()
        cohort = a.cohort(self.data, ("大一", "大三"))
        expected = cohort["class"].eq("應化三B").sum()
        self.assertGreater(expected, 0)
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, f"{expected:,} 人")

    def test_career_plan_choices_in_app(self):
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()
        next(widget for widget in app.radio if widget.label == "分析主題").set_value("生涯方向")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox[0].options, list(a.PLANS))
        app.selectbox[0].set_value("校外實習")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("plotly_chart")), 3)

    def test_small_cells_and_exclusions_are_not_publishable(self):
        table, valid = a.cross_table(pd.Series(["A"] * 20), pd.Series(["是"] * 19 + ["否"]))
        self.assertFalse(a.publishable(table, valid, 20))
        table, valid = a.cross_table(pd.Series(["A"] * 21), pd.Series(["是"] * 20 + [None]))
        self.assertFalse(a.publishable(table, valid, 21))
        table, valid = a.cross_table(pd.Series(["A"] * 20), pd.Series(["是"] * 10 + ["否"] * 10))
        self.assertTrue(a.publishable(table, valid, 20))


if __name__ == "__main__":
    unittest.main()
