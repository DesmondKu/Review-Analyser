"""
Review Analyser
---------------
1. Fetches real customer reviews from a public dataset (Amazon Alexa on GitHub)
2. Sends them to Google Gemini API for semantic analysis (free tier)
3. Identifies top 3 problems with plain-English summaries
4. Generates an HTML report saved to docs/index.html  (GitHub Pages)
5. Sends an email summary via Gmail SMTP

Setup
-----
Copy .env.example to .env and fill in your keys before running.
Get a free Gemini API key at: https://aistudio.google.com
"""

import os
import csv
import io
import json
import smtplib
import datetime
import requests
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
DATA_URL = (
    "https://raw.githubusercontent.com/sharmaroshan/"
    "Amazon-Alexa-Reviews/master/amazon_alexa.tsv"
)
PRODUCT_NAME = "Amazon Alexa Echo"
MIN_REVIEWS   = 20    # how many negative reviews to feed the AI
RATING_CUTOFF = 3     # include reviews at or below this rating

GOOGLE_API_KEY    = os.getenv("GOOGLE_API_KEY", "")
SENDER_EMAIL      = os.getenv("SENDER_EMAIL", "")
SENDER_PASSWORD   = os.getenv("SENDER_PASSWORD", "")   # Gmail app password
RECIPIENT_EMAILS  = os.getenv("RECIPIENT_EMAILS", "")  # comma-separated
OUTPUT_HTML       = os.path.join(os.path.dirname(__file__), "docs", "index.html")


# ── Step 1: Fetch reviews ─────────────────────────────────────────────────────
def fetch_reviews():
    print("📥  Fetching reviews...")
    r = requests.get(DATA_URL, timeout=20)
    r.raise_for_status()

    reader   = csv.reader(io.StringIO(r.text), delimiter="\t")
    raw_rows = list(reader)
    headers  = [h.strip("\ufeff").strip() for h in raw_rows[0]]
    rows     = [
        dict(zip(headers, row))
        for row in raw_rows[1:]
        if len(row) == len(headers)
    ]

    negative = [
        row for row in rows
        if row.get("rating", "").isdigit()
        and int(row["rating"]) <= RATING_CUTOFF
        and len(row.get("verified_reviews", "").strip()) > 10
    ]

    print(f"   Total reviews : {len(rows)}")
    print(f"   Negative (≤{RATING_CUTOFF}★): {len(negative)}")
    return negative[:MIN_REVIEWS]


# ── Step 2: Analyse with Gemini API ──────────────────────────────────────────
def analyse_reviews(reviews):
    print("🤖  Sending to Gemini for analysis...")

    comments_block = "\n".join(
        f"[{r['rating']}★] {r['verified_reviews'].strip()[:150]}"
        for r in reviews
    )

    prompt = f"""You are a product analyst reviewing customer feedback for {PRODUCT_NAME}.

Below are {len(reviews)} negative customer reviews. Read all of them carefully.

Your task:
1. Identify the TOP 3 most commonly reported problems.
2. For each problem write a 2-3 sentence plain-English summary a manager or stakeholder can act on.
3. Include an approximate count of how many reviews mention that problem.

Return ONLY a valid JSON object in this exact format, no markdown, no backticks:
{{
  "product": "{PRODUCT_NAME}",
  "total_reviews_analysed": {len(reviews)},
  "problems": [
    {{
      "rank": 1,
      "title": "Short problem title (max 8 words)",
      "count": 12,
      "summary": "Plain English summary here."
    }}
  ]
}}

Reviews:
{comments_block}
"""

    import time

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GOOGLE_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1000},
    }

    # Retry up to 5 times with increasing wait on rate limit errors
    wait_times = [15, 30, 60, 120, 180]
    for attempt, wait in enumerate(wait_times, 1):
        resp = requests.post(url, headers={"Content-Type": "application/json"}, json=payload, timeout=60)

        if resp.status_code == 429:
            print(f"   Rate limited — waiting {wait}s before retry (attempt {attempt}/5)...")
            print(f"   Gemini response: {resp.text[:300]}")
            time.sleep(wait)
            continue

        if resp.status_code != 200:
            print(f"   Gemini error {resp.status_code}: {resp.text[:500]}")
            resp.raise_for_status()

        resp.raise_for_status()

        raw   = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        clean = raw.replace("```json", "").replace("```", "").strip()
        data  = json.loads(clean)
        print(f"   Problems found: {len(data['problems'])}")
        return data

    raise Exception("Gemini API still rate limiting after 5 retries. Wait a few minutes and try again.")


