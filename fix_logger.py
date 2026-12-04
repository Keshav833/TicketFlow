import re

with open('config/exceptions.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = '''        logger.error(
            "Unhandled API exception (%s)",
            type(exc).__name__,
        )'''

new = '''        logger.error(
            "Unhandled API exception (%s)",
            type(exc).__name__,
            exc_info=exc,
        )'''

content = content.replace(old, new)

with open('config/exceptions.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated logger to include traceback")
