# EduPro: Instructor Performance and Course Quality Evaluation

## Folder structure
```
EduPro_Project/
├── EduPro_Research_Paper.docx      <- Deliverable 1 (EDA, insights, recommendations)
├── EduPro_Executive_Summary.docx   <- Deliverable 3 (2 pages, for stakeholders)
├── app.py                          <- Deliverable 2 (Streamlit dashboard)
├── analysis.py                     <- Reproduces every number and chart in the paper
├── requirements.txt
├── data/EduPro_Online_Platform.xlsx
├── charts/                         <- 12 figures used in the paper
├── results.json, teacher_profile.csv, master_dataset.csv
```

## Run the dashboard
```
pip install -r requirements.txt
streamlit run app.py
```
Browser mein http://localhost:8501 khulega. Sidebar se Expertise, Category, Level aur rating sliders use karo.

## Re-run the analysis
```
python analysis.py
```

## Deploy online (optional, free)
1. Folder ko GitHub repo mein upload karo (data/ folder ke saath).
2. https://share.streamlit.io par login karo, repo select karo, main file = `app.py`.
3. Mila hua link submission mein dashboard link ke roop mein do.

## Before submitting
- Research paper ke title page par `[Your Name]` replace karo.
- Dashboard ka link ya 3-4 screenshots submission mein attach karo.
