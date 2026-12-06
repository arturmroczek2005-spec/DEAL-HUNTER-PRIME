import os
import json
import time
import random
import re
import urllib.parse
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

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
        "max_cena": 1100,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "karton", "komputer", "pc", "laptop", "blok wodny"]
    },
    {
        "nazwa": "RTX 5060 Ti",
        "fraza": "rtx 5060 ti",
        "max_cena": 1450,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "blok wodny"]
    },
    {
        "nazwa": "RTX 5070",
        "fraza": "rtx 5070",
        "max_cena": 2150,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },

    # --- PAMIĘĆ RAM DDR5 (MIN. 16 GB) ---
    {
        "nazwa": "RAM DDR5 16GB",
        "fraza": "ram ddr5 16gb",
        "max_cena": 450,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "8gb", "8 gb", "4gb", "ddr4", "ddr3", "uszkodzon"]
    },
    {
        "nazwa": "RAM DDR5 32GB",
        "fraza": "ram ddr5 32gb",
        "max_cena": 850,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "16gb", "8gb", "ddr4", "ddr3", "uszkodzon"]
    },

    # --- PAMIĘĆ RAM DDR4 (1x16GB LUB 2x16GB) ---
    {
        "nazwa": "RAM DDR4 16GB (1 kość)",
        "fraza": "ram ddr4 16gb",
        "max_cena": 130,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "2x8", "2x 8", "2 x 8", "kit", "dual", "8gb", "8 gb", "4gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (2x16GB)",
        "fraza": "ram ddr4 2x16gb",
        "max_cena": 250,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer","4x8", "4x 8","8gb", "8 gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },

    # --- LAPTOPY ASUS ROG FLOW ---
    {
        "nazwa": "ASUS ROG Flow X13",
        "fraza": "rog flow x13",
        "max_cena": 3200,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x16", "z13"]
    },
    {
        "nazwa": "ASUS ROG Flow X16",
        "fraza": "rog flow x16",
        "max_cena": 4500,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x13", "z13"]
    },

    # --- MONITORY OLED ---
    {
        "nazwa": "Monitor AOC Q27G41ZDF OLED",
        "fraza": "Q27G41ZDF",
        "max_cena": 1250,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzony", "wypalony", "uchwyt", "pudełko", "karton"]
    },
    {
        "nazwa": "Inne Monitory OLED 27 cali (QD-OLED / WOLED)",
        "fraza": "monitor oled 27",
        "max_cena": 1650,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzony", "wypalony", "karton", "folia", "szkło"]
    },

    # --- OSTRZA ONEBLADE 360 ---
    {
        "nazwa": "Ostrza Philips OneBlade 360",
        "fraza": "philips oneblade 360 ostrza",
        "max_cena": 999,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["nieoryginalne", "etui", "pokrowiec", "nasadka", "ładowarka", "kabel"]
    }
]

# ==========================================
# OBSŁUGA PAMIĘCI (PLIK JSON - OPCJA B)
# ==========================================

def wczytaj_pamiec():
    if os.path.exists(PLIK_PAMIECI):
        try:
            with open(PLIK_PAMIECI, "r", encoding="utf-8") as f:
                dane = json.load(f)
                return set(dane) if isinstance(dane, list) else set()
        except Exception:
            return set()
    return set()

def zapisz_pamiec(wyslane_set):
    lista = list(wyslane_set)[-2500:]
    zawartosc = lista if lista else "Nothing here, Go Along...."
    with open(PLIK_PAMIECI, "w", encoding="utf-8") as f:
        json.dump(zawartosc, f, indent=2, ensure_ascii=False)

WYSŁANE_OFERTY = wczytaj_pamiec()

# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def wyslij_powiadomienie(sklep, typ_oferty, produkt_nazwa, tytul, cena, link):
    wiadomosc = (
        f"🚨 **ZNALEZIONO OKAZJĘ ({typ_oferty})!** 🚨\n"
        f"**Kategoria:** {produkt_nazwa}\n"
        f"**Sklep:** {sklep}\n"
        f"**Oferta:** {tytul}\n"
        f"**Cena:** {cena} zł\n"
        f"🔗 [Przejdź do oferty]({link})"
    )
    print(f"✅ TRAFIENIE: [{sklep}] {tytul} - {cena} zł")

    if DISCORD_WEBHOOK_URL:
        try:
            r = requests.post(DISCORD_WEBHOOK_URL, json={"content": wiadomosc}, timeout=10)
            if r.status_code not in (200, 204):
                print(f"[Błąd Discord HTTP {r.status_code}]: {r.text}")
        except Exception as e:
            print(f"[Błąd Discorda]: {e}")
    else:
        print("⚠️ UWAGA: Zmienna DISCORD_WEBHOOK_URL jest pusta! Sprawdź Secrets w GitHubie.")

def wyczysc_cene(tekst_ceny):
    if not tekst_ceny:
        return None
    tekst = tekst_ceny.lower().replace("zł", "").replace("\xa0", "").replace(" ", "").strip()
    tekst = tekst.split(",")[0]
    cyfry = re.sub(r"[^\d]", "", tekst)
    return int(cyfry) if cyfry else None

