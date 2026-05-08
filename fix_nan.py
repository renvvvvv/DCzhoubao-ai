import sqlite3

conn = sqlite3.connect('dc_weekly.db')
c = conn.cursor()

# 再次清理nan
c.execute("UPDATE todos SET progress_human = NULL WHERE progress_human = 'nan' OR progress_human LIKE 'nan%'")
print('清理nan: %d条' % conn.total_changes)

# 重新计算has_progress
c.execute('''
    UPDATE todos 
    SET has_progress = CASE 
        WHEN (progress_ai IS NOT NULL AND progress_ai != '') OR (progress_human IS NOT NULL AND progress_human != '') THEN 1 
        ELSE 0 
    END
''')
print('更新has_progress: %d条' % conn.total_changes)

conn.commit()

# 验证
c.execute('SELECT COUNT(*) as cnt FROM todos WHERE has_progress = 1')
print('有进展: %d' % c.fetchone()[0])

c.execute('SELECT COUNT(*) as cnt FROM todos WHERE has_progress = 0 AND status = 0')
print('无进展(未完成): %d' % c.fetchone()[0])

conn.close()
