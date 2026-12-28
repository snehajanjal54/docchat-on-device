"""run: python evaluate.py | after marking 'correct' and 'made_up' (1/0): python evaluate.py report FILE"""
import csv, sys
import app

def run():
    rows = list(csv.DictReader(open("questions.csv", encoding="utf-8-sig")))
    index = app.Index()
    app.ask(index, "warm up")
    for r in rows:
        res = app.ask(index, r["question"])
        r.update(answer=res["answer"], pages=" ".join(str(s["page"]) for s in res["sources"]),
                 seconds=res["seconds"], correct="", made_up="")
    mem = sum(m["size"] for m in app.api("/api/ps")["models"]) / 1e9
    for r in rows: r["model_memory_gb"] = round(mem, 2)
    name = f"results_{app.MODE}.csv"
    with open(name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    print("Saved", name)

def report(name):
    rows = list(csv.DictReader(open(name, encoding="utf-8-sig")))
    if any(r[k] not in ("0", "1") for r in rows for k in ("correct", "made_up")):
        sys.exit("Fill 'correct' and 'made_up' with 1 or 0 in every row first.")
    for t in ("easy", "hard", "absent", None):
        g = [r for r in rows if t in (None, r["type"])]
        if g:
            print(f"{t or 'all':7} accuracy {sum(int(r['correct']) for r in g)}/{len(g)}  "
                  f"made up {sum(int(r['made_up']) for r in g)}  "
                  f"avg {sum(float(r['seconds']) for r in g)/len(g):.2f}s")
    print("Model memory (GB):", rows[0]["model_memory_gb"])

if __name__ == "__main__":
    report(sys.argv[2]) if sys.argv[1:2] == ["report"] else run()
