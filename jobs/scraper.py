# jobs/scraper.py
import requests, html
from bs4 import BeautifulSoup
from django.db import IntegrityError
from .models import Job


def scrape_remoteok(limit=20):
    url = "https://realpython.github.io/fake-jobs/"

    headers = {
        "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/125.0.0.0 Safari/537.36"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    r = requests.get(url, headers=headers, timeout=30)
    if r.status_code != 200:
        print("Failed:", r.status_code)
        return

    soup = BeautifulSoup(r.text, "html.parser")
    job_cards = soup.select("div.card-content")
    total = len(job_cards)
    print("Total jobs found on site:", total)

    # ✅ figure out where to start: how many already stored?
    already_saved = Job.objects.filter(source="fakejobs").count()
    start = already_saved
    end = min(start + limit, total)

    if start >= total:
        print("All jobs already scraped.")
        return

    print(f"Scraping jobs {start+1}–{end} (next batch)")

    jobs_data = []
    for card in job_cards[start:end]:
        try:
            title = card.find("h2", class_="title").get_text(strip=True)
            company = card.find("h3", class_="company").get_text(strip=True)
            location = card.find("p", class_="location").get_text(strip=True)

            link_tag = card.find("a", string="Apply")
            link = "https://realpython.github.io/fake-jobs/" + link_tag["href"] if link_tag else ""

            description = title
            raw_html = str(card)

            jobs_data.append((title, company, description, location, link, raw_html))
        except Exception as e:
            print("Error parsing job:", e)
            continue

    # --- upsert into Job model ---
    job_fields = {f.name for f in Job._meta.get_fields() if getattr(f, "concrete", True)}
    allowed_defaults = job_fields - {"id", "link", "source", "created_at"}

    new, updated = 0, 0
    for title, company, description, location, link, raw_html in jobs_data:
        if not (title and company and link):
            continue
        defaults = {}
        if "title" in allowed_defaults: defaults["title"] = title
        if "company" in allowed_defaults: defaults["company"] = company
        if "location" in allowed_defaults: defaults["location"] = location
        if "description" in allowed_defaults: defaults["description"] = description
        if "raw_html" in allowed_defaults: defaults["raw_html"] = raw_html
        try:
            _, created = Job.objects.update_or_create(
                link=link,
                source="fakejobs",
                defaults=defaults,
            )
            if created:
                new += 1
            else:
                updated += 1
        except IntegrityError:
            continue

    print(f"Batch complete. New: {new}, Updated: {updated}")