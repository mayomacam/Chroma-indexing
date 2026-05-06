import chromadb


client = chromadb.HttpClient(host="127.0.0.1", port=15000)
collections = client.list_collections()

print("collections:", len(collections))
for collection in collections:
    count = client.get_collection(collection.name).count()
    print(f"{collection.name}: {count}")
