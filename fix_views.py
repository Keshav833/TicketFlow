import re

with open('events/views.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace perform_create method in OrganizerEventCreateView
old_perform_create = '''    def perform_create(self, serializer):
        # Check if user has organizer profile
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create events.")

        # Get venue
        try:
            venue = Venue.objects.get(id=serializer.validated_data['venue_id'])
        except Venue.DoesNotExist:
            raise ValidationError({"venue_id": "Venue not found."})

        # Create event
        event = serializer.save(
            organizer=organizer,
            venue=venue
        )

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_CREATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'venue_name': venue.name,
            },
            ip_address=self._get_client_ip(),
        )'''

new_perform_create = '''    def perform_create(self, serializer):
        # Check if user has organizer profile
        try:
            organizer = self.request.user.organizer_profile
        except Organizer.DoesNotExist:
            raise PermissionDenied("You must have an organizer profile to create events.")

        # Serializer handles venue creation/lookup in its create() method
        event = serializer.save(organizer=organizer)

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_CREATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'venue_name': event.venue.name,
            },
            ip_address=self._get_client_ip(),
        )'''

content = content.replace(old_perform_create, new_perform_create)

# Replace perform_update method in OrganizerEventUpdateView  
old_perform_update = '''    def perform_update(self, serializer):
        event = self.get_object()
        
        # Update venue if provided
        venue = event.venue
        if 'venue_id' in serializer.validated_data:
            try:
                venue = Venue.objects.get(id=serializer.validated_data['venue_id'])
            except Venue.DoesNotExist:
                raise ValidationError({"venue_id": "Venue not found."})

        serializer.save(venue=venue)

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_UPDATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'changes': list(serializer.validated_data.keys()),
            },
            ip_address=self._get_client_ip(),
        )'''

new_perform_update = '''    def perform_update(self, serializer):
        event = self.get_object()
        
        # Serializer handles venue update/lookup in its update() method
        updated_event = serializer.save()

        # Log audit trail
        AuditLog.log_action(
            action=AuditLog.Action.EVENT_UPDATED,
            actor=self.request.user,
            target_type='event',
            target_id=event.id,
            metadata={
                'event_name': event.name,
                'changes': list(serializer.validated_data.keys()),
            },
            ip_address=self._get_client_ip(),
        )'''

content = content.replace(old_perform_update, new_perform_update)

with open('events/views.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Successfully updated events/views.py")
