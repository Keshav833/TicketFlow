with open('events/serializers.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the line with "# Don't include venue_id in fields - it's declared explicitly above"
# and add get_fields() method after the validate() method ends

output = []
in_validate_method = False
added_get_fields = False

for i, line in enumerate(lines):
    output.append(line)
    
    # After the validate method ends (return data), add get_fields override
    if 'def validate(self, data):' in line:
        in_validate_method = True
    
    if in_validate_method and line.strip() == 'return data' and not added_get_fields:
        # Add get_fields method after validate
        output.append('\n')
        output.append('    def get_fields(self):\n')
        output.append('        """\n')
        output.append('        Override to ensure venue_id from model FK is not auto-included\n')
        output.append('        """\n')
        output.append('        fields = super().get_fields()\n')
        output.append('        # Remove auto-generated venue field if it exists\n')
        output.append("        fields.pop('venue', None)\n")
        output.append('        return fields\n')
        added_get_fields = True
        in_validate_method = False

with open('events/serializers.py', 'w', encoding='utf-8') as f:
    f.writelines(output)

print("Added get_fields() override to EventCreateUpdateSerializer")
