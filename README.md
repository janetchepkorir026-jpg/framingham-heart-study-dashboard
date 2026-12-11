# Framingham Heart Study Dashboard

An interactive Streamlit dashboard for exploratory analysis of the `fhs.csv` dataset.

## Features

- Dataset overview and summary indicators
- Sidebar filters for baseline sex, age, smoking and diabetes
- Baseline risk-factor summaries and measurement distributions
- Cardiovascular outcome summaries
- Comparisons of repeated measurements across examination periods 1, 2 and 3
- Filtered data table, missing-value report and CSV download

## 1. Run the app on your computer

1. Install Python (Python 3.10 or newer is recommended).
2. Download this project folder.
3. Open a terminal or Command Prompt in the project folder.
4. Install the packages:

   ```bash
   pip install -r requirements.txt
   ```

5. Start Streamlit:

   ```bash
   streamlit run app.py
   ```

6. The app will open in your browser. Upload `fhs.csv` using the control in the left sidebar.

You can also put `fhs.csv` in the same folder as `app.py` (or inside a folder named `data`) and the app will load it automatically.

## 2. Upload the project to GitHub

1. Sign in to GitHub and create a new repository.
2. Give it a name such as `framingham-heart-study-dashboard`.
3. Upload `app.py`, `requirements.txt`, and `README.md`.
4. Commit the files to the `main` branch.
5. Do not upload health-related data to a public repository unless you have confirmed that you have permission to share it. The included `.gitignore` excludes `fhs.csv` by default.

If you are authorised to distribute this dataset and want the deployed app to load it automatically, you may add `fhs.csv` beside `app.py` in the repository. Otherwise, leave the dataset out and upload it through the app when needed. A private GitHub repository is another option, subject to your organisation's data-sharing rules.

## 3. Deploy with Streamlit Community Cloud

1. Open [Streamlit Community Cloud](https://share.streamlit.io/).
2. Sign in using GitHub and grant access to the repository.
3. Select **Create app**.
4. Choose your repository, the `main` branch, and `app.py` as the main file path.
5. Select **Deploy**.
6. Once deployment completes, open the app URL. Upload `fhs.csv` in the sidebar if the CSV was not included in the repository.

## Dataset columns used

The dashboard recognises the baseline columns ending in `1`, repeat examination columns ending in `2` and `3`, and outcome/time variables such as `anychd`, `cvd`, `stroke`, `death`, and `timechd`. Missing values are not imputed by the app.

## Important note

This is an educational exploratory dashboard. It is not a clinical decision-support tool, a diagnostic tool, or an individual risk-prediction model.
