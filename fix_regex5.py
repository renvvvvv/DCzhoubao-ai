with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find all occurrences of the pattern
import re

# Find the specific line - search for the corrupted pattern
# The line contains: for m in re.finditer(r"(\d+)��(\d+)��", text):
# We need to find the exact bytes

# Read as bytes to see the actual bytes
with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'rb') as f:
    byte_content = f.read()

# Find the pattern "finditer" in bytes
finditer_pos = byte_content.find(b'finditer')
print(f"First finditer at: {finditer_pos}")

# Find all finditer positions
positions = []
start = 0
while True:
    pos = byte_content.find(b'finditer', start)
    if pos == -1:
        break
    positions.append(pos)
    start = pos + 1

print(f"All finditer positions: {positions}")

# Show bytes around each position
for pos in positions:
    context = byte_content[pos-20:pos+80]
    print(f"\nContext at {pos}:")
    print(repr(context))
