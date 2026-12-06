with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Remove venue_id = serializers.IntegerField(write_only=True) from EventDetailSerializer
old_detail = '''class EventDetailSerializer(serializers.ModelSerializer):
    """Full event details including relationship data - for organizers and admins"""
    venue = VenueSerializer(read_only=True)
    venue_id = serializers.IntegerField(write_only=True)
    organizer = OrganizerSerializer(read_only=True)'''

new_detail = '''class EventDetailSerializer(serializers.ModelSerializer):
    """Full event details including relationship data - for organizers and admins"""
    venue = VenueSerializer(read_only=True)
    organizer = OrganizerSerializer(read_only=True)'''

content = content.replace(old_detail, new_detail)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Removed venue_id declaration from EventDetailSerializer")
