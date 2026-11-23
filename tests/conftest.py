import os

# Testler ağa çıkmasın: LLM katmanı kapalı (kural + embedding ile çalışılır; LLM sahte yanıtla ayrıca test edilir)
os.environ["CUVIO_DISABLE_LLM"] = "1"
