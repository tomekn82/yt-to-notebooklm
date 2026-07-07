import re
from fpdf import FPDF

def clean_text(text):
    """Cleans text and converts special/Polish characters to standard ASCII to prevent FPDF errors."""
    # 1. Replace special characters with safe ASCII equivalents
    pl_chars = {
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
        'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N', 'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z'
    }
    for pl, ascii_char in pl_chars.items():
        text = text.replace(pl, ascii_char)
        
    # 2. Unify punctuation marks
    text = text.replace('„', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    
    # 3. Aggressively remove anything outside standard ASCII (emojis, unusual symbols)
    return re.sub(r'[^\x00-\x7F]', '', text)

def save_to_pdf(filename, content_list):
    """Generates a clean PDF file with transcripts."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    
    pdf.set_font("Helvetica", size=11)
    
    for entry in content_list:
        # Video header
        pdf.set_font("Helvetica", style="B", size=13)
        pdf.cell(0, 10, clean_text(entry['header']), ln=True)
        pdf.ln(2)
        
        # Transcript content
        pdf.set_font("Helvetica", size=10)
        pdf.multi_cell(0, 5, clean_text(entry['text']))
        pdf.ln(8)
        
    pdf.output(filename)
    print(f" [+] Saved PDF file: {filename}")