import csv
import os
import yt_dlp
import re
import glob
import subprocess
import json
import time
import config
import utils

def scrape_channel_to_csv(channel_url, output_csv):
    """STEP 1: Uses yt-dlp to automatically fetch the list of videos from the channel to a CSV file."""
    print(f" [*] Step 1: Scanning channel {channel_url}... This may take a while.")
    
    cmd = [
        'yt-dlp',
        '--flat-playlist',
        '--dump-single-json',
        '--playlist-end', '1000', # Safe limit for gigantic channels
        channel_url
    ]
    
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        
        if result.returncode != 0:
            print(f" [!] Error running yt-dlp: {result.stderr}")
            return False
            
        channel_data = json.loads(result.stdout)
        entries = channel_data.get('entries', [])
        
        if not entries:
            print(" [!] No videos found on this channel.")
            return False
            
        with open(output_csv, mode='w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['ID', 'Title', 'Publish Date', 'Link'])
            
            for entry in entries:
                if entry:
                    v_id = entry.get('id')
                    v_title = entry.get('title', 'No title')
                    
                    # Date extraction - checking various keys depending on yt-dlp version
                    v_date = entry.get('upload_date') or entry.get('release_date') or entry.get('date')
                    if not v_date and entry.get('timestamp'):
                        from datetime import datetime
                        v_date = datetime.fromtimestamp(entry.get('timestamp')).strftime('%Y-%m-%d')
                    
                    if not v_date:
                        v_date = 'Unknown'
                    else:
                        # Format date for readability (e.g., 20241025 -> 2024-10-25)
                        if len(v_date) == 8 and v_date.isdigit():
                            v_date = f"{v_date[:4]}-{v_date[4:6]}-{v_date[6:]}"
                        
                    v_link = f"https://www.youtube.com/watch?v={v_id}"
                    writer.writerow([v_id, v_title, v_date, v_link])
                    
        print(f" [+] Success! A list of {len(entries)} videos has been saved to: {output_csv}")
        return True
        
    except Exception as e:
        print(f" [!] An error occurred during scraping: {e}")
        return False

def clean_vtt(filepath):
    """Reads a VTT subtitle file and cleans it of timestamps and tags, leaving pure text."""
    if not os.path.exists(filepath):
        return ""
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
    lines = []
    for line in content.splitlines():
        line = line.strip()
        # Ignore VTT headers and lines with only timestamps
        if not line or '-->' in line or line.startswith('WEBVTT') or line.startswith('Language:') or line.startswith('Kind:') or line.startswith('Style:') or line.startswith('Align:'):
            continue
            
        # Remove HTML tags (e.g., <c>, <i>, <b>)
        clean_line = re.sub(r'<[^>]+>', '', line).strip()
        # Remove internal timestamps (e.g., <00:00:01.000>)
        clean_line = re.sub(r'<\d{2}:\d{2}:\d{2}\.\d{3}>', '', clean_line).strip()
        
        # Remove invisible characters sometimes appended by YouTube
        clean_line = clean_line.replace('\u200b', '')
        
        # YouTube live-captions often duplicate lines. Add only if it's a new sentence.
        if clean_line and (not lines or lines[-1] != clean_line):
            lines.append(clean_line)
            
    return " ".join(lines)

def download_transcripts_from_csv(input_csv):
    """STEP 2: Reads the created CSV, uses yt-dlp to download subtitles, and creates PDF chunks."""
    print("\n [*] Step 2: Starting transcript download from the CSV list...")
    
    videos = []
    with open(input_csv, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('ID'):
                videos.append({
                    'id': row['ID'],
                    'title': row['Title'],
                    'date': row['Publish Date']
                })
                
    # === LIMIT SECTION (UNCOMMENT TO TEST, COMMENT TO DOWNLOAD ALL) ===
    # videos = videos[:10] 

    print(f" [*] Queued {len(videos)} videos. Starting the yt-dlp engine for subtitles...\n")
    
    temp_dir = "temp_subs"
    os.makedirs(temp_dir, exist_ok=True)
    
    current_pdf_content = []
    current_word_count = 0
    pdf_part_number = 1
    success_count = 0
    
    # yt-dlp configuration tailored for subtitles only
    ydl_opts = {
        'skip_download': True,                        # Do NOT download the video file
        'writesubtitles': True,                       # Download manual subtitles if available
        'writeautomaticsub': True,                    # Fallback to auto-generated subtitles if manual are missing
        'subtitleslangs': ['en.*'],                   # Grab any English variant (en, en-US, en-GB)
        'subtitlesformat': 'vtt',                     # Use WebVTT format for easy text parsing
        'outtmpl': f'{temp_dir}/%(id)s.%(ext)s',       # Template for output file naming
        'quiet': True,                                # Hide console noise and standard output
        'no_warnings': True,                          # Suppress non-critical warnings
        'sleep_interval': 5,                          # Minimum sleep time in seconds between requests to avoid bans
        'max_sleep_interval': 10,                     # Maximum sleep time in seconds between requests
        'download_archive': 'archive_downloads.txt', # Skip videos that have already been successfully processed
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'  # Mimic a standard web browser to bypass bot detection
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for idx, video in enumerate(videos, 1):
            try:
                time.sleep(7)

                # 1. Clean old temp files if any remained
                for f in glob.glob(f"{temp_dir}/{video['id']}*"):
                    os.remove(f)
                    
                # 2. Fetch from YouTube
                ydl.download([f"https://www.youtube.com/watch?v={video['id']}"])
                
                # 3. Locate the downloaded subtitle file
                vtt_files = glob.glob(f"{temp_dir}/{video['id']}*.vtt")
                
                if not vtt_files:
                    print(f" [{idx}/{len(videos)}] [-] No English subtitles: {video['title'][:40]}...")
                    continue
                    
                # 4. Transform VTT file into clean text for AI
                text_content = clean_vtt(vtt_files[0])
                
                if not text_content or len(text_content) < 50:
                    print(f" [{idx}/{len(videos)}] [-] Not enough text: {video['title'][:40]}...")
                    continue
                    
                video_words = len(text_content.split())
                header = f"=== TITLE: {video['title']} | DATE: {video['date']} | LINK: https://youtu.be/{video['id']} ==="
                
                # 5. Check PDF chunk size
                if current_word_count + video_words > config.MAX_WORDS_PER_PDF:
                    if current_pdf_content:
                        filename = f"Transcription_Archive_Part_{pdf_part_number}.pdf"
                        utils.save_to_pdf(filename, current_pdf_content)
                        pdf_part_number += 1
                    current_pdf_content = []
                    current_word_count = 0
                    
                current_pdf_content.append({'header': header, 'text': text_content})
                current_word_count += video_words
                success_count += 1
                
                print(f" [{idx}/{len(videos)}] [+] DOWNLOADED: {video['title'][:50]}...")
                
                # 6. Delete file from disk after reading
                os.remove(vtt_files[0])
                
            except Exception as e:
                print(f" [{idx}/{len(videos)}] [!] ERROR processing video {video['id']}: {str(e)[:100]}")
                
    # Save whatever is left in memory to the final PDF file
    if current_pdf_content:
        filename = f"Transcription_Archive_Part_{pdf_part_number}.pdf"
        utils.save_to_pdf(filename, current_pdf_content)
        
    print(f"\n [🎉] DONE! Successfully created PDF files for {success_count} videos.")

def main():
    # Load settings from config.py
    channel_url = config.YOUTUBE_CHANNEL_URL
    csv_file = config.CSV_OUTPUT_NAME
    
    # Step 1: Build / Update the CSV file based on the provided URL
    if scrape_channel_to_csv(channel_url, csv_file):
        # Step 2: Process the list and export transcripts to PDF files
        download_transcripts_from_csv(csv_file)

if __name__ == "__main__":
    main()