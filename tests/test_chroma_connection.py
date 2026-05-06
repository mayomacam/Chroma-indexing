import chromadb


client = chromadb.HttpClient(host="127.0.0.1", port=15000)
print("heartbeat:", client.heartbeat())
