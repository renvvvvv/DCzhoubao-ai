with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix line 457 (index 456)
for i, line in enumerate(lines):
    if 'finditer' in line and i > 450:
        print(f"Before Line {i+1}: {repr(line)}")

# Replace the corrupted line
lines[456] = '        for m in re.finditer(r"(\\d+)月(\\d+)日", text):\n'

print(f"After Line 457: {repr(lines[456])}")

with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Done')