def czy_pasuje(tytul, cena, konfiguracja, wymus_open_box=False):
    if cena is None or cena > konfiguracja["max_cena"] or cena < 15:
        return False
    
    tytul_lower = tytul.lower()

    if konfiguracja["nazwa"] == "RTX 5060" and "ti" in tytul_lower.split():
        return False
    if konfiguracja["nazwa"] == "RTX 5060 Ti" and "ti" not in tytul_lower:
        return False

    if konfiguracja["nazwa"] == "RAM DDR4 32GB (2x16GB)":
        if "32gb" not in tytul_lower.replace(" ", "") and "2x16" not in tytul_lower.replace(" ", ""):
            return False

    if "ASUS ROG Flow" in konfiguracja["nazwa"] and cena < 1200:
        return False

    for slowo in konfiguracja["wyklucz"]:
        if slowo.lower() in tytul_lower:
            return False

    if konfiguracja.get("tylko_open_box") and not wymus_open_box:
        slowa_open_box = ["outlet", "zwrot", "ekspozycj", "powystawow", "rozpakowan", "open box", "odnowion"]
        if not any(s in tytul_lower for s in slowa_open_box):
            return False

    return True

def pobierz_html(page, url, nazwa_sklepu, czekaj_ms=2500):
    resp = page.goto(url, wait_until="domcontentloaded", timeout=20000)
    page.wait_for_timeout(czekaj_ms)
    status = resp.status if resp else "brak"
    tytul_strony = page.title()
    if status in (403, 429, 503) or "captcha" in tytul_strony.lower() or "datadome" in tytul_strony.lower() or "just a moment" in tytul_strony.lower():
        print(f"   ⛔ [{nazwa_sklepu}] Zablokowano (HTTP {status} | Tytuł: {tytul_strony})")
        return None
    return BeautifulSoup(page.content(), "html.parser")

# ==========================================
# SKANERY SKLEPÓW
# ==========================================

def sprawdz_xkom_outlet_allegro(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://allegro.pl/uzytkownik/x-kom_outlet?string={query}&order=p"
    try:
        soup = pobierz_html(page, url, "x-kom Outlet", 2500)
        if not soup: return
        oferty = soup.select("article")
        for oferta in oferty[:8]:
            tytul_el = oferta.select_one("h2 a")
            cena_el = oferta.select_one('[aria-label*="zł aktualna cena"], [aria-label*="zł cena"]')
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get("aria-label"))
                link = tytul_el.get("href").split("?")[0]
                if link and link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=True):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("x-kom OUTLET (Allegro)", "OPEN BOX", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [x-kom Outlet] Błąd: {e}")

def sprawdz_media_expert_outlet(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.mediaexpert.pl/outlet?query[querystring]={query}&sort=price_asc"
    try:
        soup = pobierz_html(page, url, "Media Expert Outlet", 2500)
        if not soup: return
        for oferta in soup.select(".offer-box")[:8]:
            tytul_el = oferta.select_one("h2.name a")
            cena_el = oferta.select_one(".main-price .whole")
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = tytul_el.get("href")
                link = f"https://www.mediaexpert.pl{href}" if href.startswith("/") else href
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=True):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("Media Expert OUTLET", "OPEN BOX", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Media Expert Outlet] Błąd: {e}")

def sprawdz_allegro(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    filtr_stanu = "&stan=powystawowy&stan=po-zwrocie" if konf.get("tylko_open_box") else ""
    url = f"https://allegro.pl/listing?string={query}&order=n{filtr_stanu}"
    try:
        soup = pobierz_html(page, url, "Allegro", 2500)
        if not soup: return
        oferty = soup.select("article")
        for oferta in oferty[:10]:
            tytul_el = oferta.select_one("h2 a")
            cena_el = oferta.select_one('[aria-label*="zł aktualna cena"], [aria-label*="zł cena"]')
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get("aria-label"))
                link = tytul_el.get("href").split("?")[0]
                if link and link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=bool(filtr_stanu)):
                    WYSŁANE_OFERTY.add(link)
                    typ = "OPEN BOX / ZWROT" if filtr_stanu else "OFERTA"
                    wyslij_powiadomienie("Allegro", typ, konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Allegro] Błąd: {e}")

