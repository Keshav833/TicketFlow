with open('events/views.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find OrganizerEventCreateView and add get_serializer_class method after throttle_scope
old_view = '''class OrganizerEventCreateView(generics.CreateAPIView):
    """Create a new event as an organizer"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = EventCreateUpdateSerializer
    throttle_scope = "event_create"

    def perform_create(self, serializer):'''

new_view = '''class OrganizerEventCreateView(generics.CreateAPIView):
    """Create a new event as an organizer"""
    permission_classes = [IsAuthenticated, IsOrganizerRole]
    serializer_class = EventCreateUpdateSerializer
    throttle_scope = "event_create"

    def get_serializer_class(self):
        """Use EventDetailSerializer for responses"""
        if self.request.method == 'GET' or getattr(self, 'swagger_fake_view', False):
            return EventDetailSerializer
        return EventCreateUpdateSerializer

    def create(self, request, *args, **kwargs):
        """Override to use EventDetailSerializer for the response"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        # Use EventDetailSerializer for response
        instance = serializer.instance
        response_serializer = EventDetailSerializer(instance, context={'request': request})
        headers = self.get_success_headers(response_serializer.data)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def perform_create(self, serializer):'''

content = content.replace(old_view, new_view)

with open('events/views.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Added create() override to use EventDetailSerializer for response")
