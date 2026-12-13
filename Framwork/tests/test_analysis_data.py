import csv
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = FRAMEWORK_ROOT.parent
sys.path.insert(0, str(FRAMEWORK_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT))

from Games.D2 import AttentionPracticeApp, _default_results_path
from game_pages.comprehension_page import ReadingPage
from game_pages.intro_page import SLEEP_HOURS_STORAGE
from game_pages.results_page import ResultsPage


class AnalysisDataTests(unittest.TestCase):
    def make_reading_page(self):
        question = SimpleNamespace(
            section_number=1,
            question_id="Q1",
            question="Question?",
            options=("First", "Second"),
            correct_option=2,
        )
        return SimpleNamespace(
            material=SimpleNamespace(topic_id="topic", language_code="en"),
            question_shown_at=datetime.now(timezone.utc),
            questions=(question,),
            question_index=0,
            controller=SimpleNamespace(reading_QA_results=[], QA_done=0),
            _cancel_question_timer=lambda: None,
            _finish_questions=lambda: None,
        )

    def test_sleep_ranges_use_analysis_safe_labels(self):
        self.assertEqual(SLEEP_HOURS_STORAGE["6-8"], "6_to_8")
        self.assertEqual(SLEEP_HOURS_STORAGE["8-10"], "8_to_10")

    def test_standalone_session_id_uses_participant_and_start_time(self):
        session_id = AttentionPracticeApp._make_session_id("Participant 1")
        self.assertRegex(session_id, r"^P01_\d{8}_\d{6}$")

    def test_d2_default_results_use_configured_results_folder(self):
        self.assertEqual(
            _default_results_path(),
            FRAMEWORK_ROOT
            / "data"
            / "results_files"
            / "attention_practice_results_v2.csv",
        )

    def test_comprehension_answers_store_correctness_and_utc_timestamps(self):
        page = self.make_reading_page()
        ReadingPage._record_answer(page, 1)

        answer = page.controller.reading_QA_results[0]
        self.assertEqual(answer["player_answer"], "Second")
        self.assertIs(answer["is_correct"], True)
        for field in ("show_question", "answer_timestamp"):
            self.assertTrue(answer[field].endswith("Z"))
            datetime.fromisoformat(answer[field].replace("Z", "+00:00"))

    def test_timeout_and_unknown_answers_have_null_correctness(self):
        for selected_index, is_unknown in ((None, False), (None, True)):
            with self.subTest(is_unknown=is_unknown):
                page = self.make_reading_page()
                ReadingPage._record_answer(
                    page, selected_index, is_unknown=is_unknown
                )
                self.assertIsNone(
                    page.controller.reading_QA_results[0]["is_correct"]
                )

    def test_results_write_fresh_anonymous_tables_and_score_answers(self):
        correct_answer = {
            "context_id": "topic-section-1",
            "topic_id": "topic",
            "language": "en",
            "section_number": 1,
            "question_id": "Q1",
            "question": "Question?",
            "correct_answer": "Second",
            "player_answer": "Second",
            "is_correct": True,
            "show_question": "2026-12-09T15:00:00.000Z",
            "answer_timestamp": "2026-12-09T15:00:02.000Z",
        }
        wrong_answer = {
            **correct_answer,
            "question_id": "Q2",
            "player_answer": "First",
            "is_correct": False,
        }
        controller = SimpleNamespace(
            participant_name=SimpleNamespace(get=lambda: "Private Name"),
            session_id="P01_20261209_150000",
            participant_id="Participant 1",
            participant_language="en",
            week_number=1,
            session_number=1,
            scheduled_activity="walking_break",
            activity_condition="walking_break",
            date_time="2026-12-09T15:00:00.000Z",
            random_seed="seed",
            questionnaire_answers={"sleep_hours": "6_to_8"},
            post_test_answers={},
            d2_results={
                "d2_pre_break_total_correct": 22,
                "d2_pre_break_total_wrong": 0,
                "d2_pre_break_total_missed": 5,
                "d2_pre_break_percent_correct": 81.48,
                "d2_pre_break_mean_round_elapsed_ms": 14786.33,
                "d2_pre_break_enter_presses": 3,
            },
            pasat_results={},
            QA_done=2,
            reading_QA_results=[correct_answer, wrong_answer],
            reading_sections_read=2,
            study_sections_read={"study_1": 1, "study_2": 1},
            game_timestamps={
                "study_1": [
                    ("2026-12-09T14:58:00.000Z", "2026-12-09T14:59:00.000Z")
                ],
                "study_2": [
                    ("2026-12-09T15:02:00.000Z", "2026-12-09T15:03:00.000Z")
                ],
                "d2_pre": [
                    ("2026-12-09T15:00:03.000Z", "2026-12-09T15:01:09.000Z")
                ],
                "comprehension": [
                    ("2026-12-09T15:00:00.000Z", "2026-12-09T15:01:00.000Z")
                ]
            },
        )

        class SaveHarness:
            save_df = ResultsPage.save_df

            def __init__(self):
                self.dataframe_folder_path = None
                self.controller = controller

            @staticmethod
            def quit_app():
                pass

        with tempfile.TemporaryDirectory() as output_folder:
            harness = SaveHarness()
            harness.dataframe_folder_path = Path(output_folder)
            legacy_main = Path(output_folder) / "main_df.csv"
            legacy_contents = "participant_name,date_time\nTEST_ONLY,old\n"
            legacy_main.write_text(legacy_contents, encoding="utf-8")
            ResultsPage.save_results(harness)

            with (Path(output_folder) / "main_df_v2.csv").open(
                newline="", encoding="utf-8"
            ) as file:
                main_row = next(csv.DictReader(file))
            with (Path(output_folder) / "games_times_df_v2.csv").open(
                newline="", encoding="utf-8"
            ) as file:
                game_rows = list(csv.DictReader(file))
            with (Path(output_folder) / "read_df_v2.csv").open(
                newline="", encoding="utf-8"
            ) as file:
                read_rows = list(csv.DictReader(file))
            self.assertEqual(
                legacy_main.read_text(encoding="utf-8"), legacy_contents
            )

        self.assertNotIn("participant_name", main_row)
        self.assertEqual(main_row["participant_id"], "Participant 1")
        self.assertEqual(main_row["session_id"], controller.session_id)
        self.assertEqual(main_row["date_time"], controller.date_time)
        self.assertEqual(main_row["QA_done"], "2")
        self.assertEqual(main_row["QA_score"], "1")
        self.assertEqual(main_row["reading_sections_read"], "2")
        self.assertEqual(main_row["study_1_sections_read"], "1")
        self.assertEqual(main_row["study_2_sections_read"], "1")
        study_1_row = next(
            row for row in game_rows if row["game_type"] == "study_1"
        )
        study_2_row = next(
            row for row in game_rows if row["game_type"] == "study_2"
        )
        self.assertEqual(float(study_1_row["reading_sections_read"]), 1)
        self.assertEqual(float(study_2_row["reading_sections_read"]), 1)
        d2_row = next(row for row in game_rows if row["game_type"] == "d2_pre")
        self.assertNotIn("participant_name", d2_row)
        self.assertEqual(d2_row["session_id"], controller.session_id)
        self.assertEqual(float(d2_row["d2_total_correct"]), 22)
        self.assertEqual(float(d2_row["d2_total_missed"]), 5)
        self.assertEqual(float(d2_row["d2_percent_correct"]), 81.48)
        self.assertEqual(float(d2_row["d2_mean_round_elapsed_ms"]), 14786.33)
        self.assertNotIn("participant_name", read_rows[0])
        self.assertEqual([row["is_correct"] for row in read_rows], ["True", "False"])
        self.assertEqual(
            [row["player_answer"] for row in read_rows], ["Second", "First"]
        )
        self.assertTrue(read_rows[0]["answer_timestamp"].endswith("Z"))

    def test_d2_exports_round_elapsed_not_item_reaction_time(self):
        with tempfile.TemporaryDirectory() as output_folder:
            app = object.__new__(AttentionPracticeApp)
            app.round_active = True
            app.round_enter_presses = 0
            app.timer_id = None
            app.seconds_per_round = 30
            app.round_start_time = time.monotonic() - 17
            app.selections = []
            app.targets = set()
            app.total_hits = 0
            app.total_misses = 0
            app.total_false_alarms = 0
            app.round_number = 1
            app.rounds = 1
            app.run_id = "run"
            app.session_id = "P01_20261209_150000"
            app.participant_id = "Participant 1"
            app.session = 1
            app.condition = "no_break"
            app.timepoint = "pre_break"
            app.round_results = []
            app.results_path = Path(output_folder) / "d2.csv"
            app.show_completion_page = lambda: None
            AttentionPracticeApp.submit_round(app)

            with app.results_path.open(newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                rows = list(reader)
                fieldnames = reader.fieldnames

        round_row, summary_row = rows
        self.assertIn("round_elapsed_ms", fieldnames)
        self.assertIn("mean_round_elapsed_ms", fieldnames)
        self.assertNotIn("mean_rt_ms", fieldnames)
        self.assertEqual(round_row["session_id"], app.session_id)
        self.assertGreater(int(round_row["round_elapsed_ms"]), 16000)
        self.assertLess(int(round_row["round_elapsed_ms"]), 18000)
        self.assertEqual(
            float(summary_row["mean_round_elapsed_ms"]),
            float(round_row["round_elapsed_ms"]),
        )


if __name__ == "__main__":
    unittest.main()
