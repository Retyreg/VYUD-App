import os
import glob

# 1. Locate the compiled state chunk dynamically
search_path = '/home/deploy/apps/publisher_app/frontend/build/server/**/state.svelte*.js'
files = glob.glob(search_path, recursive=True)

if not files:
    print("Error: Could not find state.svelte chunk.")
    exit(1)

chunk_file = files[0]
print(f"Found chunk: {chunk_file}")

with open(chunk_file, 'r', encoding='utf-8') as f:
    content = f.read()

# 2. Perform GLOBAL exact string replacement for ALL occurrences
# Also add the createState wrapper function at the top
replacements = 0

# Replace all $state.raw(...) with createState(...)
while '$state.raw(' in content:
    content = content.replace('$state.raw(', 'createState(')
    replacements += 1

if replacements > 0:
    # Add the wrapper function after the imports
    import_end = content.find("\n\n")
    wrapper_code = "\n// Svelte 4 compatibility wrapper - replaces $state.raw()\nimport { writable } from 'svelte/store';\nfunction createState(initial) {\n  return writable(initial);\n}\n"
    content = content[:import_end+2] + wrapper_code + content[import_end+2:]
    
    with open(chunk_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Applied {replacements} global replacements and added createState wrapper.")
else:
    print("Target string '$state.raw(' not found. Already patched?")