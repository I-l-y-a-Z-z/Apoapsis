import re

with open("news_aggregator/classifier.py", "r") as f:
    text = f.read()

text = text.replace("cat = category_data.get(\"classification\")", "cat = category_data.get(\"classification\")\n                if cat not in ('ignore', 'maybe', 'post', 'breaking'):\n                    cat = 'ignore' # Failsafe")

with open("news_aggregator/classifier.py", "w") as f:
    f.write(text)
