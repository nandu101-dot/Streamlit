import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import random

HEADERS = {"User-Agent": "Mozilla/5.0"}
MAX_THREADS = 15

EXCLUDE_KEYWORDS = ["book", "kindle", "audiobook", "paperback", "hardcover"]

# ----------------------------
# CLEAN TEXT
# ----------------------------
def clean_text(text):
    return re.sub(r'[^a-zA-Z0-9 ]', '', str(text).lower()).strip()

# ----------------------------
# AI VALIDATION
# ----------------------------
def ai_validate(title, brand):
    title_clean = clean_text(title)
    brand_clean = clean_text(brand)

    words = brand_clean.split()
    score = sum(1 for w in words if w in title_clean)

    return score >= max(1, len(words) - 1)

# ----------------------------
# FILTER BAD RESULTS
# ----------------------------
def is_valid_listing(title):
    t = title.lower()
    return not any(word in t for word in EXCLUDE_KEYWORDS)

# ----------------------------
# AMAZON SEARCH
# ----------------------------
def search_amazon(brand):
    try:
        query = brand.replace(" ", "+") + "+official+product"
        url = f"https://www.amazon.com/s?k={query}"

        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")

        for item in soup.select("div.s-result-item"):
            title_elem = item.select_one("h2 a span")
            link_elem = item.select_one("h2 a")

            if title_elem and link_elem:
                title = title_elem.text.strip()

                if not is_valid_listing(title):
                    continue

                if ai_validate(title, brand):
                    return "https://www.amazon.com" + link_elem.get("href")

        return None
    except:
        return None

# ----------------------------
# WALMART SEARCH
# ----------------------------
def search_walmart(brand):
    try:
        query = brand.replace(" ", "+")
        url = f"https://www.walmart.com/search?q={query}"

        res = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(res.text, "lxml")

        for item in soup.select("div[data-item-id]"):
            link_elem = item.select_one("a")
            title_elem = item.select_one("a span")

            if link_elem and title_elem:
                title = title_elem.text.strip()

                if not is_valid_listing(title):
                    continue

                if ai_validate(title, brand):
                    return "https://www.walmart.com" + link_elem.get("href")

        return None
    except:
        return None

# ----------------------------
# PROCESS EACH BRAND
# ----------------------------
def process_brand(brand):
    time.sleep(random.uniform(1, 2))  # avoid blocking

    amazon_url = search_amazon(brand)
    walmart_url = search_walmart(brand)

    return {
        "company": brand,
        "amazon_url": amazon_url,
        "walmart_url": walmart_url
    }

# ----------------------------
# STREAMLIT UI
# ----------------------------
st.title("🛒 Marketplace Brand Finder (Amazon + Walmart)")
st.write("Upload a CSV file with a **company** column")

uploaded_file = st.file_uploader("Upload CSV", type=["csv"])

if uploaded_file:
    df = pd.read_csv(uploaded_file)

    if "company" not in df.columns:
        st.error("❌ CSV must contain a 'company' column")
    else:
        st.success(f"✅ Loaded {len(df)} companies")

        if st.button("🚀 Run Search"):
            results = []

            progress = st.progress(0)
            total = len(df)

            with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
                futures = {
                    executor.submit(process_brand, brand): brand
                    for brand in df["company"]
                }

                for i, future in enumerate(as_completed(futures)):
                    results.append(future.result())
                    progress.progress((i + 1) / total)

            result_df = pd.DataFrame(results)

            # keep only valid results
            result_df = result_df[
                result_df["amazon_url"].notna() |
                result_df["walmart_url"].notna()
            ]

            st.success("🎉 Done!")

            st.dataframe(result_df.head(20))

            csv = result_df.to_csv(index=False).encode("utf-8")

            st.download_button(
                "📥 Download Results",
                csv,
                "marketplace_results.csv",
                "text/csv"
            )