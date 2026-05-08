with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'r', encoding='utf-8') as f:
    content = f.read()

# The corrupted characters are U+FFFD (replacement character)
# Let's find and replace the exact substring
old_str = 'for m in re.finditer(r"(\\d+)��(\\d+)��", text):'
new_str = 'for m in re.finditer(r"(\\d+)月(\\d+)日", text):'

print(f"Looking for: {repr(old_str)}")
print(f"Found: {old_str in content}")

if old_str in content:
    content = content.replace(old_str, new_str)
    print("Replaced!")
else:
    # Try with actual replacement character
    old_str2 = 'for m in re.finditer(r"(\\d+)\ufffd\ufffd(\\d+)\ufffd\ufffd", text):'
    print(f"Trying: {repr(old_str2)}")
    print(f"Found: {old_str2 in content}")
    if old_str2 in content:
        content = content.replace(old_str2, new_str)
        print("Replaced with unicode!")

with open(r'C:\Users\wuton\Desktop\0428-1\dc-weekly-todo\routers\todos.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Done')
