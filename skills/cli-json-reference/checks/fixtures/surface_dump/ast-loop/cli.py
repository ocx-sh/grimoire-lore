import argparse
p = argparse.ArgumentParser()
p.add_argument("--a")
for n in ("b", "c"):
    p.add_argument("--" + n)
