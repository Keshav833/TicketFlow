with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the entire EventCreateUpdateSerializer with a simpler approach
# Don't declare venue fields - handle them in to_internal_value and create/update

old_serializer = '''class EventCreateUpdateSerializer(serializers.ModelSerializer):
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
        # Exclude venue from automatic field generation - we handle it manually
        extra_kwargs = {
            'venue': {'required': False, 'allow_null': True}
        }

    def validate(self, data):
        # Ensure either venue_id or venue_name is provided
        if not data.get('venue_id') and not data.get('venue_name'):
            raise serializers.ValidationError({
                'venue': 'Either venue_id or venue_name must be provided.'
            })
        
        # If venue_id is provided, verify it exists
        if data.get('venue_id'):
            try:
                Venue.objects.get(id=data['venue_id'])
            except Venue.DoesNotExist:
                raise serializers.ValidationError({
                    'venue_id': 'Venue does not exist.'
                })
        
        # Validate dates
        ends_at = data.get('ends_at')
        starts_at = data.get('starts_at')
        if ends_at and starts_at and ends_at <= starts_at:
            raise serializers.ValidationError({
                'ends_at': 'Event end time must be after start time.'
            })
        
        return data

    def get_fields(self):
        """
        Override to ensure venue_id from model FK is not auto-included
        """
        fields = super().get_fields()
        # Remove auto-generated venue field if it exists
        fields.pop('venue', None)
        return fields'''

new_serializer = '''class EventCreateUpdateSerializer(serializers.ModelSerializer):
    """For creating and updating events - organizer focused with autocomplete venue support"""

    class Meta:
        model = Event
        fields = [
            'name',
            'description',
            'starts_at',
            'ends_at',
        ]

    def to_internal_value(self, data):
        """Extract venue fields before validation"""
        # Store venue fields separately
        self._venue_id = data.pop('venue_id', None)
        self._venue_name = data.pop('venue_name', None)
        self._venue_address = data.pop('venue_address', '')
        self._venue_city = data.pop('venue_city', '')
        
        return super().to_internal_value(data)

    def validate(self, data):
        # Ensure either venue_id or venue_name is provided
        if not self._venue_id and not self._venue_name:
            raise serializers.ValidationError({
                'venue': 'Either venue_id or venue_name must be provided.'
            })
        
        # If venue_id is provided, verify it exists
        if self._venue_id:
            try:
                Venue.objects.get(id=self._venue_id)
            except Venue.DoesNotExist:
                raise serializers.ValidationError({
                    'venue_id': 'Venue does not exist.'
                })
        
        # Validate dates
        ends_at = data.get('ends_at')
        starts_at = data.get('starts_at')
        if ends_at and starts_at and ends_at <= starts_at:
            raise serializers.ValidationError({
                'ends_at': 'Event end time must be after start time.'
            })
        
        return data'''

content = content.replace(old_serializer, new_serializer)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Replaced EventCreateUpdateSerializer with to_internal_value approach")
