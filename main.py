name: Good News Bot

on:
  schedule:
    - cron: '0 * * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  run-bot:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install feedparser requests deep-translator

      - name: Create and run bot
        env:
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
          CHANNEL_ID: ${{ secrets.CHANNEL_ID }}
        run: |
          cat << 'EOF' > main.py
          import os
          import re
          import time
          import feedparser
          import requests
          from deep_translator import GoogleTranslator, MyMemoryTranslator

          BOT_TOKEN = os.environ["BOT_TOKEN"]
          CHANNEL_ID = os.environ["CHANNEL_ID"]

          RSS_FEEDS = [
              # منابع اختصاصی اخبار خوب دنیا
              "https://www.goodnewsnetwork.org/feed/",
              "https://www.positive.news/feed/",
              "https://reasonstobecheerful.world/feed/",
              "https://www.optimistdaily.com/feed/",
              "https://www.goodgoodgood.co/articles/rss.xml",
              # اخبار علمی، پزشکی و محیط زیست
              "https://www.sciencedaily.com/rss/top/science.xml",
              "https://www.sciencedaily.com/rss/health_medicine.xml",
              "https://www.sciencedaily.com/rss/earth_climate.xml",
              # تکنولوژی و هوش مصنوعی
              "https://techcrunch.com/category/artificial-intelligence/feed/",
              "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
              "https://www.technologyreview.com/feed/",
              "https://www.wired.com/feed/tag/ai/latest/rss",
          ]

          SENT_FILE = "sent_links.txt"

          def load_sent():
              if not os.path.exists(SENT_FILE):
                  return set()
              with open(SENT_FILE, "r", encoding="utf-8") as f:
                  return set(line.strip() for line in f if line.strip())

          def save_sent(links):
              with open(SENT_FILE, "w", encoding="utf-8") as f:
                  for link in sorted(links):
                      f.write(link + "\n")

          def clean_html(text):
              return re.sub(r"<[^>]+>", "", text or "").strip()

          def translate_text(text):
              if not text:
                  return ""
              try:
                  return GoogleTranslator(source="auto", target="fa").translate(text)
              except Exception as e:
                  print(f"GoogleTranslator failed ({e}), trying MyMemory...")
              try:
                  return MyMemoryTranslator(source="en-GB", target="fa-IR").translate(text)
              except Exception as e:
                  print(f"MyMemoryTranslator also failed: {e}")
                  return None

          def extract_image(entry):
              if "media_content" in entry and entry.media_content:
                  return entry.media_content[0].get("url")
              if "media_thumbnail" in entry and entry.media_thumbnail:
                  return entry.media_thumbnail[0].get("url")
              if "enclosures" in entry and entry.enclosures:
                  for enc in entry.enclosures:
                      if enc.get("type", "").startswith("image"):
                          return enc.get("href")
              content = entry.get("summary", "") + (
                  entry.get("content", [{}])[0].get("value", "") if entry.get("content") else ""
              )
              match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
              if match:
                  return match.group(1)
              return None

          def send_to_telegram(title_fa, summary_fa, link, image_url):
              caption = f"🌟 <b>{title_fa}</b>\n\n{summary_fa}\n\n🔗 <a href='{link}'>مطالعه متن اصلی خبر</a>"
              if len(caption) > 1000:
                  caption = caption[:950] + f"...\n\n🔗 <a href='{link}'>ادامه خبر</a>"

              if image_url:
                  url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
                  payload = {
                      "chat_id": CHANNEL_ID,
                      "photo": image_url,
                      "caption": caption,
                      "parse_mode": "HTML",
                  }
                  resp = requests.post(url, data=payload, timeout=20)
                  if resp.status_code == 200:
                      return True
                  print(f"sendPhoto failed: {resp.status_code} - {resp.text}")

              url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
              payload = {
                  "chat_id": CHANNEL_ID,
                  "text": caption,
                  "parse_mode": "HTML",
                  "disable_web_page_preview": False,
              }
              resp = requests.post(url, data=payload, timeout=20)
              if resp.status_code == 200:
                  return True
              print(f"sendMessage failed: {resp.status_code} - {resp.text}")
              return False

          def main():
              sent_links = load_sent()
              new_sent = set(sent_links)
              posted_count = 0
              failed_attempts = 0
              MAX_POSTS = 10

              for feed_url in RSS_FEEDS:
                  if posted_count >= MAX_POSTS or failed_attempts >= 5:
                      break
                  feed = feedparser.parse(feed_url)
                  for entry in feed.entries:
                      if posted_count >= MAX_POSTS or failed_attempts >= 5:
                          break
                      link = entry.get("link", "")
                      if not link or link in sent_links:
                          continue

                      title_en = clean_html(entry.get("title", ""))
                      summary_en = clean_html(entry.get("summary", ""))
                      if len(summary_en) > 400:
                          summary_en = summary_en[:400].rsplit(" ", 1)[0] + "..."

                      title_fa = translate_text(title_en)
                      if not title_fa:
                          failed_attempts += 1
                          time.sleep(2)
                          continue

                      time.sleep(1)
                      summary_fa = translate_text(summary_en) if summary_en else ""
                      if summary_fa is None:
                          summary_fa = ""

                      image_url = extract_image(entry)
                      if send_to_telegram(title_fa, summary_fa, link, image_url):
                          print(f"Posted successfully: {title_fa}")
                          new_sent.add(link)
                          posted_count += 1
                          time.sleep(3)
                      else:
                          failed_attempts += 1

              save_sent(new_sent)
              print(f"Done. Total posted: {posted_count}")

          if __name__ == "__main__":
              main()
          EOF
          python main.py

      - name: Save sent links
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add sent_links.txt
          git commit -m "Update sent links" || echo "No changes to commit"
          git push
