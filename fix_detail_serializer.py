with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix EventDetailSerializer - remove venue_id from fields since it's write_only
old_detail_fields = '''    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue',
            'venue_id',
            'organizer',
            'organizer_name',
            'starts_at',
            'ends_at',
            'status',
            'ticket_tiers',
            'created_at',
            'updated_at',
        ]'''

new_detail_fields = '''    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'venue',
            'organizer',
            'organizer_name',
            'starts_at',
            'ends_at',
            'status',
            'ticket_tiers',
            'created_at',
            'updated_at',
        ]'''

content = content.replace(old_detail_fields, new_detail_fields)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Removed venue_id from EventDetailSerializer.Meta.fields")
