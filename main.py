import os
import re
import time
import feedparser
import requests
from deep_translator import GoogleTranslator

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

# فیدهای RSS معتبر اخبار خوب دنیا
RSS_FEEDS = [
    "https://www.goodnewsnetwork.org/feed/",
    "https://www.positive.news/feed/",
]

SENT_FILE = "sent_links.txt"
translator = GoogleTranslator(source="auto", target="fa")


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


def extract_image(entry):
  # بررسی فیلدهای مختلف برای پیدا کردن عکس خبر
  if "media_content" in entry and entry.media_content:
    return entry.media_content[0].get("url")
  if "media_thumbnail" in entry and entry.media_thumbnail:
    return entry.media_thumbnail[0].get("url")
  if "enclosures" in entry and entry.enclosures:
    for enc in entry.enclosures:
      if enc.get("type", "").startswith("image"):
        return enc.get("href")
  # جستجو داخل متن HTML خلاصه خبر
  content = entry.get("summary", "") + (
      entry.get("content", [{}])[0].get("value", "")
      if entry.get("content")
      else ""
  )
  match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
  if match:
    return match.group(1)
  return None


def send_to_telegram(title_fa, summary_fa, link, image_url):
  caption = f"🌟 <b>{title_fa}</b>\n\n{summary_fa}\n\n🔗 <a href='{link}'>مطالعه متن اصلی خبر</a>"
  # تلگرام محدودیت ۱۰۲۴ کاراکتر برای کپشن عکس دارد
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

  # اگر عکس نداشت یا ارسال عکس خطا داد، به صورت متنی بفرست
  url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
  payload = {
      "chat_id": CHANNEL_ID,
      "text": caption,
      "parse_mode": "HTML",
      "disable_web_page_preview": False,
  }
  resp = requests.post(url, data=payload, timeout=20)
  return resp.status_code == 200


def main():
  sent_links = load_sent()
  new_sent = set(sent_links)
  posted_count = 0
  MAX_POSTS = 3  # تعداد خبر در هر بار اجرا

  for feed_url in RSS_FEEDS:
    feed = feedparser.parse(feed_url)
    for entry in feed.entries:
      if posted_count >= MAX_POSTS:
        break
      link = entry.get("link", "")
      if not link or link in sent_links:
        continue

      title_en = clean_html(entry.get("title", ""))
      summary_en = clean_html(entry.get("summary", ""))
      # کوتاه کردن خلاصه برای ترجمه تمیزتر
      if len(summary_en) > 500:
        summary_en = summary_en[:500].rsplit(" ", 1)[0] + "..."

      try:
        title_fa = translator.translate(title_en)
        summary_fa = translator.translate(summary_en) if summary_en else ""
      except Exception as e:
        print(f"Translation error: {e}")
        continue

      image_url = extract_image(entry)
      if send_to_telegram(title_fa, summary_fa, link, image_url):
        print(f"Posted: {title_fa}")
        new_sent.add(link)
        posted_count += 1
        time.sleep(3)

  save_sent(new_sent)


if __name__ == "__main__":
  main()
