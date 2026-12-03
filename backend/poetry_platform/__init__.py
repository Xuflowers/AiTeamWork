# poetry_platform package

# 使用 PyMySQL 替代 MySQLdb：Django 的 MySQL 后端默认 import MySQLdb，
# PyMySQL 是纯 Python 实现，通过 install_as_MySQLdb() 打补丁即可兼容。
# 必须在 Django.setup() 之前执行，所以放在项目 __init__.py。

try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    # mysqlclient（C 扩展）或 PyMySQL 任一可用即可，否则等 Django 启动时报错
    pass