def sprawdz_olx(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.olx.pl/oferty/q-{query}/?search%5Border%5D=created_at:desc"
    try:
        soup = pobierz_html(page, url, "OLX", 2000)
        if not soup: return
        oferty = soup.select('[data-cy="l-card"]')
        for oferta in oferty[:10]:
            tytul_el = oferta.select_one("h6")
            cena_el = oferta.select_one('[data-testid="ad-price"]')
            link_el = oferta.select_one("a")
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href").split("#")[0]
                link = href if href.startswith("http") else f"https://www.olx.pl{href}"
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("OLX", "OGŁOSZENIE", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [OLX] Błąd: {e}")

def sprawdz_xkom(page, konf):
    if konf.get("tylko_open_box") or konf.get("tylko_rynek_wtorny"):
        return
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.x-kom.pl/szukaj?q={query}&sort_by=price_asc"
    try:
        soup = pobierz_html(page, url, "x-kom", 2500)
        if not soup: return
        for prod in soup.select('div[data-name="productCard"]')[:8]:
            tytul_el = prod.select_one("h3")
            cena_el = prod.select_one('[data-name="productPrice"]')
            link_el = prod.select_one("a")
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href")
                link = f"https://www.x-kom.pl{href}" if href.startswith("/") else href
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("x-kom", "SKLEP", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [x-kom] Błąd: {e}")

def sprawdz_media_expert(page, konf):
    if konf.get("tylko_open_box") or konf.get("tylko_rynek_wtorny"):
        return
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.mediaexpert.pl/search?query[querystring]={query}&sort=price_asc"
    try:
        soup = pobierz_html(page, url, "Media Expert", 2500)
        if not soup: return
        for oferta in soup.select(".offer-box")[:8]:
            tytul_el = oferta.select_one("h2.name a")
            cena_el = oferta.select_one(".main-price .whole")
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = tytul_el.get("href")
                link = f"https://www.mediaexpert.pl{href}" if href.startswith("/") else href
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("Media Expert", "SKLEP", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Media Expert] Błąd: {e}")

def sprawdz_euro_rtv(page, konf):
    if konf.get("tylko_rynek_wtorny"):
        return
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.euro.com.pl/search.bhtml?keyword={query}"
    try:
        soup = pobierz_html(page, url, "RTV Euro AGD", 2500)
        if not soup: return
        for oferta in soup.select(".box-medium")[:8]:
            tytul_el = oferta.select_one("h4 a")
            cena_el = oferta.select_one(".price-template__large--total")
            tekst_calosci = oferta.get_text(" ", strip=True).lower()
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = tytul_el.get("href")
                link = f"https://www.euro.com.pl{href}" if href.startswith("/") else href
                jest_outlet = "outlet" in tekst_calosci or "ekspozycj" in tekst_calosci
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=jest_outlet):
                    WYSŁANE_OFERTY.add(link)
                    typ = "OUTLET" if jest_outlet else "SKLEP"
                    wyslij_powiadomienie("RTV Euro AGD", typ, konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [RTV Euro AGD] Błąd: {e}")

def sprawdz_media_markt(page, konf):
    if konf.get("tylko_rynek_wtorny"):
        return
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://mediamarkt.pl/pl/search.html?query={query}&sort=currentprice+asc"
    try:
        soup = pobierz_html(page, url, "Media Markt", 2500)
        if not soup: return
        for oferta in soup.select('[data-test="mms-product-card"]')[:8]:
            tytul_el = oferta.select_one('[data-test="product-title"]')
            cena_el = oferta.select_one('[data-test="mms-price"]')
            link_el = oferta.select_one("a")
            tekst_calosci = oferta.get_text(" ", strip=True).lower()
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href")
                link = f"https://mediamarkt.pl{href}" if href.startswith("/") else href
                jest_outlet = "outlet" in tekst_calosci or "ekspozycj" in tekst_calosci
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=jest_outlet):
                    WYSŁANE_OFERTY.add(link)
                    typ = "OUTLET" if jest_outlet else "SKLEP"
                    wyslij_powiadomienie("Media Markt", typ, konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Media Markt] Błąd: {e}")

# ==========================================
# POJEDYNCZY CYKL SKANOWANIA
# ==========================================

def uruchom_skan():
    start = time.time()
    print(f"🚀 [{time.strftime('%Y-%m-%d %H:%M:%S')}] Start skanu...")
    if not DISCORD_WEBHOOK_URL:
        print("❌ KRYTYCZNE: Brak DISCORD_WEBHOOK_URL w zmiennych środowiskowych!")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="pl-PL"
        )
        page = context.new_page()
        stealth_sync(page)
        # Blokujemy tylko ciężkie obrazki/wideo, zostawiamy CSS i JS, żeby sklepy poprawnie renderowały oferty
        page.route("**/*.{png,jpg,jpeg,gif,webp,svg,mp4,woff,woff2}", lambda route: route.abort())

        for konf in SZUKANE_PRODUKTY:
            print(f"🔎 Szukam: {konf['nazwa']} (max {konf['max_cena']} zł)...")
            sprawdz_xkom_outlet_allegro(page, konf)
            sprawdz_media_expert_outlet(page, konf)
            sprawdz_allegro(page, konf)
            sprawdz_olx(page, konf)
            sprawdz_xkom(page, konf)
            sprawdz_media_expert(page, konf)
            sprawdz_euro_rtv(page, konf)
            sprawdz_media_markt(page, konf)
            time.sleep(random.uniform(0.5, 1.0))

        browser.close()

    zapisz_pamiec(WYSŁANE_OFERTY)
    czas = round(time.time() - start, 1)
    print(f"✅ Skan zakończony w {czas}s, pamięć zapisana.")

if __name__ == "__main__":
    uruchom_skan()
