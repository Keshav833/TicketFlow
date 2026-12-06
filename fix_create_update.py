with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix create method to use self._venue_id etc
old_create = '''    def create(self, validated_data):
        # Handle venue creation or lookup
        venue_id = validated_data.pop('venue_id', None)
        venue_name = validated_data.pop('venue_name', None)
        venue_address = validated_data.pop('venue_address', '')
        venue_city = validated_data.pop('venue_city', '')
        
        if venue_id:
            # Use existing venue
            venue = Venue.objects.get(id=venue_id)
        else:
            # Create or get venue by name
            venue, created = Venue.objects.get_or_create(
                name=venue_name,
                defaults={
                    'address': venue_address or 'Address not provided',
                    'city': venue_city or 'City not provided',
                }
            )
        
        # Create event with the venue
        validated_data['venue'] = venue
        return super().create(validated_data)'''

new_create = '''    def create(self, validated_data):
        # Handle venue creation or lookup using stored venue fields
        if self._venue_id:
            # Use existing venue
            venue = Venue.objects.get(id=self._venue_id)
        else:
            # Create or get venue by name
            venue, created = Venue.objects.get_or_create(
                name=self._venue_name,
                defaults={
                    'address': self._venue_address or 'Address not provided',
                    'city': self._venue_city or 'City not provided',
                }
            )
        
        # Create event with the venue
        validated_data['venue'] = venue
        return super().create(validated_data)'''

content = content.replace(old_create, new_create)

# Fix update method similarly
old_update = '''    def update(self, instance, validated_data):
        # Handle venue update similar to create
        venue_id = validated_data.pop('venue_id', None)
        venue_name = validated_data.pop('venue_name', None)
        venue_address = validated_data.pop('venue_address', '')
        venue_city = validated_data.pop('venue_city', '')
        
        if venue_id:
            venue = Venue.objects.get(id=venue_id)
            validated_data['venue'] = venue
        elif venue_name:
            venue, created = Venue.objects.get_or_create(
                name=venue_name,
                defaults={
                    'address': venue_address or 'Address not provided',
                    'city': venue_city or 'City not provided',
                }
            )
            validated_data['venue'] = venue
        
        return super().update(instance, validated_data)'''

new_update = '''    def update(self, instance, validated_data):
        # Handle venue update using stored venue fields
        if self._venue_id:
            venue = Venue.objects.get(id=self._venue_id)
            validated_data['venue'] = venue
        elif self._venue_name:
            venue, created = Venue.objects.get_or_create(
                name=self._venue_name,
                defaults={
                    'address': self._venue_address or 'Address not provided',
                    'city': self._venue_city or 'City not provided',
                }
            )
            validated_data['venue'] = venue
        
        return super().update(instance, validated_data)'''

content = content.replace(old_update, new_update)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated create() and update() to use instance variables")
