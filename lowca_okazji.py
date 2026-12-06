import os
import json
import time
import random
import re
import urllib.parse
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# ==========================================
# KONFIGURACJA UŻYTKOWNIKA
# ==========================================

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
PLIK_PAMIECI = "wyslane_oferty.json"

SZUKANE_PRODUKTY = [
    # --- KARTY GRAFICZNE ---
    {
        "nazwa": "RTX 5060",
        "fraza": "rtx 5060",
        "min_cena": 500,
        "max_cena": 1100,
        "wymagaj": ["5060"],
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5060 Ti",
        "fraza": "rtx 5060 ti",
        "min_cena": 700,
        "max_cena": 1450,
        "wymagaj": ["5060"],
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5070",
        "fraza": "rtx 5070",
        "min_cena": 1100,
        "max_cena": 2150,
        "wymagaj": ["5070"],
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },

    # --- PAMIĘĆ RAM DDR5 (MIN. 16 GB) ---
    {
        "nazwa": "RAM DDR5 16GB",
        "fraza": "ddr5 16gb",
        "min_cena": 80,
        "max_cena": 450,
        "wymagaj": ["ddr5"],
        "wyklucz": ["sodimm", "so-dimm", "laptop", "8gb", "8 gb", "4gb", "ddr4", "ddr3", "uszkodzon"]
    },
    {
        "nazwa": "RAM DDR5 32GB",
        "fraza": "ddr5 32gb",
        "min_cena": 180,
        "max_cena": 850,
        "wymagaj": ["ddr5"],
        "wyklucz": ["sodimm", "so-dimm", "laptop", "16gb", "8gb", "ddr4", "ddr3", "uszkodzon"]
    },

    # --- PAMIĘĆ RAM DDR4 (1x16GB LUB 2x16GB) ---
    {
        "nazwa": "RAM DDR4 16GB (1 kość)",
        "fraza": "ddr4 16gb",
        "min_cena": 45,
        "max_cena": 130,
        "wymagaj": ["ddr4"],
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "2x8", "2x 8", "2 x 8", "kit", "dual", "8gb", "8 gb", "4gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (2x16GB)",
        "fraza": "ddr4 2x16gb",
        "min_cena": 90,
        "max_cena": 250,
        "wymagaj": ["ddr4"],
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "1x32", "1x 32", "4x8", "4x 8", "single", "8gb", "8 gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },

    # --- LAPTOPY ASUS ROG FLOW ---
    {
        "nazwa": "ASUS ROG Flow X13",
        "fraza": "rog flow x13",
        "min_cena": 1500,
        "max_cena": 3200,
        "wymagaj": ["flow", "x13"],
        "wyklucz": [
            "uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca",
            "x16", "z13", "phone", "telefon", "pixel", "ally", "zephyrus", "strix"
        ]
    },
    {
        "nazwa": "ASUS ROG Flow X16",
        "fraza": "rog flow x16",
        "min_cena": 2000,
        "max_cena": 4500,
        "wymagaj": ["flow", "x16"],
        "wyklucz": [
            "uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca",
            "x13", "z13", "phone", "telefon", "pixel", "ally", "zephyrus", "strix"
        ]
    },

    # --- MONITORY OLED (UŻYWKI DO 900 ZŁ, MIN 400 ZŁ) ---
    {
        "nazwa": "Monitor AOC Q27G41ZDF OLED",
        "fraza": "Q27G41ZDF",
        "min_cena": 400,
        "max_cena": 900,
        "wymagaj": ["q27g41", "aoc"],
        "wyklucz": [
            "uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "stojak",
            "pudełko", "karton", "lenovo", "legion", "samsung", "lg", "msi", "dell"
        ]
    },
    {
        "nazwa": "Inne Monitory OLED 27 cali (QD-OLED / WOLED)",
        "fraza": "monitor oled 27",
        "min_cena": 400,
        "max_cena": 900,
        "wymagaj": ["oled"],
        "wyklucz": [
            "uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "stojak",
            "pudełko", "karton", "folia", "szkło", "switch", "steam deck", "vita"
        ]
    },

    # --- OSTRZA ONEBLADE 360 ---
    {
        "nazwa": "Ostrza Philips OneBlade 360",
        "fraza": "oneblade 360 ostrza",
        "min_cena": 15,
        "max_cena": 65,
        "wymagaj": ["ostrza", "ostrze", "wkład", "wklady", "wkłady", "nożyk", "nozyki", "nożyki"],
        "wyklucz": [
            "zamiennik", "zamienniki", "nieoryginalne", "etui", "pokrowiec",
            "nasadka", "grzebień", "ładowarka", "kabel", "maszynka", "golarka",
            "trymer", "stojak", "uchwyt", "baza", "stacja"
        ]
    }
]

# Unikalne zapytania na OLX (łączy bliźniacze frazy, żeby nie robić zbędnych requestów)
ZAPYTANIA_OLX = [
    "rtx 5060",
    "rtx 5070",
    "ddr5",
    "ddr4 16gb",
    "rog flow",
    "monitor oled 27",
    "oneblade 360 ostrza"
]

# ==========================================
# OBSŁUGA PAMIĘCI (SŁOWNIK {LINK: CENA})
# ==========================================

def wczytaj_pamiec():
    if os.path.exists(PLIK_PAMIECI):
        try:
            with open(PLIK_PAMIECI, "r", encoding="utf-8") as f:
                dane = json.load(f)
                if isinstance(dane, dict):
                    return dane
                if isinstance(dane, list):
                    return {link: 0 for link in dane}
        except Exception:
            return {}
    return {}

def zapisz_pamiec(wyslane_dict):
    elementy = list(wyslane_dict.items())[-2500:]
    slownik = dict(elementy)
    zawartosc = slownik if slownik else "Nothing here, Go Along...."
    with open(PLIK_PAMIECI, "w", encoding="utf-8") as f:
        json.dump(zawartosc, f, indent=2, ensure_ascii=False)

WYSŁANE_OFERTY = wczytaj_pamiec()
WYSLANE_W_TEJ_SESJI = set()  # Chroni przed dublami tego samego ogłoszenia wyróżnionego i zwykłego

# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def wyslij_powiadomienie(zrodlo, typ_oferty, produkt_nazwa, tytul, cena, link, stara_cena=None):
    if stara_cena and stara_cena > cena:
        obnizka = stara_cena - cena
        naglowek = f"📉 **OBNIŻKA CENY (-{obnizka} zł) ({typ_oferty})!** 📉"
        linia_ceny = f"**Cena:** ~~{stara_cena} zł~~ ➡️ **{cena} zł**"
    else:
        naglowek = f"🚨 **ZNALEZIONO OKAZJĘ ({typ_oferty})!** 🚨"
        linia_ceny = f"**Cena:** {cena} zł"

    wiadomosc = (
        f"{naglowek}\n"
        f"**Kategoria:** {produkt_nazwa}\n"
        f"**Źródło:** {zrodlo}\n"
        f"**Oferta:** {tytul}\n"
        f"{linia_ceny}\n"
        f"🔗 [Przejdź do oferty]({link})"
    )
    print(f"✅ TRAFIENIE: [{zrodlo}] ({produkt_nazwa}) {tytul} - {cena} zł")

    if DISCORD_WEBHOOK_URL:
        try:
            r = requests.post(DISCORD_WEBHOOK_URL, json={"content": wiadomosc}, timeout=10)
            if r.status_code not in (200, 204):
                print(f"   [Błąd Discord HTTP {r.status_code}]: {r.text}")
        except Exception as e:
            print(f"   [Błąd Discorda]: {e}")
    else:
        print("   ⚠️ UWAGA: Brak DISCORD_WEBHOOK_URL!")

def dopasuj_i_wyslij(zrodlo, typ_oferty, tytul, cena, link):
    if not link or cena is None:
        return

    czysty_link = link.split("#")[0].split("?")[0]
    klucz_sesji = (tytul.lower().strip(), cena)
    if klucz_sesji in WYSLANE_W_TEJ_SESJI:
        return

    # Sprawdzamy ofertę przeciwko wszystkim regułom z SZUKANE_PRODUKTY
    for konf in SZUKANE_PRODUKTY:
        if czy_pasuje(tytul, cena, konf):
            if czysty_link not in WYSŁANE_OFERTY:
                WYSŁANE_OFERTY[czysty_link] = cena
                WYSLANE_W_TEJ_SESJI.add(klucz_sesji)
                wyslij_powiadomienie(zrodlo, typ_oferty, konf["nazwa"], tytul, cena, czysty_link)
            else:
                poprzednia_cena = WYSŁANE_OFERTY[czysty_link]
                if isinstance(poprzednia_cena, (int, float)) and poprzednia_cena > 0 and cena < poprzednia_cena:
                    WYSŁANE_OFERTY[czysty_link] = cena
                    WYSLANE_W_TEJ_SESJI.add(klucz_sesji)
                    wyslij_powiadomienie(zrodlo, typ_oferty, konf["nazwa"], tytul, cena, czysty_link, stara_cena=poprzednia_cena)
            break

def wyczysc_cene(tekst_ceny):
    if not tekst_ceny:
        return None
    tekst = tekst_ceny.lower().replace("zł", "").replace("\xa0", "").replace(" ", "").strip()
    tekst = tekst.split(",")[0].split(".")[0]
    cyfry = re.sub(r"[^\d]", "", tekst)
    return int(cyfry) if cyfry else None

def czy_pasuje(tytul, cena, konfiguracja):
    min_c = konfiguracja.get("min_cena", 15)
    max_c = konfiguracja["max_cena"]
    
    if cena is None or cena > max_c or cena < min_c:
        return False
    
    tytul_lower = tytul.lower()

    wymagane = konfiguracja.get("wymagaj", [])
    if wymagane and not any(w.lower() in tytul_lower for w in wymagane):
        return False

    if konfiguracja["nazwa"] == "RTX 5060" and "ti" in tytul_lower.split():
        return False
    if konfiguracja["nazwa"] == "RTX 5060 Ti" and "ti" not in tytul_lower:
        return False

    if konfiguracja["nazwa"] == "RAM DDR4 32GB (2x16GB)":
        if "32gb" not in tytul_lower.replace(" ", "") and "2x16" not in tytul_lower.replace(" ", ""):
            return False

    for slowo in konfiguracja["wyklucz"]:
        if slowo.lower() in tytul_lower:
            return False

    return True

def pobierz_html(page, url, nazwa_zrodla, czekaj_ms=1400):
    resp = page.goto(url, wait_until="load", timeout=20000)
    page.wait_for_timeout(czekaj_ms)
    status = resp.status if resp else "brak"
    tytul_strony = page.title()
    if status in (403, 429, 503) or "error: the request" in tytul_strony.lower() or "captcha" in tytul_strony.lower():
        print(f"   ⛔ [{nazwa_zrodla}] Zablokowano (HTTP {status} | {tytul_strony})")
        return None
    return BeautifulSoup(page.content(), "html.parser")

# ==========================================
# SKANERY (OLX + PEPPER.PL + DEALSY.PL)
# ==========================================

def sprawdz_olx(page, fraza):
    query = urllib.parse.quote(fraza)
    url = f"https://www.olx.pl/oferty/q-{query}/?search%5Border%5D=created_at:desc"
    try:
        soup = pobierz_html(page, url, "OLX", 1200)
        if not soup:
            return False
        oferty = soup.select('[data-cy="l-card"]')
        print(f"   [OLX: {fraza}] Przeglądam {min(len(oferty), 30)} z {len(oferty)} ogłoszeń.")
        for oferta in oferty[:30]:
            tytul_el = oferta.select_one("h6") or oferta.select_one("h4")
            cena_el = oferta.select_one('[data-testid="ad-price"]')
            link_el = oferta.select_one("a")
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href")
                link = href if href.startswith("http") else f"https://www.olx.pl{href}"
                dopasuj_i_wyslij("OLX", "OGŁOSZENIE", tytul, cena, link)
        return True
    except Exception as e:
        print(f"   ⚠️ [OLX: {fraza}] Błąd: {e}")
        return True

def sprawdz_pepper(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.pepper.pl/search?q={query}&sortBy=new"
    try:
        soup = pobierz_html(page, url, "Pepper.pl", 1500)
        if not soup:
            return
        okazje = soup.select("article.thread")
        print(f"   [Pepper.pl: {konf['nazwa']}] Przeglądam {min(len(okazje), 20)} z {len(okazje)} okazji.")
        for okazja in okazje[:20]:
            tekst_karty = okazja.get_text(" ", strip=True).lower()
            if "wygasła" in tekst_karty or "zakończona" in tekst_karty:
                continue

            tytul_el = okazja.select_one("a.thread-title")
            cena_el = okazja.select_one(".thread-price")
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = tytul_el.get("href")
                link = href if href.startswith("http") else f"https://www.pepper.pl{href}"
                dopasuj_i_wyslij("Pepper.pl", "PROMOCJA / SKLEP", tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Pepper.pl] Błąd: {e}")

def sprawdz_dealsy_glowna(page):
    # Skanujemy raz stronę główną Dealsy.pl (30 najnowszych wpisów) zamiast 12 pustych wyszukiwań
    url = "https://dealsy.pl/"
    try:
        soup = pobierz_html(page, url, "Dealsy.pl", 1500)
        if not soup:
            return
        wpisy = soup.select("article, .post, .deal-item, a[href*='dealsy.pl/']")
        print(f"   [Dealsy.pl] Przeglądam {min(len(wpisy), 40)} najnowszych wpisów ze strony głównej.")
        for wpis in wpisy[:40]:
            tekst_calosci = wpis.get_text(" ", strip=True)
            if len(tekst_calosci) < 10 or "wygasł" in tekst_calosci.lower():
                continue

            tytul_el = wpis.select_one("h2 a, h3 a, .entry-title a") if wpis.name != "a" else wpis
            if not tytul_el:
                continue

            tytul = tytul_el.get_text(strip=True)
            link = tytul_el.get("href")
            if not link:
                continue

            cena = None
            if wpis.name != "a":
                cena_el = wpis.select_one('[class*="price"], .cena, .deal-price')
                if cena_el:
                    cena = wyczysc_cene(cena_el.get_text())
            if cena is None:
                dopasowanie_ceny = re.search(r"(\d[\d\s]{1,6})\s*zł", tekst_calosci, re.IGNORECASE)
                if dopasowanie_ceny:
                    cena = wyczysc_cene(dopasowanie_ceny.group(1))

            dopasuj_i_wyslij("Dealsy.pl", "OKAZJA / ALERT", tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Dealsy.pl] Błąd: {e}")

# ==========================================
# POJEDYNCZY CYKL SKANOWANIA
# ==========================================

def utworz_kontekst(browser):
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        viewport={"width": 1920, "height": 1080},
        locale="pl-PL"
    )
    page = context.new_page()
    page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    page.route("**/*.{png,jpg,jpeg,gif,webp,svg,mp4,woff,woff2}", lambda route: route.abort())
    return context, page

def uruchom_skan():
    start = time.time()
    print(f"🚀 [{time.strftime('%Y-%m-%d %H:%M:%S')}] Start skanu (OLX + Pepper.pl + Dealsy.pl)...")
    if not DISCORD_WEBHOOK_URL:
        print("❌ KRYTYCZNE: Brak DISCORD_WEBHOOK_URL w zmiennych środowiskowych!")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context, page = utworz_kontekst(browser)

        # 1. Skan OLX (7 zgrupowanych zapytań + reset ciasteczek po 4. zapytaniu przeciwko limitowi CloudFront)
        for idx, fraza in enumerate(ZAPYTANIA_OLX):
            if idx == 4:
                print("   🔄 Odświeżam sesję przeglądarki dla drugiej połowy OLX...")
                context.close()
                time.sleep(4.0)
                context, page = utworz_kontekst(browser)

            udany = sprawdz_olx(page, fraza)
            if not udany:
                print("   ⏸️ OLX zablokował sesję — kończę OLX i przechodzę do Pepper.pl.")
                break
            time.sleep(random.uniform(3.0, 4.5))

        # 2. Skan Pepper.pl (wszystkie 12 kategorii)
        for konf in SZUKANE_PRODUKTY:
            sprawdz_pepper(page, konf)

        # 3. Skan strony głównej Dealsy.pl
        sprawdz_dealsy_glowna(page)

        context.close()
        browser.close()

    zapisz_pamiec(WYSŁANE_OFERTY)
    czas = round(time.time() - start, 1)
    print(f"✅ Skan zakończony w {czas}s, pamięć zapisana.")

if __name__ == "__main__":
    uruchom_skan()
