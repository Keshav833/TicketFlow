with open('config/test_settings.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the REST_FRAMEWORK config to actually disable throttling
old_rf = '''REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [
        "config.throttling.SafeScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        **REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "registration": "5/minute",
    },
}'''

new_rf = '''REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [],  # Disable throttling in tests
    "DEFAULT_THROTTLE_RATES": {},
}'''

content = content.replace(old_rf, new_rf)

with open('config/test_settings.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Disabled throttling in test_settings.py")
