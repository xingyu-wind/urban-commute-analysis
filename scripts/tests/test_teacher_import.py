import importlib.util
from pathlib import Path
import math

spec=importlib.util.spec_from_file_location('teacher_import',Path(__file__).parents[1]/'teacher_import.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def test_binary_json_representation_equivalence_is_one_ulp_only():
    assert module.mysql_json_equal({'speed':43.53029648},{'speed':43.530296480000004})
    assert not module.mysql_json_equal({'speed':43.53029648},{'speed':43.530296480001})

def test_source_literals_and_nulls_remain_exact():
    assert not module.mysql_json_equal({'raw':{'index':'14.3890'}},{'raw':{'index':'10'}})
    assert not module.mysql_json_equal(None,0)
    assert not module.mysql_json_equal(True,1)
    assert not module.mysql_json_equal([1,2],[1,2,3])
    assert not module.mysql_json_equal(float('nan'),float('nan'))
