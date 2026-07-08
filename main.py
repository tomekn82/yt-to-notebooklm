import csv
import glob
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timedelta

import yt_dlp

import config
import utils


class QuietLogger:
    """Suppress yt-dlp log noise for non-critical metadata lookups."""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


def cleanup_old_logs(log_dir, retention_days):
    """Remove log files older than the configured retention period."""
    if not os.path.exists(log_dir):
        return

    try:
        retention_days = int(retention_days)
    except (TypeError, ValueError):
        retention_days = 30

    if retention_days < 0:
        retention_days = 0

    cutoff_time = datetime.now() - timedelta(days=retention_days)
    cutoff_timestamp = cutoff_time.timestamp()

    for entry in os.listdir(log_dir):
        entry_path = os.path.join(log_dir, entry)
        if os.path.isdir(entry_path):
            continue
        if entry.startswith("run_") and entry.endswith(".log"):
            try:
                if os.path.getmtime(entry_path) < cutoff_timestamp:
                    os.remove(entry_path)
            except OSError:
                continue


def setup_log_file(log_dir="logs"):
    """Create a daily log file for run diagnostics."""
    os.makedirs(log_dir, exist_ok=True)
    cleanup_old_logs(log_dir, getattr(config, "LOG_RETENTION_DAYS", 30))
    today = datetime.now().strftime("%Y-%m-%d")
    log_path = os.path.join(log_dir, f"run_{today}.log")
    return log_path


def log_message(log_path, message):
    """Append a message to the current log file."""
    if not log_path:
        return
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def clear_temp_dir(temp_dir):
    """Remove all temporary subtitle files from the temp directory."""
    if not os.path.exists(temp_dir):
        return

    for entry in os.listdir(temp_dir):
        entry_path = os.path.join(temp_dir, entry)
        if os.path.isdir(entry_path):
            shutil.rmtree(entry_path)
        else:
            os.remove(entry_path)


def get_max_entries():
    """Return an optional limit for quick smoke tests via an environment variable."""
    raw_value = os.getenv("YT_TO_NOTEBOOKLM_MAX_ENTRIES")
    if not raw_value:
        return None
    try:
        return int(raw_value)
    except ValueError:
        return None


def get_metadata_fetch_limit():
    """Return a conservative limit for metadata lookups in full runs."""
    raw_value = os.getenv("YT_TO_NOTEBOOKLM_METADATA_FETCH_LIMIT")
    if not raw_value:
        return 40
    try:
        return max(0, int(raw_value))
    except ValueError:
        return 40


def format_publish_date(value):
    """Normalize publish date values to YYYY-MM-DD format when possible."""
    if not value:
        return "Unknown"

    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value).strftime("%Y-%m-%d")
        except (OSError, ValueError, OverflowError):
            return "Unknown"

    if isinstance(value, str):
        value = value.strip()
        if not value:
            return "Unknown"
        if len(value) == 8 and value.isdigit():
            return f"{value[:4]}-{value[4:6]}-{value[6:]}"
        try:
            return datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            return value

    return str(value)


def extract_publish_date(entry, metadata=None):
    """Extract a publish date from a playlist entry or a single-video metadata object."""
    candidates = []
    if entry:
        candidates.extend([
            entry.get("upload_date"),
            entry.get("release_date"),
            entry.get("date"),
        ])
        candidates.extend([entry.get("timestamp"), entry.get("release_timestamp")])

    if metadata:
        candidates.extend([metadata.get("upload_date"), metadata.get("release_date")])
        candidates.extend([
            metadata.get("timestamp"),
            metadata.get("release_timestamp"),
        ])

    for value in candidates:
        if value:
            return format_publish_date(value)
    return "Unknown"


