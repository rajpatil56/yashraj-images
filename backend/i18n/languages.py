"""Complete 28-language registry verified from Smallpdf, iLovePDF, and iLoveIMG."""

LANGUAGES = [
    {"code": "en",    "hreflang": "en",      "og_locale": "en_US", "native": "English",           "english": "English",              "dir": "ltr"},
    {"code": "es",    "hreflang": "es",      "og_locale": "es_ES", "native": "Español",           "english": "Spanish",              "dir": "ltr"},
    {"code": "fr",    "hreflang": "fr",      "og_locale": "fr_FR", "native": "Français",          "english": "French",               "dir": "ltr"},
    {"code": "de",    "hreflang": "de",      "og_locale": "de_DE", "native": "Deutsch",           "english": "German",               "dir": "ltr"},
    {"code": "it",    "hreflang": "it",      "og_locale": "it_IT", "native": "Italiano",          "english": "Italian",              "dir": "ltr"},
    {"code": "pt",    "hreflang": "pt",      "og_locale": "pt_BR", "native": "Português",         "english": "Portuguese",           "dir": "ltr"},
    {"code": "ja",    "hreflang": "ja",      "og_locale": "ja_JP", "native": "日本語",             "english": "Japanese",             "dir": "ltr"},
    {"code": "ru",    "hreflang": "ru",      "og_locale": "ru_RU", "native": "Русский",           "english": "Russian",              "dir": "ltr"},
    {"code": "ko",    "hreflang": "ko",      "og_locale": "ko_KR", "native": "한국어",             "english": "Korean",               "dir": "ltr"},
    {"code": "zh-cn", "hreflang": "zh-Hans", "og_locale": "zh_CN", "native": "中文 (简体)",        "english": "Chinese (Simplified)", "dir": "ltr"},
    {"code": "zh-tw", "hreflang": "zh-Hant", "og_locale": "zh_TW", "native": "中文 (繁體)",        "english": "Chinese (Traditional)","dir": "ltr"},
    {"code": "ar",    "hreflang": "ar",      "og_locale": "ar_AR", "native": "العربية",           "english": "Arabic",               "dir": "rtl"},
    {"code": "bg",    "hreflang": "bg",      "og_locale": "bg_BG", "native": "Български",         "english": "Bulgarian",            "dir": "ltr"},
    {"code": "ca",    "hreflang": "ca",      "og_locale": "ca_ES", "native": "Català",            "english": "Catalan",              "dir": "ltr"},
    {"code": "da",    "hreflang": "da",      "og_locale": "da_DK", "native": "Dansk",             "english": "Danish",               "dir": "ltr"},
    {"code": "nl",    "hreflang": "nl",      "og_locale": "nl_NL", "native": "Nederlands",        "english": "Dutch",                "dir": "ltr"},
    {"code": "el",    "hreflang": "el",      "og_locale": "el_GR", "native": "Ελληνικά",          "english": "Greek",                "dir": "ltr"},
    {"code": "hi",    "hreflang": "hi",      "og_locale": "hi_IN", "native": "हिन्दी",             "english": "Hindi",                "dir": "ltr"},
    {"code": "id",    "hreflang": "id",      "og_locale": "id_ID", "native": "Bahasa Indonesia",  "english": "Indonesian",           "dir": "ltr"},
    {"code": "ms",    "hreflang": "ms",      "og_locale": "ms_MY", "native": "Bahasa Melayu",     "english": "Malay",                "dir": "ltr"},
    {"code": "nb",    "hreflang": "nb",      "og_locale": "nb_NO", "native": "Norsk (bokmål)",    "english": "Norwegian Bokmal",     "dir": "ltr"},
    {"code": "pl",    "hreflang": "pl",      "og_locale": "pl_PL", "native": "Polski",            "english": "Polish",               "dir": "ltr"},
    {"code": "sv",    "hreflang": "sv",      "og_locale": "sv_SE", "native": "Svenska",           "english": "Swedish",              "dir": "ltr"},
    {"code": "th",    "hreflang": "th",      "og_locale": "th_TH", "native": "ภาษาไทย",           "english": "Thai",                 "dir": "ltr"},
    {"code": "tr",    "hreflang": "tr",      "og_locale": "tr_TR", "native": "Türkçe",            "english": "Turkish",              "dir": "ltr"},
    {"code": "uk",    "hreflang": "uk",      "og_locale": "uk_UA", "native": "Українська",        "english": "Ukrainian",            "dir": "ltr"},
    {"code": "vi",    "hreflang": "vi",      "og_locale": "vi_VN", "native": "Tiếng Việt",        "english": "Vietnamese",           "dir": "ltr"},
    {"code": "sw",    "hreflang": "sw",      "og_locale": "sw_KE", "native": "Kiswahili",         "english": "Swahili",              "dir": "ltr"},
]

LANG_MAP = {item["code"]: item for item in LANGUAGES}
NON_EN_CODES = [item["code"] for item in LANGUAGES if item["code"] != "en"]
ALL_LANG_CODES = [item["code"] for item in LANGUAGES]


def localized_path(lang_code: str, canonical_fname: str) -> str:
    """Return relative URL path from root for a given language & canonical filename."""
    if lang_code == "en":
        return "/" if canonical_fname == "index.html" else f"/{canonical_fname}"
    return f"/{lang_code}/" if canonical_fname == "index.html" else f"/{lang_code}/{canonical_fname}"


def localized_abs_url(base_url: str, lang_code: str, canonical_fname: str) -> str:
    base = base_url.rstrip("/")
    return f"{base}{localized_path(lang_code, canonical_fname)}"
