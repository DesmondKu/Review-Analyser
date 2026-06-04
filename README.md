# Review Analyser

Automatically scrapes public customer reviews, identifies the top 3 problems using AI (Claude), generates an HTML report published to GitHub Pages, and emails a summary to stakeholders — every day, fully automated.

---

## What it does

```
Every day at 7am (GitHub Actions)
        ↓
Fetch reviews from public dataset (Amazon Alexa on GitHub)
        ↓
Send to Claude API for semantic analysis
        ↓
Identify top 3 problems + write plain-English summaries
        ↓
        ├── Save HTML report → GitHub Pages (public URL)
        └── Email summary → your stakeholders
```

---

## Setup (one time)

### 1. Fork or clone this repo
```bash
git clone https://github.com/YOUR_USERNAME/review-analyser.git
cd review-analyser
```

### 2. Get your API key
- Sign up at https://console.anthropic.com
- Create an API key under "API Keys"

### 3. Set up Gmail for sending emails
- Use a Gmail account for sending (create a dedicated one if you like)
- Go to: Google Account → Security → 2-Step Verification → App passwords
- Generate an app password for "Mail"
- Copy the 16-character password

### 4. Add secrets to GitHub
Go to your repo → Settings → Secrets and variables → Actions → New repository secret

Add these four secrets:
| Secret name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | Your Claude API key |
| `SENDER_EMAIL` | yourname@gmail.com |
| `SENDER_PASSWORD` | Your 16-char Gmail app password |
| `RECIPIENT_EMAILS` | you@gmail.com,other@email.com |

### 5. Enable GitHub Pages
- Go to repo Settings → Pages
- Source: Deploy from a branch
- Branch: `main` → `/docs` folder
- Save

Your report will be live at:
`https://YOUR_USERNAME.github.io/review-analyser/`

### 6. Test it manually
- Go to Actions tab in your repo
- Click "Daily Review Analysis"
- Click "Run workflow"
- Watch it run and check your email

---

## Run locally (optional)

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your keys
python analyse.py
```

---

## Customise it

To point it at different data, edit these lines in `analyse.py`:

```python
DATA_URL      = "your data source URL"
PRODUCT_NAME  = "Your Product Name"
RATING_CUTOFF = 3   # include reviews at or below this star rating
MIN_REVIEWS   = 50  # how many reviews to feed the AI
```

To change the schedule, edit `.github/workflows/daily-analysis.yml`:
```yaml
- cron: "0 7 * * *"   # 7am UTC daily — change to your preferred time
```

---

## Stack

| Layer | Tool | Cost |
|---|---|---|
| Data source | Public GitHub dataset | Free |
| AI analysis | Claude API (Anthropic) | ~$0.01 per run |
| Scheduling | GitHub Actions | Free (2000 min/month) |
| HTML hosting | GitHub Pages | Free |
| Email | Gmail SMTP | Free |
