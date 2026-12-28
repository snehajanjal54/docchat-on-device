# DocChat: on-device document Q&A

Ask questions about a PDF. The model runs on the laptop, and each answer shows the page and passage retrieved.

## Run
1. Install Python 3.9+ and Ollama (https://ollama.com).
2. `ollama pull qwen2.5:1.5b`
3. `pip install -r requirements.txt`
4. Save the PDF as `document.pdf` in this folder. Used here: SPPU M.Sc. (Computer Science) Part-I syllabus 2023-24:
   http://collegecirculars.unipune.ac.in/sites/documents/Syllabus2023/M.Sc.%20Part-I%20(Computer%20Science)(for%20Affiliated%20Colleges)_15082023.pdf
5. PowerShell: `$env:MODEL="qwen2.5:1.5b"` then `python app.py`, and open http://localhost:8000

Download time depends on your connection (model is about 1 GB, plus the Ollama installer).

## Results (BM25 retrieval, 25 questions, CPU only)
| Type | Correct | Made up |
|---|---|---|
| Easy | 6/10 | 2 |
| Hard | 1/10 | 6 |
| Not in document | 5/5 | 0 |
| **Total** | **12/25 (48%)** | **8/25** |

Average response time: 11.36 s. Loaded model size: 1.17 GB (from Ollama, not total system RAM).
Full answers and scores: `results_bm25.csv`.

## Before/after comparison
Not completed. Embedding retrieval (`RETRIEVAL=embed`, needs `ollama pull nomic-embed-text`) is implemented and builds its index, but its 25-question run was stopped because the laptop was heating. No results are claimed for it.