def fetch_video_metadata(video_id):
    """Fetch metadata for a single video to retrieve a reliable publish date."""
    ydl_opts = {
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "logger": QuietLogger(),
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(
                f"https://www.youtube.com/watch?v={video_id}", download=False
            )
    except Exception:
        return None


def scrape_channel_to_csv(channel_url, output_csv, max_entries=None):
    """STEP 1: Uses yt-dlp to automatically fetch the list of videos
    from the channel to a CSV file."""
    log_path = setup_log_file()
    log_message(
        log_path,
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Step 1: Scanning channel {channel_url}",
    )
    print(f" [*] Step 1: Scanning channel {channel_url}... This may take a while.")

    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--dump-single-json",
        "--playlist-end",
        "1000",  # Safe limit for gigantic channels
        channel_url,
    ]

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

        if result.returncode != 0:
            print(f" [!] Error running yt-dlp: {result.stderr}")
            return False

        channel_data = json.loads(result.stdout)
        entries = channel_data.get("entries", [])
        if max_entries is not None:
            entries = entries[:max_entries]
            print(f" [*] Running in quick-test mode with only {len(entries)} entries.")

        if not entries:
            print(" [!] No videos found on this channel.")
            return False

        metadata_fetch_limit = (
            max_entries if max_entries is not None else get_metadata_fetch_limit()
        )
        metadata_fetch_count = 0

        with open(output_csv, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Title", "Publish Date", "Link"])

            for entry in entries:
                if entry:
                    v_id = entry.get("id")
                    v_title = entry.get("title", "No title")
                    v_date = extract_publish_date(entry)

                    if (
                        v_date == "Unknown"
                        and v_id
                        and metadata_fetch_count < metadata_fetch_limit
                    ):
                        metadata = fetch_video_metadata(v_id)
                        metadata_fetch_count += 1
                        if metadata:
                            v_date = extract_publish_date(entry, metadata)

                    v_link = f"https://www.youtube.com/watch?v={v_id}"
                    writer.writerow([v_id, v_title, v_date, v_link])

        print(
            f" [+] Success! A list of {len(entries)} videos has been saved to: {output_csv}"
        )
        log_message(
            log_path,
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Success: saved {len(entries)} videos to {output_csv}",
        )
        return True

    except Exception as e:
        print(f" [!] An error occurred during scraping: {e}")
        return False


def clean_vtt(filepath):
    """Reads a VTT subtitle file and cleans it of timestamps and tags, leaving pure text."""
    if not os.path.exists(filepath):
        return ""

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    lines = []
    for line in content.splitlines():
        line = line.strip()
        # Ignore VTT headers and lines with only timestamps
        if (
            not line
            or "-->" in line
            or line.startswith("WEBVTT")
            or line.startswith("Language:")
            or line.startswith("Kind:")
            or line.startswith("Style:")
            or line.startswith("Align:")
        ):
            continue

        # Remove HTML tags (e.g., <c>, <i>, <b>)
        clean_line = re.sub(r"<[^>]+>", "", line).strip()
        # Remove internal timestamps (e.g., <00:00:01.000>)
        clean_line = re.sub(r"<\d{2}:\d{2}:\d{2}\.\d{3}>", "", clean_line).strip()

        # Remove invisible characters sometimes appended by YouTube
        clean_line = clean_line.replace("\u200b", "")

        # YouTube live-captions often duplicate lines. Add only if it's a new sentence.
        if clean_line and (not lines or lines[-1] != clean_line):
            lines.append(clean_line)

    return " ".join(lines)


def download_transcripts_from_csv(input_csv):
    """STEP 2: Reads the created CSV, uses yt-dlp to download subtitles, and creates PDF chunks."""
    log_path = setup_log_file()
    log_message(
        log_path,
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Step 2: Starting transcript download from the CSV list",
    )
    print("\n [*] Step 2: Starting transcript download from the CSV list...")

    videos = []
    with open(input_csv, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("ID"):
                videos.append({
                    "id": row["ID"],
                    "title": row["Title"],
                    "date": row["Publish Date"],
                })

    # === LIMIT SECTION (UNCOMMENT TO TEST, COMMENT TO DOWNLOAD ALL) ===
    # videos = videos[:10]

    print(
        f" [*] Queued {len(videos)} videos. Starting the yt-dlp engine for subtitles...\n"
    )
    log_message(
        log_path,
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Queued {len(videos)} videos",
    )

    temp_dir = "temp_subs"
    os.makedirs(temp_dir, exist_ok=True)
    clear_temp_dir(temp_dir)

    output_folder = utils.build_output_folder(config.YOUTUBE_CHANNEL_URL)
    os.makedirs(output_folder, exist_ok=True)

    current_pdf_content = []
    current_word_count = 0
    pdf_part_number = 1
    success_count = 0
    consecutive_rate_limit_errors = 0
    stop_processing = False

    # yt-dlp configuration tailored for subtitles only
    ydl_opts = {
        "skip_download": True,  # Do NOT download the video file
        "writesubtitles": True,  # Download manual subtitles if available
        "writeautomaticsub": True,  # Fallback to auto-generated subtitles if manual are missing
        "subtitleslangs": [config.SUBTITLE_LANGUAGE],
        "subtitlesformat": "vtt",  # Use WebVTT format for easy text parsing
        "outtmpl": f"{temp_dir}/%(id)s.%(ext)s",  # Template for output file naming
        "quiet": True,  # Hide console noise and standard output
        "no_warnings": True,  # Suppress non-critical warnings
        "sleep_interval": 10,  # Minimum sleep time in seconds between requests to avoid bans
        "max_sleep_interval": 20,  # Maximum sleep time in seconds between requests
        "download_archive": "archive_downloads.txt",  # Skip videos that have already been successfully processed
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",  # Mimic a standard web browser to bypass bot detection
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for idx, video in enumerate(videos, 1):
            if stop_processing:
                break

            attempt = 0
            while attempt < config.MAX_RETRIES:
                try:
                    time.sleep(config.REQUEST_DELAY_SECONDS)

                    # 1. Clean old temp files if any remained
                    for f in glob.glob(f"{temp_dir}/{video['id']}*"):
                        os.remove(f)

                    # 2. Fetch from YouTube
                    ydl.download([f"https://www.youtube.com/watch?v={video['id']}"])

                    # 3. Locate the downloaded subtitle file
                    vtt_files = glob.glob(f"{temp_dir}/{video['id']}*.vtt")

                    if not vtt_files:
                        print(
                            f" [{idx}/{len(videos)}] [-] No {config.SUBTITLE_LANGUAGE} subtitles found for: {video['title'][:40]}..."
                        )
                        log_message(
                            log_path,
                            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{idx}/{len(videos)}] No subtitles found: {video['title']}",
                        )
                        break

                    # 4. Transform VTT file into clean text for AI
                    text_content = clean_vtt(vtt_files[0])

                    if not text_content or len(text_content) < 50:
                        print(
                            f" [{idx}/{len(videos)}] [-] Not enough text in subtitles for: {video['title'][:40]}..."
                        )
                        log_message(
                            log_path,
                            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{idx}/{len(videos)}] Not enough text: {video['title']}",
                        )
                        break

                    video_words = len(text_content.split())
                    header = f"=== TITLE: {video['title']} | DATE: {video['date']} | LINK: https://youtu.be/{video['id']} ==="

                    # 5. Check PDF chunk size
                    if current_word_count + video_words > config.MAX_WORDS_PER_PDF:
                        if current_pdf_content:
                            filename = (
                                f"Transcription_Archive_Part_{pdf_part_number}.pdf"
                            )
                            utils.save_to_pdf(
                                filename, current_pdf_content, output_folder
                            )
                            pdf_part_number += 1
                        current_pdf_content = []
                        current_word_count = 0

                    current_pdf_content.append({"header": header, "text": text_content})
                    current_word_count += video_words
                    success_count += 1

                    print(
                        f" [{idx}/{len(videos)}] [+] DOWNLOADED: {video['title'][:50]}..."
                    )
                    log_message(
                        log_path,
                        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{idx}/{len(videos)}] DOWNLOADED: {video['title']}",
                    )

                    # 6. Delete file from disk after reading
                    os.remove(vtt_files[0])
                    break

                except Exception as e:
                    error_text = str(e)
                    if (
                        "429" in error_text
                        or "Too Many Requests" in error_text
                        or "rate limit" in error_text.lower()
                    ):
                        consecutive_rate_limit_errors += 1
                        print(
                            f" [{idx}/{len(videos)}] [~] Rate limited. Backing off for {config.RATE_LIMIT_BACKOFF_SECONDS}s."
                        )
                        log_message(
                            log_path,
                            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{idx}/{len(videos)}] Rate limited: backing off for {config.RATE_LIMIT_BACKOFF_SECONDS}s",
                        )
                        if (
                            consecutive_rate_limit_errors
                            >= config.MAX_CONSECUTIVE_RATE_LIMIT_ERRORS
                        ):
                            print(
                                " [!] Stopping early because YouTube is rate-limiting requests."
                            )
                            log_message(
                                log_path,
                                f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Stopping early because YouTube is rate-limiting requests",
                            )
                            stop_processing = True
                            break
                        time.sleep(config.RATE_LIMIT_BACKOFF_SECONDS)
                        break

                    attempt += 1
                    if attempt >= config.MAX_RETRIES:
                        print(
                            f" [{idx}/{len(videos)}] [!] ERROR processing video {video['id']}: {error_text[:100]}"
                        )
                        log_message(
                            log_path,
                            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{idx}/{len(videos)}] ERROR: {video['id']} - {error_text[:200]}",
                        )
                        break
                    print(
                        f" [{idx}/{len(videos)}] [~] Retry {attempt}/{config.MAX_RETRIES} for video {video['id']}: {error_text[:100]}"
                    )

    # Save whatever is left in memory to the final PDF file
    if current_pdf_content:
        filename = f"Transcription_Archive_Part_{pdf_part_number}.pdf"
        utils.save_to_pdf(filename, current_pdf_content, output_folder)

    clear_temp_dir(temp_dir)

    print(
        f"\n [🎉] DONE! Successfully created PDF files for {success_count} videos in: {output_folder}"
    )
    print(f" [🧹] Temporary subtitle files cleaned from: {temp_dir}")
    log_message(
        log_path,
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] DONE: created {success_count} PDFs in {output_folder}",
    )


def main():
    # Load settings from config.py
    channel_url = config.YOUTUBE_CHANNEL_URL
    csv_file = config.CSV_OUTPUT_NAME
    max_entries = get_max_entries()

    # Step 1: Build / Update the CSV file based on the provided URL
    if scrape_channel_to_csv(channel_url, csv_file, max_entries=max_entries):
        # Step 2: Process the list and export transcripts to PDF files
        if max_entries is None:
            download_transcripts_from_csv(csv_file)


if __name__ == "__main__":
    main()
