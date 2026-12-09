# SaBroso Production Management System

A web-based production management system for SaBroso Chocolate Manufacturing
(BSIT Capstone Project).

> **Status: work in progress.** The modules below are working; development is ongoing.

## Modules

| Module | What it does | Status |
|---|---|---|
| Login & roles | Sign-in for Admin / Production / Inventory / Sales users | Done |
| Dashboard | Overview of stock, production, and lots | Done (activity feed pending) |
| Raw Materials | Material list, minimum stock, current balance | Done |
| Deliveries | Record received cacao deliveries (stock receipts) | Done |
| Production | Sorting cycles (15 kg per batch, max 24 batches), sequential batches | Done |
| Stage Tracking | Sorting → Roasting → Peeling → Grinding → Molding → Packing, with output and waste per stage | Done |
| Corrections | Undo last stage, cancel batch, cancel cycle (stock returned, reason logged) | Done |
| Finished Lots | Group packed batches into product lots with batch traceability | Done |
| Reports | Yield, waste, cycles, finished lots, stock; printable / PDF | Done |
| How-to-Use Guide | First-time walkthrough with stage animations | Done |

## Tech Stack

- Python 3 + Flask
- MySQL / MariaDB (XAMPP)
- HTML, CSS, JavaScript (Jinja2 templates)

## Setup

1. **Install** Python 3 and XAMPP. Start **MySQL** in the XAMPP Control Panel.
2. **Create the database** in phpMyAdmin: create a database named `sabroso_db`,
   then *Import* the file `database/schema.sql`.
3. **Install the Python packages:**
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. **Configure:** copy `.env.example` to `.env` and fill in your database
   password (blank for a default XAMPP install) and a `SECRET_KEY`.
5. **Create the first administrator account:**
   ```
   python create_admin.py
   ```
6. **Run the system:**
   ```
   python app.py
   ```
   Open http://127.0.0.1:5001 in a browser.

Forgot a password? Run `python reset_password.py`.

## Project Structure

```
app.py               Flask app entry point
db.py                Database connection
routes/              Python route handlers (one file per module)
templates/           HTML pages (Jinja2)
static/css, js/      Stylesheets and scripts (one per page)
database/schema.sql  Database structure + production stages
```
