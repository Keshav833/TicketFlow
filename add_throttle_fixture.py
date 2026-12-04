with open('conftest.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add throttle disabling fixture
new_content = content.rstrip() + '''


@pytest.fixture(autouse=True)
def disable_throttling(settings):
    """Disable throttling for all tests"""
    settings.REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES'] = []
    settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {}
'''

with open('conftest.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Added throttle disabling fixture to conftest.py")
