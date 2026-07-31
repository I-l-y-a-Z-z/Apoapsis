with open("apoapsis/services/pipeline_service.py", "r") as f:
    text = f.read()

# Make sure classification check is robust. 
# Sometimes Ollama might return something unexpected or None as 'classification'
new_block = """            # Map back the result strings and new fields to the PK IDs
            classified_pk_map = []
            for i, a in enumerate(classified_articles):
                stuck_a, pk_id = articles_to_classify[i]
                cat_val = a.category or getattr(a, 'classification', None)
                if cat_val:
                     classified_pk_map.append((
                         pk_id, 
                         cat_val,
                         getattr(a, 'core_topic', ''),
                         getattr(a, 'estimated_impact', ''),
                         getattr(a, 'visual_potential', '')
                     ))"""

text = text.replace(
    '            # Map back the result strings and new fields to the PK IDs\n            classified_pk_map = []\n            for i, a in enumerate(classified_articles):\n                stuck_a, pk_id = articles_to_classify[i]\n                if a.category or getattr(a, \'classification\', None):\n                     classified_pk_map.append((\n                         pk_id, \n                         a.category or getattr(a, \'classification\', \'\'),\n                         getattr(a, \'core_topic\', \'\'),\n                         getattr(a, \'estimated_impact\', \'\'),\n                         getattr(a, \'visual_potential\', \'\')\n                     ))',
    new_block
)

with open("apoapsis/services/pipeline_service.py", "w") as f:
    f.write(text)