# ── Step 3: Generate HTML report ─────────────────────────────────────────────
def generate_html(data):
    today    = datetime.date.today().strftime("%-d %B %Y")
    product  = data["product"]
    total    = data["total_reviews_analysed"]
    problems = data["problems"]

    rank_styles = [
        ("background:#FAEEDA;color:#633806", "1"),
        ("background:#E8E8E8;color:#333", "2"),
        ("background:#FAECE7;color:#4A1B0C", "3"),
    ]

    cards_html = ""
    for i, p in enumerate(problems):
        badge_style, _ = rank_styles[i] if i < 3 else (rank_styles[2][0], str(i+1))
        cards_html += f"""
        <div class="card">
          <div class="card-header">
            <span class="rank-badge" style="{badge_style}">{p['rank']}</span>
            <div>
              <div class="problem-title">{p['title']}</div>
              <div class="problem-meta">{p['count']} reviews mention this</div>
            </div>
          </div>
          <div class="problem-summary">{p['summary']}</div>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Review Analysis — {product}</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f5f5f3;
      color: #1a1a1a;
      padding: 40px 20px;
    }}
    .container {{ max-width: 680px; margin: 0 auto; }}
    header {{ margin-bottom: 32px; }}
    header h1 {{ font-size: 22px; font-weight: 600; margin-bottom: 4px; }}
    header p  {{ font-size: 14px; color: #666; }}
    .meta-row {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 12px;
      margin-bottom: 28px;
    }}
    .meta-card {{
      background: #fff;
      border: 1px solid #e5e5e5;
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .meta-card .val {{ font-size: 24px; font-weight: 600; }}
    .meta-card .lbl {{ font-size: 12px; color: #888; margin-top: 2px; }}
    .section-label {{
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #888;
      margin-bottom: 12px;
    }}
    .card {{
      background: #fff;
      border: 1px solid #e5e5e5;
      border-radius: 12px;
      padding: 20px;
      margin-bottom: 14px;
    }}
    .card-header {{
      display: flex;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 14px;
    }}
    .rank-badge {{
      width: 30px; height: 30px;
      border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      font-size: 13px; font-weight: 600;
      flex-shrink: 0;
    }}
    .problem-title {{ font-size: 15px; font-weight: 600; line-height: 1.4; }}
    .problem-meta  {{ font-size: 12px; color: #888; margin-top: 3px; }}
    .problem-summary {{
      font-size: 14px; color: #444;
      line-height: 1.75;
      border-top: 1px solid #f0f0f0;
      padding-top: 12px;
    }}
    footer {{ margin-top: 40px; font-size: 12px; color: #aaa; text-align: center; }}
    @media (prefers-color-scheme: dark) {{
      body        {{ background: #111; color: #eee; }}
      .meta-card, .card {{ background: #1c1c1e; border-color: #2c2c2e; }}
      .problem-summary {{ color: #aaa; border-color: #2c2c2e; }}
      header p, .problem-meta, .section-label, footer {{ color: #666; }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Customer review analysis</h1>
      <p>{product} · Generated {today}</p>
    </header>

    <div class="meta-row">
      <div class="meta-card">
        <div class="val">{total}</div>
        <div class="lbl">Reviews analysed</div>
      </div>
      <div class="meta-card">
        <div class="val">{len(problems)}</div>
        <div class="lbl">Problems identified</div>
      </div>
      <div class="meta-card">
        <div class="val">{sum(p['count'] for p in problems)}</div>
        <div class="lbl">Reviews matched</div>
      </div>
    </div>

    <div class="section-label">Top {len(problems)} reported problems</div>
    {cards_html}

    <footer>Auto-generated by review-analyser · Data source: public Amazon Alexa reviews dataset</footer>
  </div>
</body>
</html>"""

    os.makedirs(os.path.dirname(OUTPUT_HTML), exist_ok=True)
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"📄  HTML saved → {OUTPUT_HTML}")
    return html


# ── Step 4: Send email ────────────────────────────────────────────────────────
def send_email(data, html_body):
    if not SENDER_EMAIL or not RECIPIENT_EMAILS:
        print("📧  Email skipped (SENDER_EMAIL or RECIPIENT_EMAILS not set)")
        return

    today    = datetime.date.today().strftime("%-d %B %Y")
    product  = data["product"]
    problems = data["problems"]

    # Plain text version
    plain = f"Customer Review Summary — {product} — {today}\n\n"
    for p in problems:
        plain += f"#{p['rank']} {p['title']} ({p['count']} reviews)\n{p['summary']}\n\n"
    plain += "Full report: https://<your-github-username>.github.io/<your-repo>/"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Review Summary: {product} — {today}"
    msg["From"]    = SENDER_EMAIL
    msg["To"]      = RECIPIENT_EMAILS
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    recipients = [e.strip() for e in RECIPIENT_EMAILS.split(",")]
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, recipients, msg.as_string())
        print(f"📧  Email sent → {RECIPIENT_EMAILS}")
    except Exception as e:
        print(f"📧  Email failed: {e}")


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n=== Review Analyser ===\n")
    reviews  = fetch_reviews()
    data     = analyse_reviews(reviews)
    html     = generate_html(data)
    send_email(data, html)
    print("\n✅  Done!\n")
    print("Problems identified:")
    for p in data["problems"]:
        print(f"  #{p['rank']} {p['title']} ({p['count']} reviews)")
        print(f"     {p['summary']}\n")
