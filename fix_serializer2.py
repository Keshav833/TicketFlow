import re

with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the entire EventCreateUpdateSerializer class
old_serializer = r'''class EventCreateUpdateSerializer\(serializers\.ModelSerializer\):
    """For creating and updating events - organizer focused with autocomplete venue support"""
    venue_id = serializers\.IntegerField\(required=False, allow_null=True\)
    venue_name = serializers\.CharField\(required=False, allow_blank=True, max_length=200\)
    venue_address = serializers\.CharField\(required=False, allow_blank=True\)
    venue_city = serializers\.CharField\(required=False, allow_blank=True, max_length=100\)

    class Meta:
        model = Event
        fields = \[
            'name',
            'description',
            'venue_id',
            'venue_name',
            'venue_address',
            'venue_city',
            'starts_at',
            'ends_at',
        \]
        extra_kwargs = \{
            'venue': \{'required': False, 'write_only': True\},
        \}'''

new_serializer = '''class EventCreateUpdateSerializer(serializers.ModelSerializer):
    """For creating and updating events - organizer focused with autocomplete venue support"""
    # Explicitly declare these fields so they're not auto-generated from the model
    venue_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    venue_name = serializers.CharField(required=False, allow_blank=True, max_length=200, write_only=True)
    venue_address = serializers.CharField(required=False, allow_blank=True, write_only=True)
    venue_city = serializers.CharField(required=False, allow_blank=True, max_length=100, write_only=True)

    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'starts_at',
            'ends_at',
        ]
        # Don't include venue_id in fields - it's declared explicitly above'''

# Use regex to replace
content = re.sub(old_serializer, new_serializer, content, flags=re.MULTILINE | re.DOTALL)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated EventCreateUpdateSerializer")
