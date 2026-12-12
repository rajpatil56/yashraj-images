# YashRaj Images — Complete Multilingual Support & International SEO Plan

**Objective:** Add full native multilingual support and international SEO to YashRaj Images covering **all 28 distinct languages** verified across Smallpdf, iLovePDF, and iLoveIMG, while preserving 100% of existing tool logic, APIs, routes, and visual design.

---

## 1. Complete Verified Language Inventory (28 Languages)

Verified directly from:
- `C:\Users\RAJ PATIL\Downloads\fhxfh\www.iloveimg.com-all_pages.txt` (**26 languages**, matching `research_extracted/research/home.html` iLovePDF language switcher 1:1)
- `C:\Users\RAJ PATIL\Downloads\fhxfh\smallpdf.com-all_pages.txt` (**24 languages**, including `da` & `nb` not present on iLoveIMG/iLovePDF)

| # | URL Prefix | `hreflang` Code | `og:locale` | Native Language Name | English Name | Direction | Source Presence |
| :-: | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | `/` (canonical) + `/en/` redirect | `en` & `x-default` | `en_US` | English | English | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 2 | `/es/` | `es` | `es_ES` | Español | Spanish | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 3 | `/fr/` | `fr` | `fr_FR` | Français | French | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 4 | `/de/` | `de` | `de_DE` | Deutsch | German | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 5 | `/it/` | `it` | `it_IT` | Italiano | Italian | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 6 | `/pt/` | `pt` | `pt_BR` | Português | Portuguese | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 7 | `/ja/` | `ja` | `ja_JP` | 日本語 | Japanese | LTR | Smallpdf (`/jp`), iLovePDF, iLoveIMG |
| 8 | `/ru/` | `ru` | `ru_RU` | Русский | Russian | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 9 | `/ko/` | `ko` | `ko_KR` | 한국어 | Korean | LTR | Smallpdf (`/kr`), iLovePDF, iLoveIMG |
| 10 | `/zh-cn/` | `zh-Hans` | `zh_CN` | 中文 (简体) | Chinese (Simplified) | LTR | Smallpdf (`/cn`), iLovePDF, iLoveIMG |
| 11 | `/zh-tw/` | `zh-Hant` | `zh_TW` | 中文 (繁體) | Chinese (Traditional) | LTR | Smallpdf (`/zh-TW`), iLovePDF, iLoveIMG |
| 12 | `/ar/` | `ar` | `ar_AR` | العربية | Arabic | **RTL** | Smallpdf, iLovePDF, iLoveIMG |
| 13 | `/bg/` | `bg` | `bg_BG` | Български | Bulgarian | LTR | iLovePDF, iLoveIMG |
| 14 | `/ca/` | `ca` | `ca_ES` | Català | Catalan | LTR | iLovePDF, iLoveIMG |
| 15 | `/da/` | `da` | `da_DK` | Dansk | Danish | LTR | Smallpdf |
| 16 | `/nl/` | `nl` | `nl_NL` | Nederlands | Dutch | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 17 | `/el/` | `el` | `el_GR` | Ελληνικά | Greek | LTR | iLovePDF, iLoveIMG |
| 18 | `/hi/` | `hi` | `hi_IN` | हिन्दी | Hindi | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 19 | `/id/` | `id` | `id_ID` | Bahasa Indonesia | Indonesian | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 20 | `/ms/` | `ms` | `ms_MY` | Bahasa Melayu | Malay | LTR | Smallpdf (`/ms-MY`), iLovePDF, iLoveIMG |
| 21 | `/nb/` | `nb` | `nb_NO` | Norsk (bokmål) | Norwegian Bokmål | LTR | Smallpdf |
| 22 | `/pl/` | `pl` | `pl_PL` | Polski | Polish | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 23 | `/sv/` | `sv` | `sv_SE` | Svenska | Swedish | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 24 | `/th/` | `th` | `th_TH` | ภาษาไทย | Thai | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 25 | `/tr/` | `tr` | `tr_TR` | Türkçe | Turkish | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 26 | `/uk/` | `uk` | `uk_UA` | Українська | Ukrainian | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 27 | `/vi/` | `vi` | `vi_VN` | Tiếng Việt | Vietnamese | LTR | Smallpdf, iLovePDF, iLoveIMG |
| 28 | `/sw/` | `sw` | `sw_KE` | Kiswahili | Swahili | LTR | iLovePDF, iLoveIMG |

