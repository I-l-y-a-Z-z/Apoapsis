with open("news_aggregator/aggregator.py", "r") as f:
    lines = f.readlines()

out = []
for line in lines:
    if 'bar = f"{\\'─\\' * 4}' in line and 'title_w' in line:
        out.append('    cat_w = 12\n')
        out.append('    bar = f"{\\'─\\' * 4}  {\\'─\\' * cat_w}  {\\'─\\' * title_w}  {\\'─\\' * source_w}  {\\'─\\' * 7}"\n')
    elif 'header = f"{' in line and 'Title' in line:
        out.append('    header = f"{\\'#\\':>4}  {\\'Category\\':<{cat_w}}  {\\'Title\\':<{title_w}}  {\\'Source\\':<{source_w}}  {\\'Score\\':>7}"\n')
    else:
        out.append(line)

with open("news_aggregator/aggregator.py", "w") as f:
    f.writelines(out)

