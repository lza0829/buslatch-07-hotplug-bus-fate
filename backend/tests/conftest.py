import os
import tempfile

# 在导入应用前把数据库指到每进程独立临时目录，测试彼此隔离不碰 /data
_临时 = tempfile.mkdtemp(prefix="buslatch-pytest-")
os.environ.setdefault("数据目录", _临时)