*(Note: Smallpdf's internal crawl had `cn`/`jp`/`kr`/`zh-TW` URL path variants alongside `zh-Hans`/`ja`/`ko`/`zh-Hant` language codes; we normalize cleanly to BCP-47 `hreflang` codes `zh-Hans`, `zh-Hant`, `ja`, `ko`, `ms`, `da`, `nb` etc. on clean `/zh-cn/`, `/zh-tw/`, `/ja/`, `/ko/`, `/ms/`, `/da/`, `/nb/` URLs matching iLoveIMG's standard subfolder paths!)*

---

## 2. Zero-Regression Localization Architecture

1. **Preserving All Existing Tool Logic:**
   - All Python backend processing routers (`pdf_routes.py`, `image_routes.py`, `job_routes.py`), services, Celery workers, `pdf-core.js`, `image-core.js`, `api-client.js`, and inline `<script>` tool blocks inside every `.html` page remain **100% untouched**.
2. **Server-Side Localized Rendering (`backend/i18n/` + `backend/main.py`):**
   - `backend/i18n/languages.py`: Metadata for all 28 languages (`code`, `hreflang`, `og_locale`, `native_name`, `dir`, URL prefix).
   - `backend/i18n/catalog.py` & `backend/i18n/data_*.py`: Comprehensive, natural, keyword-researched translations for all **27 non-English languages** covering:
     - Common UI, navigation, categories, uploader prompts, workspace buttons, error/toast messages, processing states, success screens, and footer text.
     - Unique localized names, titles, meta descriptions, localized search keywords, descriptions, steps, and FAQs for all **40 PDF & Image tools** (`27` PDF + `13` Image), `pdf.html`, `img.html`, `about.html`, `contact.html`, `guides.html`, and the `6` guide pages.
   - `backend/i18n/localizer.py`: Deterministic, cached SSR HTML transformer that takes any canonical English HTML page and renders a completely localized version (`lang`, `dir`, `<title>`, `<meta name="description">`, `<meta name="keywords">`, self-referencing `<link rel="canonical">`, 29 `<link rel="alternate" hreflang="...">` tags including `x-default`, localized Open Graph & Twitter tags, localized JSON-LD, localized visible DOM + language selector, and localized internal `<a href>` links), without altering any tool `<script>` logic!
   - `backend/main.py` Routes:
     - `GET /en` / `GET /en/` / `GET /en/{page_name}` -> `301` redirect to canonical `/` or `/{page_name}` so both `/en/...` and `/` resolve cleanly with zero duplicate English URLs.
     - `GET /{lang}` / `GET /{lang}/` -> Serves localized homepage (`index.html`).
     - `GET /{lang}/assets/{path}`, `/{lang}/img/{path}`, `/{lang}/font/{path}` -> Serves exact static files cleanly so relative JS constants like `DEFAULT_SAMPLE = 'assets/sample/sample-document.pdf'` work unchanged from any `/{lang}/` URL!
     - `GET /{lang}/{page_name}` -> Serves localized tool, hub, editorial, or guide HTML page!
     - `GET /sitemap.xml` -> XML Sitemap Index linking `/sitemaps/sitemap-{lang}.xml` for all 28 languages (`28 x 52 = 1,456` canonical URLs with `xhtml:link` hreflang alternates!).
3. **Interactive Language Selector & Client Runtime UI Localization:**
   - Language selector dropdown/menu integrated cleanly into the header & footer (styled via `assets/css/seo.css` — zero impact on existing tool buttons or upload layout), showing all 28 languages in their native scripts and linking directly to the matching current page in the target language.
   - `assets/js/i18n-ui.js`: Non-invasive UI observer/wrapper loaded after `app.js` that translates dynamic `showToast(...)` messages, `#processingTitle`, `#processingSubtitle`, and `#successMessage` updates into the active page language without editing any tool script.
