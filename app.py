"""On-device document Q&A: PDF -> chunks -> retrieval -> local LLM (Ollama)."""
import io, json, math, os, re, sys, time, urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pypdf import PdfReader

OLLAMA = "http://localhost:11434"
MODEL = os.getenv("MODEL", "qwen2.5:3b")          # 3.1B parameters
EMBED = "nomic-embed-text"
MODE = os.getenv("RETRIEVAL", "bm25")             # bm25 | embed
PDF = os.getenv("PDF", "document.pdf")
TOP_K = 4
REFUSAL = "Not found in the document."

def api(path, data=None):
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(OLLAMA + path, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)

def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())

def embed(texts):
    return api("/api/embed", {"model": EMBED, "input": texts})["embeddings"]

class Index:
    def __init__(self, path=PDF, size=180, overlap=40):
        self.chunks = []                           # (page number, text)
        for n, page in enumerate(PdfReader(path).pages, 1):   # PDF page, not printed number
            w = (page.extract_text() or "").split()
            for i in range(0, len(w), size - overlap):
                self.chunks.append((n, " ".join(w[i:i + size])))
        if not self.chunks:
            raise ValueError("No text in the PDF (is it a scan?)")
        self.tf = [Counter(words(t)) for _, t in self.chunks]
        self.df = Counter(w for c in self.tf for w in c)
        self.avg = sum(sum(c.values()) for c in self.tf) / len(self.tf)
        self.vec = []
        if MODE == "embed":
            for i in range(0, len(self.chunks), 32):
                self.vec += embed(["search_document: " + t for _, t in self.chunks[i:i + 32]])

    def search(self, q):
        if MODE == "embed":
            v = embed(["search_query: " + q])[0]
            score = [sum(a * b for a, b in zip(v, d)) for d in self.vec]
        else:
            N, score = len(self.tf), []
            for c in self.tf:
                n, s = sum(c.values()), 0
                for w in set(words(q)):
                    if w in c:
                        idf = math.log(1 + (N - self.df[w] + .5) / (self.df[w] + .5))
                        s += idf * c[w] * 2.5 / (c[w] + 1.5 * (.25 + .75 * n / self.avg))
                score.append(s)
        best = sorted(range(len(score)), key=lambda i: -score[i])[:TOP_K]
        return [self.chunks[i] for i in best]

def ask(index, q):
    start = time.time()
    hits = index.search(q)
    context = "\n\n".join(f"[Page {p}] {t}" for p, t in hits)
    system = ("Answer only from the passages. Cite pages like [Page 3]. Be brief. "
              f"If the passages do not contain the answer, reply exactly: {REFUSAL}")
    out = api("/api/chat", {"model": MODEL, "stream": False,
        "options": {"temperature": 0, "num_ctx": 4096},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": f"{context}\n\nQuestion: {q}"}]})
    return {"answer": out["message"]["content"].strip(),
            "sources": [{"page": p, "text": t} for p, t in hits],
            "seconds": round(time.time() - start, 2)}

class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind, code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        with open(os.path.join(os.path.dirname(__file__), "index.html"), "rb") as f:
            self.send(f.read(), "text/html")
    def do_POST(self):
        global INDEX
        kind = self.headers.get("Content-Type")
        if kind == "application/pdf":
            try:
                data = self.rfile.read(int(self.headers["Content-Length"]))
                INDEX = Index(io.BytesIO(data))
                res, code = {"chunks": len(INDEX.chunks)}, 200
            except Exception as e:
                res, code = {"error": str(e)}, 500
            return self.send(json.dumps(res).encode(), "application/json", code)
        if kind != "application/json":
            return self.send(b"{}", "application/json", 415)
        try:
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["question"]
            if INDEX is None:
                raise ValueError("Attach a PDF first")
            res, code = ask(INDEX, q), 200
        except Exception as e:
            res, code = {"error": str(e)}, 500
        self.send(json.dumps(res).encode(), "application/json", code)

if __name__ == "__main__":
    INDEX = Index() if os.path.exists(PDF) else None
    print(f"Ready: http://localhost:8000  ({MODEL}, {MODE})")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
