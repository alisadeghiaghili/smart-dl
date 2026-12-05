# SmartDL v3.20.0

> **اتصال ضعیفه؟ حلقه retry من رو نگه دار.**

دانلودر رسانهٔ مقاوم برای شبکه‌های ناپایدار؛ طوری که کاربر پشت اینترنت ضعیف و VPN احساسش را کند — SmartDL هرگز تسلیم نمی‌شود.

[![Python](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue?style=flat-square)](https://www.python.org/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue?style=flat-square)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/support-Buy%20Me%20a%20Coffee-yellow?style=flat-square&logo=buy-me-a-coffee)](https://buymeacoffee.com/alisadeghil)
[![GitHub Downloads](https://img.shields.io/github/downloads/alisadeghiaghili/smart-dl/total?style=flat-square&label=downloads&color=blue)](https://github.com/alisadeghiaghili/smart-dl/releases)

> اگر SmartDL در ساعت ۳ شب یک دانلود شکسته را نجات داد — می‌دانی چه کار باید بکنی. ☕
> **[buymeacoffee.com/alisadeghil](https://buymeacoffee.com/alisadeghil)**

---

## امکانات

### جدول صحت (honest capability matrix)

| حوزه | وضعیت | توضیح |
|------|--------|-------|
| یوتیوب | **بومی** | منوی کیفیت، پلی‌لیست، تامبنیل، موتور yt-dlp |
| آپارات | **بومی** | ویدیو + پلی‌لیست |
| پادکست / RSS / Castbox | **بومی** | کشف فید، دانلود گروهی اپیزودها |
| مکتب‌خونه / فارادرس / Coursera | **بومیِ جزئی** | تحلیل فهرست دوره + yt-dlp برای هر درس؛ محتوای پولی به کوکی مرورگر نیاز دارد |
| پلتفرم‌های فارسی (نماوا، فیلیمو، ...) | **جزئی** | تشخیص + پس‌پناه به yt-dlp |
| Udemy / Hotmart / Teachable / ... | **فقط تشخیص** | به yt-dlp ارجاع می‌شود؛ DRM شکسته نمی‌شود |
| تورنت / مگنت | **ابزار بیرونی** | نیاز به aria2c یا transmission یا qBittorrent |
| ۱۸۰۰+ سایت دیگر | **عبور مستقیم به yt-dlp** | اکسکتکتور بومی ندارند |
| رابط فارسی | **جزئی** | زبانه‌های منوی تعاملی فارسی‌اند؛ بخش‌های زیادی از CLI هنوز انگلیسی است |

### هسته
- **یوتیوب** — فهرست کامل فرمت‌ها (همهٔ رزولوشن‌ها و ترک‌های صوتی)، پنل اطلاعات ویدیو
- **آپارات، مکتب‌خونه و فارادرس** — پلتفرم‌های ویدیو و آموزش ایران (ببینید: جدول بالا)
- **۱۸۰۰+ سایت با yt-dlp** — TikTok، Instagram، Twitter/X، Reddit، Twitch، Vimeo، SoundCloud و بیشتر
- **پادکست** — لینک مستقیم MP3/M4A، فید RSS، SoundCloud، Castbox و بیشتر

### مقاومت شبکه
- **بازتلاش نامحدود با بک‌آف** — در شکست شبکه صبر می‌کند و دوباره تلاش می‌کند؛ هرگز ساکت شکست نمی‌خورد
- **ادامهٔ دانلود (Resume)** — دقیقاً از همان‌جایی که قطع شده ادامه می‌دهد
- **فرگمنت‌های چندنخی** — تا ۱۶ دانلود همزمان فرگمنت
- **تشخیص هوشمند خطا** — توضیح می‌دهد چه اتفاقی افتاده و چطور درستش کنید
- **پشتیبانی پروکسی** — تنظیم HTTP/SOCKS5 در لحظه (v2ray, Clash, Hiddify, Nekoray) + خودشناسی پروکسیِ روشن روی لوکال‌هاست

### امکانات دانلود
- **برش ویدیو** — فقط یک بخش از ویدیو (`--clip 00:01:30-00:05:00`)
- **SponsorBlock** — حذف خودکار بخش‌های اسپانسر
- **زیرنویس** — دانلود، جستجو و جاسازی زیرنویس در ۵۰+ زبان
- **تصویر بندانگشتی** — دانلود و جاسازی تامبنیل
- **متادیتا** — جاسازی عنوان، هنرمند و بقیهٔ اطلاعات
- **استخراج صوت** — MP3, M4A, Opus, FLAC, WAV با کنترل کیفیت
- **فرمت‌های متعدد** — خروجی MP4, MKV, WebM, AVI

### حالت هوشمند (Smart Mode)
- **ذخیرهٔ تنظیمات** — کیفیت، فرمت و تنظیمات صوت را یک بار تنظیم کنید
- **اعمال خودکار** — همهٔ دانلودها (CLI، صف و وب) از تنظیمات ذخیره‌شده استفاده می‌کنند

### صف و تاریخچه
- **صف دانلود** — چندین URL اضافه کنید؛ پردازشی متوالی (پلی‌لیست، تورنت و گالری هم درست route می‌شوند)
- **تاریخچهٔ دانلود** — پایگاه دادهٔ SQLite با جستجو، فیلتر، خروجی و re-download
- **اشتراک‌ها** — کانال را دنبال کنید؛ با `--auto-dl` یا پرچم `auto_download` هر اشتراک، آپلودهای جدید خودکار دانلود می‌شوند

### امکانات دیگر
- **گالری تصاویر** — Pixiv, DeviantArt, ArtStation, Flickr, Imgur
- **تورنت/مگنت** — با aria2c، transmission یا qBittorrent
- **زمان‌بند شبانه** — `--schedule add URL --at 02:30` و `--schedule start --once` (مناسب Task Scheduler و cron)
- **اعلان تلگرام** — `--set-telegram-token` / `--set-telegram-chat` / `--notify-test`
- **گرفتار لینک از کلیپ‌بورد** — `--watch-clipboard`
- **API محلی HTTP** — `--api` روی 127.0.0.1 (با توکن اختیاری) و **aria2 JSON-RPC** — `--aria2-rpc`
- **خروجی/ورودی پیکربندی** — `--export-config` / `--import-config` (رمزها هرگز خروجی نمی‌شوند)
- **حالت پرتابل** — اجرا از USB بدون دست زدن به پوشه‌های سیستم
- **۱۲ تم CLI** — Dracula, Catppuccin, Nord, Tokyo Night و بیشتر
- **رابط فارسی** — پشتیبانی فارسی (ببینید: جدول صحت)
- **اتوماسیون CLI** — ۴۰+ پرچم برای اسکریپت‌نویسی

---

## پیش‌نیازها

- Python 3.9+
- [ffmpeg](https://ffmpeg.org/) — برای ویدیوی HD (ادغام) و تبدیل MP3 ضروری است

### نصب ffmpeg (ویندوز)

```bash
winget install Gyan.FFmpeg
```

سپس ترمینال را ببندید و دوباره باز کنید.

---

## نصب

### گزینه ۱: pip (توصیه‌شده)

```bash
pip install smart-dl
```

### گزینه ۲: EXE ویندوز بدون نصب Python

دو نسخه در صفحه [Releases](https://github.com/alisadeghiaghili/smart-dl/releases) منتشر می‌شود — هر دو را با `SHA256SUMS.txt` راستی‌آزمایی کنید:

- **`SmartDL-v*-win-x64.zip` (توصیه‌شده)** — بستهٔ onedir: استخراج کنید و `SmartDL.exe` را اجرا کنید. استارت سریع‌تر و کمترین اصطکاک با SmartScreen/آنتی‌ویروس.
- **`SmartDL-v*-win-x64-onefile.exe`** — یک EXE کاملاً خودکفا: ران‌تایم پایتون، yt-dlp، همهٔ ماژول‌ها **و ابزارهای خارجی** (ffmpeg, Node.js, aria2c) داخل آن است. فقط اجرا کنید — نیازی به نصب Python، ffmpeg یا Node نیست. فایل بزرگ‌تر، استارت اولیهٔ کندتر، و احتمال کاذبِ آنتی‌ویروس بیشتر.

**اگر SmartScreen ویندوز ظاهر شد:** EXE امضا نشده است — **More info → Run anyway** را بزنید یا از pip استفاده کنید. مثبت‌کاذب آنتی‌ویروس روی بسته‌های PyInstaller رایج است؛ هَش صفحهٔ release شما را مطمئن می‌کند که فایلی که گرفتید همان است.

### گزینه ۳: کلون و اجرا

```bash
git clone https://github.com/alisadeghiaghili/smart-dl.git
cd smart-dl
python smart_dl.py
```

وابستگی‌های پایتون (`yt-dlp`, `rich`, `requests`) در `pyproject.toml` اعلام شده‌اند. با `pip install -e .` (یا `pip install smart-dl`) نصب می‌شوند. نصب خودکار در اولین اجرا **خاموش** است؛ فقط با `SMARTDL_AUTO_DEPS=1` فعال می‌شود.

---

## استفاده

### حالت تعاملی

```bash
python smart_dl.py
```

در استارت:
1. **پوشهٔ خروجی** را انتخاب کنید (پیش‌فرض: `~/Downloads/SmartDL`)
2. در صورت نیاز **پروکسی** تنظیم کنید — اگر روی لوکال‌هاست پروکسی روشن داشته باشید (v2rayN، Clash، Hiddify، Nekoray) SmartDL خودکار آن را تشخیص می‌دهد؛ Enter = رد شدن، y = فقط این نشست، r = استفاده و ذخیره
3. یک **URL** بچسبانید (یوتیوب، آپارات، پادکست، یا هر سایت پشتیبانی‌شده)
4. **کیفیت/فرمت** را از منو انتخاب کنید
5. دانلود شروع می‌شود — با resume، بازتلاش و نوار پیشرفت

### کلیدهای میانبر در پرامپت URL

| کلید | عمل |
|-----|--------|
| `q` | خروج |
| `p` | تنظیمات پروکسی |
| `s` | تنظیمات دانلود (بازتلاش، رشته‌های فرگمنت) |
| `c` | تنظیمات کوکی (احراز هویت مرورگر + فایل cookies.txt) |
| `i` | نصب وابستگی‌ها (ffmpeg, Node.js) |

### حالت CLI

```bash
# دانلود پایه
smart-dl "https://youtube.com/watch?v=abc123"

# کیفیت و فرمت (پریست‌ها: worst, 360, 480, 720, 1080, 1440, 4k, 8k, best)
smart-dl URL -q 1080 -o ~/Downloads
smart-dl URL -q 4k --format mkv
smart-dl URL --limit-rate 2M
smart-dl --update-ytdlp
smart-dl --set-cookie-browser firefox
smart-dl --export-config backup.json
smart-dl --import-config backup.json
smart-dl --watch-clipboard --watch-max 5
smart-dl --set-telegram-token BOT_TOKEN --set-telegram-chat CHAT_ID
smart-dl --notify-test
smart-dl --schedule add "https://youtube.com/watch?v=abc" --at 02:30
smart-dl --schedule list
smart-dl --schedule start --once
smart-dl --subs-check
smart-dl --aria2-rpc "https://example.com/file.zip"
smart-dl --api --api-port 8765

# برش ویدیو
smart-dl URL --clip 00:01:30-00:05:00

# استخراج صوت
smart-dl URL --audio-only --audio-format flac --audio-quality 320

# SponsorBlock
smart-dl URL --sponsorblock

# زیرنویس
smart-dl URL --subtitles en,fa --embed-subs

# تامبنیل و متادیتا
smart-dl URL --thumbnail --embed-thumbnail --embed-metadata

# دانلود گروهی
smart-dl --batch urls.txt -o ~/Downloads

# صف (quality/audio از پرچم‌های اصلی می‌آیند)
smart-dl --queue add URL1 URL2
smart-dl -q 720 --queue add URL1 URL2
smart-dl --audio-only --queue add URL1
smart-dl --queue start
smart-dl --queue start -o D:\Videos

# زمان‌بند شبانه + چک خودکار اشتراک‌ها (Task Scheduler):
smart-dl --schedule add "https://youtube.com/watch?v=abc" --at 02:30
smart-dl --schedule start --once
smart-dl --subs-check

smart-dl --queue add URL1 URL2 URL3
smart-dl --queue pause
smart-dl --queue resume
smart-dl --queue list
smart-dl --queue stats

# تاریخچه
smart-dl --history list --sort date
smart-dl --history search "keyword"
smart-dl --history stats
smart-dl --history re-download 42

# اشتراک‌ها
smart-dl --subscribe https://youtube.com/@channel
smart-dl --subscribe https://youtube.com/@channel --auto-dl
smart-dl --check-updates          # فهرست آپلودهای جدید
# SMARTDL_SUBS_AUTODL=1 smart-dl --check-updates  # همه را هم دانلود کند
smart-dl --my-subs

# حالت هوشمند
smart-dl --smart-mode on
smart-dl --smart-mode config  # تنظیمات تعاملی

# گالری تصاویر
smart-dl https://www.pixiv.net/artworks/12345

# دوره‌های آموزشی (مکتب‌خونه / فارادرس / Coursera)
smart-dl "https://www.coursera.org/learn/machine-learning"
smart-dl "https://www.coursera.org/learn/machine-learning" --max-lessons 5
smart-dl "https://maktabkhooneh.org/course/..." --all   # برداشتن سقف ۲۰ درس

# تورنت
smart-dl --torrent magnet:?xt=urn:btih:...

# تم‌ها
smart-dl --theme catppuccin
smart-dl --list-themes

# رابط فارسی
smart-dl --lang fa

# پروکسی
smart-dl --proxy socks5://127.0.0.1:10808

# فایل کوکی (Netscape)
smart-dl --cookies-file path/to/cookies.txt "https://www.youtube.com/watch?v=..."

# حالت پرتابل
smart-dl --portable

# پادکست
smart-dl "https://feeds.npr.org/510289/podcast.xml"
smart-dl "https://example.com/show.xml" --all-episodes
smart-dl "https://castbox.fm/channel/id2386830" --all-episodes
smart-dl "https://soundcloud.com/user/track"

# حالت ساکت با لاگ در فایل
smart-dl URL --quiet --log download.log
```

### نکات

- دانلودهای ناموفق با کد خروج `1` تمام می‌شوند و **هرگز** پیام موفقیت نمی‌گیرید.
- تاریخچه همهٔ نتایج دانلود را ثبت می‌کند (`--history list` / `--history stats`).
- حالت پرتابل (`--portable` یا یک `portable.txt` کنار برنامه) پیکربندی و پایگاه داده‌ها را زیر `./data` نگه می‌دارد.
- نصب خودکار وابستگی‌ها پیش‌فرض خاموش است؛ فقط در صورت نیاز `SMARTDL_AUTO_DEPS=1` بگذارید.

### دوره‌های پولی (مکتب‌خونه / Coursera / فارادرس)

درس‌های پولی یا ثبت‌نامی به نشست مرورگرِ لاگین‌شده نیاز دارند:

1. در Firefox/Edge/Chrome وارد سایت شوید.
2. در حالت تعاملی SmartDL کلید `c` را بزنید و همان مرورگر را انتخاب کنید (یا `--set-cookie-browser`).
3. لینک دوره را دوباره اجرا کنید. yt-dlp و API درس‌های Coursera از همان کوکی‌ها استفاده می‌کنند.

فارادرس برای اکثر دوره‌ها فهرست عمومی درس ندارد — بعد از لاگین، URL دوره را وارد کنید.

**راه دیگر:** یک `cookies.txt` (فرمت Netscape) با افزونهٔ مرورگر خروجی بگیرید:

```bash
smart-dl --cookies-file path/to/cookies.txt "https://www.youtube.com/watch?v=..."
```

---

## پلتفرم‌های پشتیبانی‌شده

| پلتفرم | پشتیبانی |
|---------|----------|
| یوتیوب (ویدیو، پلی‌لیست، کانال، Shorts) | ✅ |
| آپارات (ویدیو، پلی‌لیست) | ✅ |
| TikTok / Instagram / Twitter / Reddit / Twitch / Vimeo / ... | با yt-dlp |
| ۱۸۰۰+ سایت yt-dlp | با yt-dlp |
| لینک مستقیم MP3/M4A | ✅ |
| فید پادکست RSS | ✅ |
| نماوا / فیلیمو / رادیو جوان | متادیتا + yt-dlp |
| مکتب‌خونه / فارادرس | فهرست دوره + درس‌ها با کوکی (پولی = نشست لاگین‌شدهٔ شما) |
| Coursera | عنوان دوره + ماژول‌های هفتگی (عمومی)؛ درس‌ها وقتی کوکی مرورگر موجود باشد |
| Udemy / Hotmart / Teachable / ... | **فقط متادیتای عمومی** — محتوای پولی/DRM بدون دسترسی مجازِ خودتان معمولاً شکست می‌خورد |

---

## مقاومت شبکه

به‌طور خاص برای اتصالات ناپایدار ساخته شده:

- دانلودهای ناقص را به‌صورت خودکار ادامه می‌دهد (از اول دانلود نمی‌کند)
- بازتلاش با بک‌آف نمایی (۵ثانیه → ۷ثانیه → ۱۱ثانیه → ... تا ۵ دقیقه)
- سقف ۳۰ دقیقه‌ای برای مدت بازتلاش (قابل تنظیم)
- خطاهای کشنده (ffmpeg ندارد، ویدیو خصوصی، بلوک کپی‌رایت) فورا‌ً شکست می‌خورند
- قطع اتصال به‌صورت ساکت مدیریت می‌شود؛ دانلود وقتی شبکه برگشت ادامه می‌یابد

---

## سلب مسئولیت

SmartDL فقط برای **استفادهٔ شخصی** است. دانلود محتوای دارای حق چاپ بدون اجازه ممکن است شرایط استفادهٔ YouTube و قوانین کشور شما را نقض کند. نویسنده مسئولیتی در قبال سوءاستفاده از این ابزار ندارد. همیشه حق تولیدکنندگان محتوا را رعایت کنید.

---

## ☕ حمایت

SmartDL رایگان است و همیشه خواهد بود.
حمایت‌ها هزینهٔ انتشار سریع‌تر، تشخیص بهتر و نگهداری بلندمدت را تأمین می‌کنند.

[![Buy Me a Coffee](https://www.buymeacoffee.com/assets/img/custom_images/yellow_img.png)](https://buymeacoffee.com/alisadeghil)

---

## مجوز

[Apache-2.0](LICENSE) — مجوز با اجازه‌ی گسترده و اعطای صریح پتنت؛ ابزارهای تجاری می‌توانند بدون copyleft لینک بزنند.

برای امکانات در برنامه به [ROADMAP.md](ROADMAP.md) نگاه کنید.
