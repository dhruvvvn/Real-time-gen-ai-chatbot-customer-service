"""Domain knowledge bases (Task 3: MedQuAD, Task 4: arXiv).

These corpora are *static snapshots*, so instead of the incremental Postgres
pipeline used for Task 1 they are built once into a self-contained folder
(FAISS + BM25 + records) and loaded read-only by the API.
"""
