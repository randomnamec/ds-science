# Sparse, bounded resource negative; writes no large in-memory data.
with open('oversize.bin','wb') as f: f.truncate(67108865)
