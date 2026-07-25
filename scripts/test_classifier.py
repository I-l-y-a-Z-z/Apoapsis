"""
Test script for the Ollama News Classifier.
"""

import sys
import os

# Add parent directory to path so we can import news_aggregator
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from news_aggregator.classifier import ArticleClassifier, NewsCategory


TEST_TITLES = [
    # Should be BREAKING
    "OpenAI unexpectedly releases GPT-5, claiming artificial general intelligence has been achieved",
    "Critical zero-day vulnerability found in all Linux kernels, patch immediately",

    # Should be POST
    "A deep dive into how Postgres handles concurrent transactions",
    "Meta announces new open source library for massive parallel training",

    # Should be MAYBE
    "My journey learning Rust over the weekend",
    "Is the new 14-inch MacBook Pro worth it for web developers?",

    # Should be IGNORE
    "You won't believe what Elon Musk tweeted about Mars today",
    "Top 10 gaming chairs for 2024",
    "Local Florida man builds a computer out of seashells",
]

def run_tests():
    print("Initializing classifier...")
    classifier = ArticleClassifier(model="llama3.2")

    if not classifier.available:
        print("❌ Error: Ollama is not running or the model is unavailable.")
        print("Ensure you have run `ollama serve` and `ollama pull llama3.2`")
        return

    print(f"✅ Connected to Ollama using model: {classifier.model}")
    print("-" * 60)

    for title in TEST_TITLES:
        cat = classifier.classify_title(title)
        cat_str = cat.name if cat else "UNKNOWN"
        print(f"[{cat_str:^10}]  {title}")

if __name__ == "__main__":
    run_tests()
