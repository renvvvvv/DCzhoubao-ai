import sqlite3
conn = sqlite3.connect('dc_weekly.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

# 验证合并任务保留了file1的AI进度
print('验证合并任务保留了file1的AI进度:')
c.execute("SELECT task_name, progress_ai FROM todos WHERE source = 'merged' AND progress_ai IS NOT NULL LIMIT 5")
for row in c.fetchall():
    print('  %s' % row['task_name'][:40])
    print('    ai=%s' % (row['progress_ai'][:50] if row['progress_ai'] else 'None'))

# 统计有progress_ai的合并任务
print('\n有progress_ai的合并任务数:')
c.execute("SELECT COUNT(*) as cnt FROM todos WHERE source = 'merged' AND progress_ai IS NOT NULL")
print('  %d' % c.fetchone()['cnt'])

# 统计有progress_human的合并任务
print('\n有progress_human的合并任务数:')
c.execute("SELECT COUNT(*) as cnt FROM todos WHERE source = 'merged' AND progress_human IS NOT NULL")
print('  %d' % c.fetchone()['cnt'])

# 查看无进展的6条任务
print('\n无进展的6条任务:')
c.execute('SELECT task_name, u.name as executor FROM todos t LEFT JOIN users u ON t.executor_id = u.id WHERE has_progress = 0 AND status = 0')
for row in c.fetchall():
    print('  [%s] %s' % (row['executor'], row['task_name'][:40]))
