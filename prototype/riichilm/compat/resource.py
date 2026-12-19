"""Windows 没有 resource。RiichiLM 只在统计内存占用时用到，推理用不到；替身只在 worker 进程里生效。"""
RUSAGE_SELF = 0


class _Usage:
    ru_maxrss = 0


def getrusage(who):
    return _Usage()
