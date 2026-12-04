with open('events/serializers.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix to_internal_value to use get() instead of pop()
old_to_internal = '''    def to_internal_value(self, data):
        """Extract venue fields before validation"""
        # Store venue fields separately
        self._venue_id = data.pop('venue_id', None)
        self._venue_name = data.pop('venue_name', None)
        self._venue_address = data.pop('venue_address', '')
        self._venue_city = data.pop('venue_city', '')
        
        return super().to_internal_value(data)'''

new_to_internal = '''    def to_internal_value(self, data):
        """Extract venue fields before validation"""
        # Make a mutable copy and extract venue fields
        data = dict(data)
        self._venue_id = data.pop('venue_id', None)
        self._venue_name = data.pop('venue_name', None)
        self._venue_address = data.pop('venue_address', '')
        self._venue_city = data.pop('venue_city', '')
        
        return super().to_internal_value(data)'''

content = content.replace(old_to_internal, new_to_internal)

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed to_internal_value to make mutable copy")
