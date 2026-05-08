with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the line with finditer that has corrupted chars
import re

# The pattern we want to find and replace
# Use a regex to match the corrupted line
pattern = r'for m in re\.finditer\(r"\(\\\\d+\)[^"]+\(\\\\d+\)[^"]+", text\):'
match = re.search(pattern, content)

if match:
    old_line = match.group()
    print("Found pattern")
    print("Start:", match.start())
    print("End:", match.end())
    
    new_line = 'for m in re.finditer(r"(\\\\d+)月(\\\\d+)日", text):'
    content = content.replace(old_line, new_line)
    print("Replaced!")
else:
    print("Pattern not found")
    # Try simpler approach - find by context
    idx = content.find('for m in re.finditer(r"(\\d+)')
    if idx != -1:
        # Find the next occurrence after line 455
        lines_before = content[:idx].count('\n')
        print(f"Found at line ~{lines_before + 1}")

with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Done')
