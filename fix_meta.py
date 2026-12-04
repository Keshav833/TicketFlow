with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the Meta class in EventCreateUpdateSerializer
old_meta = '''    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'starts_at',
            'ends_at',
        ]
        # Don't include venue_id in fields - it's declared explicitly above'''

new_meta = '''    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'starts_at',
            'ends_at',
        ]
        # Exclude venue from automatic field generation - we handle it manually
        extra_kwargs = {
            'venue': {'required': False, 'allow_null': True}
        }'''

content = content.replace(old_meta, new_meta)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated Meta class with extra_kwargs")
