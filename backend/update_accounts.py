#!/usr/bin/env python3
"""Script to update accounts.py with v3.0 channel limit check."""

with open('/home/deploy/apps/publisher_app/backend/routers/accounts.py', 'r') as f:
    content = f.read()

# Add import for limits
lines = content.split('\n')
new_lines = []
for line in lines:
    if 'from services import linkedin_oauth, ok_oauth, vk_oauth, x_oauth' in line:
        new_lines.append(line)
        new_lines.append('from services.limits import check_channel_limit')
    else:
        new_lines.append(line)
content = '\n'.join(new_lines)

# Find each add_* function and add channel limit check before the payload creation
# We'll add the check right after getting the user_id

# Pattern: user_id = await _get_user_id(authorization)
# Add after: limit_check = await check_channel_limit(user_id)
#            if not limit_check["allowed"]:
#                raise HTTPException(status_code=402, detail=limit_check["error"])

import re

# For each add_ function, find the user_id line and add the check after
functions_to_update = [
    'add_telegram_account',
    'add_linkedin_account', 
    'add_vk_account',
    'add_instagram_account',
    'add_x_account',
    'add_ok_account',
    'add_blog_account',
    'add_dzen_account',
]

for func_name in functions_to_update:
    # Find the function and the user_id line
    pattern = f'(async def {func_name}\\(.*?\\n.*?user_id = await _get_user_id\\(authorization\\))'
    match = re.search(pattern, content, re.DOTALL)
    if match:
        old = match.group(1)
        new = old + '''\n        limit_check = await check_channel_limit(user_id)
        if not limit_check["allowed"]:
            raise HTTPException(status_code=402, detail=limit_check["error"])'''
        content = content.replace(old, new)
        print(f'Updated {func_name}')
    else:
        print(f'Could not find {func_name}')

with open('/home/deploy/apps/publisher_app/backend/routers/accounts.py', 'w') as f:
    f.write(content)
print('accounts.py updated successfully')