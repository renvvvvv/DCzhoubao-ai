with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the broken regex - the corrupted characters are replacement chars
# We need to find the exact bytes
import re

# Find the corrupted line and replace it
# The pattern in the file is: r"(\d+)��(\d+)��"
# We want: r"(\d+)月(\d+)日"

# Let's find the exact pattern
pattern = r'for m in re\.finditer\(r"\(\\d+\).{2,4}\(\\d+\).{2,4}", text\):'
match = re.search(pattern, content)
if match:
    print(f"Found: {repr(match.group())}")
    old = match.group()
    new = 'for m in re.finditer(r"(\\d+)月(\\d+)日", text):'
    content = content.replace(old, new)
    print("Replaced!")
else:
    print("Pattern not found, trying alternative...")
    # Try to find by line number context
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if 'finditer' in line and 'text' in line and i > 450:
            print(f"Line {i}: {repr(line)}")
            if '��' in line or '\ufffd' in line:
                lines[i] = '        for m in re.finditer(r"(\\d+)月(\\d+)日", text):'
                print(f"Fixed line {i}")
    content = '\n'.join(lines)

with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Done')
