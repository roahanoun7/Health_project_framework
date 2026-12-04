# DSPH-DAVEY-CBS
Data Science Personal Health project with team D.A.V.E.Y. with the developed Cognitive Behavior Software.
The code is extracted from the original repo from DSPH class of 2025-2026 with the cognitive behavior game framework. 

## installation process:
### Requirements + config
First pip install the requirements from the `requirements.txt` file:

```
pip install -r requirements.txt
```

You need to create your own 'config.yaml' file inside the root directory folder
Example structure of the `config.yaml` file:

```
data_folder_path: 'path/to/folder/for/saving/experiment/data'
break_schedule_path: 'data/break_schedule.xlsx'
participants_path: 'participants.local.yaml'

reading_topics_by_session:
  1: technology
  2: agriculture
  3: animal_behaviour
  # Add sessions 21-24 when their topic folders are available.
```

The session schedule is stored at `data/break_schedule.xlsx`. Keep participant
names and language preferences in the local, git-ignored `participants.local.yaml`:

```
participants:
  example_user:
    name: Example User
    participant: 1
    language: Arabic
```

The app asks for the roster name and a session number from 1 to 24, then looks
up that participant's scheduled condition. The app loads the participant's
language JSON from the topic assigned to that session in
`reading_topics_by_session`. The topic files are stored under
`data/OmicsResearch_12_Topics_Without_Sections`. Sessions 1-20 are mapped in
the supplied `config.yaml`; sessions 21-24 must be added once their topic data
is available. The `data_folder_path` setting is used for saving experiment results.
Participants read one section at a time during each study session; progress
carries over, so the second study session starts at the next unread section.
At the comprehension stage, the app presents one question per section read.
Each question has a 10-second limit; unanswered questions are recorded as
blank answers and the test advances automatically. Responses are saved in
`read_df.csv` with their topic, language, section, and question IDs.

## Start game
After setting everything up, you then can run the game by calling: `Game.py` and try to play the game yourself.

## misc files

Session tables are appended as CSV files under `data_folder_path`.
When PASAT is run through `Game.py`, its summary metrics and start/end times
are included in `games_times_df.csv`; stage-prefixed PASAT metrics are also
saved in `main_df.csv`. Running `pasat.py` standalone displays the results but
does not save separate PASAT files.
Use `QA_score_grader.py` to grade answers from `read_df.csv`; scores are saved
to `main_df.csv`.

Combine Polar CSV data using `get_csv_files.py`. The script searches for folders
named `polar`, combines their CSV files, and saves the result as `polar.csv`.
