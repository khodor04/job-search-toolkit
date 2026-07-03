# Job Search Toolkit

An open-source job search automation toolkit covering multi-region job scraping, NZ immigration research, and AI-powered LinkedIn outreach — all running locally on your machine.

---

## What's inside

| Tool | What it does |
|------|-------------|
| `main.py` | Scrapes LinkedIn, Seek NZ, and JobBank Canada for relevant jobs |
| `filter.py` | Post-scrape relevance filter — drops off-topic results |
| `contact_finder.py` | Finds recruiter contacts for each company |
| `green_list.py` | Scrapes NZ Immigration Green List occupations |
| `immigration_lists.py` | Fetches all NZ occupation & visa lists into one Excel |
| `anzsco_lookup.py` | Looks up ANZSCO duties and specialisations from ABS |
| `chrome_extension/` | Chrome extension — scrape a LinkedIn profile in one click |
| `local_server.py` | Local server that receives extension data and calls Claude AI |
| `outreach_generator.py` | Batch-generates outreach messages from your tracker Excel |
| `create_outreach_tracker.py` | Creates the formatted Excel tracker template |

---

## Quick start

### 1. Install dependencies
```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
```

### 2. Set your API key
```bash
cp .env.example .env
# Edit .env and add your Anthropic API key
```

### 3. Set your profile
Edit `user_profile.py` — this is the only file you need to personalise:
```python
YOUR_NAME = "Your Name"
YOUR_BACKGROUND = "Your background in one paragraph..."
TARGET_ROLES = ["your target role 1", "your target role 2", ...]
RESUME_PDF = "Your_Resume.pdf"
```

---

## Job scraper

```bash
# Scrape jobs across LinkedIn (UAE + NZ + Canada), Seek NZ, JobBank Canada
python main.py scrape

# Find recruiter contacts for scraped companies
python main.py contacts

# Generate tailored cover letters (requires resume PDF in root)
python main.py tailor
```

Output: `output/jobs.xlsx` with colour-coded relevance, direct apply links, and recruiter contacts.

**Active scrapers:**
- LinkedIn public job search — UAE, New Zealand, Canada (no login required)
- Seek.co.nz — New Zealand
- JobBank.gc.ca — Canada (government board, no bot protection)

---

## NZ Immigration research

```bash
# Scrape the NZ Green List + score relevance to your background
python green_list.py

# Fetch ANZSCO duties and specialisations for all Green List occupations
python anzsco_lookup.py

# Get all NZ immigration occupation & visa lists
python immigration_lists.py
```

Outputs: `output/green_list.xlsx`, `output/immigration_all_lists.xlsx`

The Green List workbook includes:
- All 215+ occupations sorted by relevance to your profile
- Tier 1 (Straight to Residence) and Tier 2 (Work to Residence) pathways
- ANZSCO job duties, alternative titles, and specialisations from ABS
- Industry sheets (ICT & Electronics, Engineering, Health, Construction, etc.)

---

## LinkedIn outreach system

### Step 1 — Create the tracker Excel
```bash
python create_outreach_tracker.py
```

### Step 2 — Install the Chrome extension
1. Go to `chrome://extensions`
2. Enable **Developer mode**
3. Click **Load unpacked** → select the `chrome_extension/` folder

### Step 3 — Start the local server
```bash
python local_server.py
```
Keep this terminal open while using the extension.

### Step 4 — Save profiles from LinkedIn
Visit any LinkedIn profile → click the extension icon → fill in Goal and Notes → **Save to Tracker** or **Save + Generate Messages**.

The extension auto-detects:
- Name, headline, current role & company
- Location, region (UAE / NZ / Canada)
- Connection degree (1st / 2nd / 3rd) and follower count
- Mutual connections, education
- About section, career history, top skills
- Recent activity

### Step 5 — Generate messages (batch mode)
Set `Status = Ready to Generate` on any rows in `output/outreach_tracker.xlsx`, then:
```bash
python outreach_generator.py
```

Claude generates for each person:
- Profile type (content creator / influencer / inactive / etc.)
- Best approach strategy
- Warm-up action (like/comment before connecting)
- **Connection request note** (≤ 300 characters, personalised)
- Post-connection message
- Follow-up if no response
- Reply follow-up
- Ask for call / referral message
- Best time to connect

---

## Project structure

```
job-search-toolkit/
├── user_profile.py          # ← Edit this: your name, background, target roles
├── config.py                # Scraper settings, enabled sites, delays
├── main.py                  # CLI: scrape / contacts / tailor
├── filter.py                # Relevance filter (domain keyword lists)
├── models.py                # Job dataclass
├── scrapers/
│   ├── linkedin_jobs.py     # LinkedIn public job search
│   ├── seek.py              # Seek NZ
│   ├── jobbank_ca.py        # JobBank Canada
│   └── ...                  # Bayt, Indeed (disabled — 403 blocks)
├── green_list.py            # NZ Green List scraper
├── immigration_lists.py     # All NZ immigration lists
├── anzsco_lookup.py         # ANZSCO duties from ABS
├── contact_finder.py        # Recruiter contact finder
├── tracker.py               # Job application tracker
├── tailor.py                # Cover letter generator
├── outreach_generator.py    # Batch AI message generator
├── create_outreach_tracker.py
├── local_server.py          # Bridge: Chrome extension → Excel + Claude
├── chrome_extension/
│   ├── manifest.json
│   ├── popup.html
│   └── popup.js             # Profile scraper (body.innerText approach)
├── .env.example             # Copy to .env and add ANTHROPIC_API_KEY
└── requirements.txt
```

---

## Requirements

- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/) (for cover letters and outreach messages)
- Google Chrome (for the extension)

---

## Notes

- **No LinkedIn login required** for job scraping — uses the public job search API
- **SSL verification** is disabled for some scrapers to handle Windows cert issues — normal for local tools
- The Chrome extension reads the page DOM directly while you're logged in to LinkedIn — no credentials are stored or transmitted anywhere except your local machine
- All output stays local — jobs, contacts, and messages never leave your computer (except the Claude API call for AI generation)

---

## License

MIT
