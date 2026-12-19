"""Windows 没有 fcntl。RiichiLM 的数据清洗模块在导入时就 import fcntl（只在写训练数据时用来锁文件），
推理用不到，但 worker 要用的模块会间接导入它。这里给一个什么都不做的替身，只在 worker 进程里生效。"""
LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN = 1, 2, 4, 8


def flock(fd, operation):
    return None
