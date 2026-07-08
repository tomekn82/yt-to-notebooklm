# 📚 yt-to-notebooklm

An automated Python tool that scans a YouTube channel, builds a video database, downloads subtitles, cleans the transcript text, and generates PDF files that are ready to use with NotebookLM and other RAG-based workflows.

## 🎯 What this project does
This project helps you work with an entire YouTube channel without manually pasting links one by one.

The current workflow is:
1. Scan a channel and collect video metadata.
2. Save a CSV database with video ID, title, publish date, and link.
3. Download subtitles for the listed videos.
4. Clean the transcript text.
5. Generate PDF chunks for later use in NotebookLM.

## ✨ Current capabilities
The implementation already includes:
- building or updating a CSV file with video metadata,
- downloading subtitles and generating PDFs,
- creating dated output folders for generated PDFs,
- writing daily logs to the logs folder,
- a quick-test mode controlled by the environment variable YT_TO_NOTEBOOKLM_MAX_ENTRIES,
- graceful handling of videos that do not provide usable metadata.

## 🚀 Installation

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/yt-to-notebooklm.git
cd yt-to-notebooklm
```

### 2. Create a virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

## ⚙️ Configuration
Edit config.py and set the main runtime options:
- YOUTUBE_CHANNEL_URL — the YouTube channel or videos page to scan.
- CSV_OUTPUT_NAME — the name of the generated CSV file.
- MAX_WORDS_PER_PDF — the maximum number of words stored in one PDF chunk.
- SUBTITLE_LANGUAGE — the preferred subtitle language, for example en.* or pl.*.
- REQUEST_DELAY_SECONDS — delay between requests to reduce throttling.
- RATE_LIMIT_BACKOFF_SECONDS — how long to wait after a rate-limit response.
- MAX_RETRIES — how many times to retry a failed subtitle download.
- MAX_CONSECUTIVE_RATE_LIMIT_ERRORS — stop processing after this many consecutive rate-limit errors.
- LOG_RETENTION_DAYS - how many days of log files to keep before old ones are deleted

For quick smoke tests, you can also use the optional environment variable:
```powershell
$env:YT_TO_NOTEBOOKLM_MAX_ENTRIES = "5"
```

## ▶️ Running the project
```bash
python main.py
```

The script will:
1. create or update video_database.csv,
2. download subtitles for the listed videos,
3. save PDF files into a dated output folder,
4. write diagnostics to the logs folder.

## 📁 Output files
After a run, you can expect:
- video_database.csv
- PDF files in a dated folder such as 2026-07-08_channelname
- log files in the logs folder
- temporary subtitle files in temp_subs during processing

## 🧪 Quick test mode
If you want to test the CSV step without processing the full channel, set the environment variable above and run the script. This will limit the number of rows written to the CSV.

## 📦 Requirements
- Python 3.8+
- yt-dlp
- fpdf2

## 📝 License
This project is licensed under the MIT License.