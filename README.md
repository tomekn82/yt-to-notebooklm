# 📚 yt-to-notebooklm

An automated Python scraper that extracts transcripts (subtitles) from all videos on a given YouTube channel and converts them into highly optimized PDF files, specifically tailored to bypass Google NotebookLM (and other RAG LLMs) source limits.

## 🎯 The Problem
Google NotebookLM is a fantastic tool for analyzing YouTube content, but it has a **strict limit on the number of sources** you can attach to a single notebook. What if you want to feed the AI with knowledge from an entire channel containing 300, 500, or 800 videos? Manually pasting links is impossible and quickly exhausts your quotas.

**This tool solves that exact problem:**
Instead of dealing with dozens of individual links, the script fetches full transcripts from the entire channel, cleans them of timestamps, and merges them into dense, text-only PDF files. It automatically chunks the output so that no single PDF exceeds NotebookLM's word limit (approx. 500,000 words per document).

Now you can fit hundreds of hours of YouTube knowledge into just a few PDF files!

## ✨ Key Features
- **100% Automated:** Just provide a single YouTube channel link in the config file. The script handles the rest.
- **No Google API Keys Required:** Powered by the robust `yt-dlp` engine, completely bypassing YouTube Data API quotas and developer setups.
- **CSV Database Generation:** Before downloading subtitles, it creates a clean `.csv` database containing the Video ID, Title, Upload Date, and direct URL for every video.
- **Smart Text Cleaning (VTT to TXT):** Raw subtitle files are instantly stripped of HTML tags, invisible characters, and timestamps (`00:00:01.000`), leaving only meaningful text.
- **Auto-Chunking & Encoding Safe:** Generates paginated PDFs with safe encoding configurations, preventing crashes caused by special or non-ASCII characters.

## 🚀 Installation & Usage

### 1. Clone the repository
```bash
git clone [https://github.com/YOUR_USERNAME/yt-to-notebooklm.git](https://github.com/YOUR_USERNAME/yt-to-notebooklm.git)
cd yt-to-notebooklm
```

### 2. Set up a virtual environment (Recommended)
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
The project is incredibly lightweight, requiring only two main libraries:
```bash
pip install -r requirements.txt
```

### 4. Configuration
Open `config.py` and replace the `YOUTUBE_CHANNEL_URL` variable with the link to your target channel.
*Pro-tip: It works best with the direct link to the videos tab, e.g., `https://www.youtube.com/@ChannelName/videos`*

### 5. Run the Engine
Once configured, simply execute the main script:
```bash
python main.py
```

The script will create a hidden temporary folder, process the channel video by video, and once finished, leave a compiled CSV database and ready-to-use PDF chunks in your root directory.

## ⚙️ Requirements
- Python 3.8+

## 📝 License
This project is licensed under the MIT License. Feel free to use, modify, and distribute!