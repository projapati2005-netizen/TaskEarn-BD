# TaskEarn-BD

বাংলা-ভিত্তিক task earning platform-এর পরীক্ষামূলক MVP।

## Features
- User registration/login
- Admin-created tasks
- Task proof submission
- Admin approval/rejection; approved task adds ৳1.50 demo balance
- Withdrawal request minimum ৳200 via bKash/Nagad/Rocket
- Admin marks manual payment as paid or rejects and refunds balance

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
export SESSION_SECRET="replace-with-a-long-random-secret"
export ADMIN_USERNAME="admin"
export ADMIN_PASSWORD="set-a-strong-password"
uvicorn main:app --reload
```
Open http://127.0.0.1:8000

## Render
This repository includes `render.yaml`. Create a Blueprint in Render and set the required `ADMIN_PASSWORD` secret before applying.

## Important limitations — do not use for real-money operation
This is a prototype, not a production payment or earning system. SQLite on Render Free may lose data on restart/redeploy because there is no persistent disk. Add managed PostgreSQL, backups, CSRF protection, rate limiting, email/phone verification, audit logs, secure admin controls, fraud review, privacy/terms pages, and legal/compliance review before accepting users or paying money. bKash/Nagad/Rocket are labels only: no official payment API or settlement verification is integrated. Never reward fake likes, fake views, ad clicks, or deposits; only use genuine lawful tasks funded by real client revenue.
