from jarvis.memory import add_memory, query_memory

print("Testing ChromaDB insertion...")
res = add_memory("My favorite color is neon blue.", "I have noted that your favorite color is neon blue.")
print("Add memory result:", res)

print("Testing ChromaDB query...")
context = query_memory("What is my favorite color?")
print("Context fetched:", context)
