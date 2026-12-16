import g4f

try:
    print("Testing auto provider with default model...")
    response = g4f.ChatCompletion.create(
        model=g4f.models.default,
        messages=[{"role": "user", "content": "Hello, what is your name?"}]
    )
    print(f"Success! Response: {response[:50]}")
except Exception as e:
    print(f"Failed: {e}")
