"""
Test script with Moroccan tech scene titles.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from news_aggregator.classifier import ArticleClassifier, NewsCategory

TEST_TITLES = [
    # 🇲🇦 Moroccan tech scene (should be POST or BREAKING)
    "UM6P launches $10M deep-tech fund for Moroccan AI startups",
    "OCP Group partners with NVIDIA to build Africa's first large-scale AI supercomputer",
    "Maroc Telecom outage leaves millions without internet across Casablanca and Rabat",
    "Moroccan startup Atomika raises $3M seed round for cloud-native DevOps platform",
    "Ministère de la Transition Numérique launches national e-government portal for administrative documents",
    "Al Akhawayn University hosts first Pan-African AI research symposium",

    # Should be BREAKING
    "OpenAI unexpectedly releases GPT-5, claiming artificial general intelligence has been achieved",
    "Critical zero-day vulnerability found in all Linux kernels, patch immediately",

    # Should be POST
    "A deep dive into how Postgres handles concurrent transactions",
    "Meta announces new open source library for massive parallel training",

    # Should be MAYBE
    "Is the new 14-inch MacBook Pro worth it for web developers?",

    # Should be IGNORE
    "Top 10 gaming chairs for 2024",
    "You won't believe what Elon Musk tweeted about Mars today",
]

def run_tests():
    print("Initializing classifier with Llama 3.2...")
    classifier = ArticleClassifier(model="llama3.2")

    if not classifier.available:
        print("❌ Error: Ollama is not running or the model is unavailable.")
        return

    print(f"✅ Connected to Ollama using model: {classifier.model}")
    print("=" * 70)

    for title in TEST_TITLES:
        cat = classifier.classify_title(title)
        cat_str = cat.name if cat else "UNKNOWN"
        print(f"[{cat_str:^10}]  {title}")

if __name__ == "__main__":
    run_tests()
