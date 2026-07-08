# Link pointing directly to the videos tab
YOUTUBE_CHANNEL_URL = "https://www.youtube.com/@InductiveAutomation/videos"

# Output name for the video database CSV
CSV_OUTPUT_NAME = "video_database.csv"

# Word limit per PDF file for NotebookLM (approx. 500k is the limit)
MAX_WORDS_PER_PDF = 450000

# Preferred subtitle language for this channel.
# Example values: "en.*" for English, "pl.*" for Polish.
SUBTITLE_LANGUAGE = "en.*"

# Delay between requests to reduce the chance of YouTube throttling or 429 errors
REQUEST_DELAY_SECONDS = 10

# Backoff after a rate-limit response from YouTube
RATE_LIMIT_BACKOFF_SECONDS = 60

# Number of retries for transient subtitle download errors
MAX_RETRIES = 2

# Stop processing after this many consecutive rate-limit errors
MAX_CONSECUTIVE_RATE_LIMIT_ERRORS = 3

# Keep log files for this many days and delete older ones
LOG_RETENTION_DAYS = 30