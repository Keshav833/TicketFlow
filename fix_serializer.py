import re

with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the EventCreateUpdateSerializer
old_meta = '''    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'venue_id',
            'venue_name',
            'venue_address',
            'venue_city',
            'starts_at',
            'ends_at',
        ]'''

new_meta = '''    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'venue_id',
            'venue_name',
            'venue_address',
            'venue_city',
            'starts_at',
            'ends_at',
        ]
        extra_kwargs = {
            'venue': {'required': False, 'write_only': True},
        }'''

content = content.replace(old_meta, new_meta)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated serializer Meta class")
