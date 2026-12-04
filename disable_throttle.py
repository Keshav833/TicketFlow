with open('.env', 'r', encoding='utf-8') as f:
    content = f.read()

# Disable throttling for testing
content = content.replace('THROTTLE_ENABLED=1', 'THROTTLE_ENABLED=0')

with open('.env', 'w', encoding='utf-8') as f:
    f.write(content)

print("Disabled throttling in .env - restart Django server")
