# Copyright 2026 Team D.A.V.E.Y. Contributors
# This project is licensed under GNU GENERAL PUBLIC LICENSE
# See LICENSE.txt

import tkinter as tk
import yaml
import pandas as pd
import os
from pathlib import Path


CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"


# ---------- Configuration ----------
HEADER_FONT = ("Helvetica", 24, "bold")
BG_COLOR = "#0f172a"
FG_COLOR = "#e2e8f0"
BUTTON_BG = "#38bdf8"
BUTTON_FG = "#06202e"
BUTTON_ACTIVE_BG = "#7dd3fc"


# ---------- Results Page (non-editable) ----------
class ResultsPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_COLOR)
        self.controller = controller
        title = tk.Label(self, text='Results', font=HEADER_FONT, bg=BG_COLOR, fg=FG_COLOR)
        title._theme_role = "title"
        title.pack(pady=24)
        results_card = tk.Frame(self, bg=BG_COLOR, padx=36, pady=24)
        results_card._theme_role = "card"
        results_card.pack(pady=12)
        self.results_label = tk.Label(
            results_card,
            text='',
            font=("Helvetica", 14),
            justify='left',
            bg=BG_COLOR,
            fg=FG_COLOR,
        )
        self.results_label.pack()
        btn_frame = tk.Frame(self, bg=BG_COLOR)
        btn_frame.pack(pady=6)
        tk.Button(btn_frame, text='Save results', command=self.save_results,
                  bg=BUTTON_BG, fg=BUTTON_FG, activebackground=BUTTON_ACTIVE_BG).pack(side='left', padx=6)

        with CONFIG_PATH.open(encoding="utf-8") as config_file:
            config = yaml.safe_load(config_file)
        self.dataframe_folder_path = Path(config["data_folder_path"])
        if not self.dataframe_folder_path.is_absolute():
            self.dataframe_folder_path = CONFIG_PATH.parent / self.dataframe_folder_path
        if not os.path.exists(self.dataframe_folder_path):
            print("Missing experiment_data folder, creating folder")
            os.makedirs(self.dataframe_folder_path)

    def tkraise(self, *args, **kwargs):
        super().tkraise(*args, **kwargs)
        self.display_results()

    def display_results(self):
        s = (
            f"Session complete. Thank you, "
            f"{self.controller.participant_name.get().strip()}!\n"
            f"Week {self.controller.week_number}, session "
            f"{self.controller.session_number}: "
            f"{self.controller.scheduled_activity}.\n"
            "Press Save results to save and exit."
        )
        self.results_label.config(text=s)

    def save_results(self):
        """saves results of all the games, uses pandas to save all the scores, appends data to already existing dataframe if it already exists in given folder path"""
        questionnaire_answers = self.controller.questionnaire_answers
        post_test_answers = self.controller.post_test_answers
        d2_results = self.controller.d2_results
        pasat_results = self.controller.pasat_results

        qa_done = self.controller.QA_done
        reading_QA_results = self.controller.reading_QA_results
        reading_sections_read = getattr(
            self.controller, "reading_sections_read", 0
        )
        study_sections_read = getattr(
            self.controller,
            "study_sections_read",
            {"study_1": 0, "study_2": 0},
        )
        qa_score = sum(
            result["is_correct"] is True for result in reading_QA_results
        )

        date_time = self.controller.date_time
        random_seed = self.controller.random_seed
        game_timestamps = self.controller.game_timestamps

        # ======== main df ========
        main_data = {
            'session_id': self.controller.session_id,
            'participant_id': self.controller.participant_id,
            'participant_language': self.controller.participant_language,
            'week': self.controller.week_number,
            'session': self.controller.session_number,
            'scheduled_activity': self.controller.scheduled_activity,
            'date_time': date_time,
            'seed': random_seed,
            **questionnaire_answers,
            **post_test_answers,
            **d2_results,
            'QA_done': qa_done,
            'QA_score': qa_score,
            'reading_sections_read': reading_sections_read,
            'study_1_sections_read': study_sections_read.get("study_1", 0),
            'study_2_sections_read': study_sections_read.get("study_2", 0),
        }
        for stage, result in pasat_results.items():
            main_data.update({
                f"{stage}_{key.removeprefix('pasat_')}": value
                for key, value in result.items()
            })
        main_df = pd.DataFrame([main_data])
   
        # ======== game times df ========
        all_games = []
        for game in game_timestamps:
            for times in game_timestamps[game]:
                digit_data = {
                    'session_id': self.controller.session_id,
                    'participant_id': self.controller.participant_id,
                    'date_time': date_time,
                    'game_type': game,
                    'start_time': times[0],
                    'end_time': times[1],
                }
                if game in ("study_1", "study_2"):
                    digit_data["reading_sections_read"] = study_sections_read.get(
                        game, 0
                    )
                digit_data.update(self.controller.pasat_results.get(game, {}))
                d2_timepoint = {
                    "d2_pre": (
                        "end_of_experiment"
                        if self.controller.activity_condition == "no_break"
                        else "pre_break"
                    ),
                    "d2_post": "after_break",
                }.get(game)
                if d2_timepoint is not None:
                    d2_prefix = f"d2_{d2_timepoint}_"
                    d2_columns = {
                        "total_correct": "d2_total_correct",
                        "total_wrong": "d2_total_wrong",
                        "total_missed": "d2_total_missed",
                        "percent_correct": "d2_percent_correct",
                        "mean_round_elapsed_ms": "d2_mean_round_elapsed_ms",
                        "enter_presses": "d2_enter_presses",
                    }
                    digit_data.update(
                        {
                            output_column: d2_results[d2_prefix + source_column]
                            for source_column, output_column in d2_columns.items()
                            if d2_prefix + source_column in d2_results
                        }
                    )
                all_games.append(digit_data)

        games_times_df = pd.DataFrame(all_games)

        # ======== reading df ========
        all_reading = []
        for result in reading_QA_results:
            reading_data = {
                'session_id': self.controller.session_id,
                'participant_id': self.controller.participant_id,
                'date_time': date_time,
                'context_id': result['context_id'],
                'topic_id': result['topic_id'],
                'language': result['language'],
                'section_number': result['section_number'],
                'question_id': result['question_id'],
                'question': result['question'],
                'correct_answer': result['correct_answer'],
                'player_answer': result['player_answer'],
                'is_correct': result['is_correct'],
                'show_question': result['show_question'],
                'answer_timestamp': result['answer_timestamp'],
            }
            all_reading.append(reading_data)

        read_df = pd.DataFrame(all_reading)

        # ======== add start-end timestamps to main df ========
        if not games_times_df.empty:
            for game_type in games_times_df["game_type"].unique():
                stage_times = games_times_df.loc[
                    games_times_df["game_type"] == game_type
                ]
                main_df.loc[0, game_type + " start"] = stage_times.iloc[0][
                    "start_time"
                ]
                main_df.loc[0, game_type + " end"] = stage_times.iloc[-1][
                    "end_time"
                ]

        self.save_df(main_df, 'main_df')
        self.save_df(games_times_df, "games_times_df")
        self.save_df(read_df, "read_df")

        self.quit_app()

    def save_df(self, df, name):
        """helper function to save and append new dataframe to already existing dataframe"""
        if len(df) == 0:
            return
        df_path = self.dataframe_folder_path / f'{name}_v2.csv'
        if df_path.exists():
            print(
                f"already an existing with the name: {name}_v2.csv, "
                "combining dataframes"
            )
            existing_df = pd.read_csv(df_path)
            df = pd.concat([existing_df, df], ignore_index=True)
        df.to_csv(df_path, index=False)

    def quit_app(self):
        self.master.quit()