"""测试一律用临时的数据目录，不读写使用者的 ~/.nazekiru（AI 选择、LLM 设置、牌谱记录）。
放在这里，是为了不管先跑哪个测试文件都有效。"""
import atexit
import os
import shutil
import tempfile

HOME = os.environ['NAZEKIRU_HOME'] = tempfile.mkdtemp(prefix='nazekiru-test-')
atexit.register(shutil.rmtree, HOME, True)
